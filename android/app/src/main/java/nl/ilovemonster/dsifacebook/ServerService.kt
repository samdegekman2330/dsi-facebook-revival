package nl.ilovemonster.dsifacebook
import android.app.*
import android.content.Intent
import android.os.*
import android.util.Log
import java.io.BufferedReader
import java.io.InputStreamReader

class ServerService : Service() {
    private var wakeLock: PowerManager.WakeLock? = null
    @Volatile private var running = false
    override fun onBind(intent: Intent?) = null
    override fun onCreate() {
        super.onCreate()
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel("server","DSi server",NotificationManager.IMPORTANCE_LOW))
        val stop = PendingIntent.getService(this,1,Intent(this,ServerService::class.java).setAction("STOP"),PendingIntent.FLAG_IMMUTABLE)
        val notif = Notification.Builder(this,"server").setContentTitle("DSi Facebook Server")
            .setContentText("Draait op achtergrond (53/80/443, root)").setSmallIcon(android.R.drawable.stat_sys_upload)
            .addAction(android.R.drawable.ic_media_pause,"Stop",stop).build()
        startForeground(1, notif)
        wakeLock = (getSystemService(POWER_SERVICE) as PowerManager)
            .newWakeLock(PowerManager.PARTIAL_WAKE_LOCK,"dsifacebook:server").apply{ acquire() }
    }
    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == "STOP") { stopSelf(); return START_NOT_STICKY }
        if (!running) {
            running = true
            Thread {
                if (!rootSetup()) {
                    Log.e("DSiServer","Root vereist voor poorten 53/80/443; toestel niet geroot of Magisk gaf geen toestemming")
                    stopSelf(); return@Thread
                }
                try { PythonBridge.runServers(this) }
                catch(e:Exception){ Log.e("DSiServer","Server fout",e) }
            }.start()
        }
        return START_STICKY
    }
    private fun rootSetup(): Boolean = try {
        val cmd = "id; " +
            "iptables -t nat -C PREROUTING -p udp --dport 53 -j REDIRECT --to-ports 8053 2>/dev/null || iptables -t nat -A PREROUTING -p udp --dport 53 -j REDIRECT --to-ports 8053; " +
            "iptables -t nat -C PREROUTING -p tcp --dport 80 -j REDIRECT --to-ports 8080 2>/dev/null || iptables -t nat -A PREROUTING -p tcp --dport 80 -j REDIRECT --to-ports 8080; " +
            "iptables -t nat -C PREROUTING -p tcp --dport 443 -j REDIRECT --to-ports 8443 2>/dev/null || iptables -t nat -A PREROUTING -p tcp --dport 443 -j REDIRECT --to-ports 8443"
        val p = Runtime.getRuntime().exec(arrayOf("su","-c",cmd))
        val out = BufferedReader(InputStreamReader(p.inputStream)).readText()
        val err = BufferedReader(InputStreamReader(p.errorStream)).readText()
        p.waitFor(); Log.i("DSiServer","rootSetup out=$out err=$err"); out.contains("uid=0")
    } catch(e:Exception){ Log.e("DSiServer","rootSetup fout",e); false }
    override fun onDestroy() { running=false; wakeLock?.release(); super.onDestroy() }
}
