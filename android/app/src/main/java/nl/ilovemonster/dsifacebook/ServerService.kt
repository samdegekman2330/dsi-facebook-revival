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
                if (!isRoot()) {
                    Log.e("DSiServer","Root vereist voor poorten 53/80/443; toestel niet geroot of Magisk gaf geen toestemming")
                    stopSelf(); return@Thread
                }
                try { PythonBridge.runServers(this) }
                catch(e:Exception){ Log.e("DSiServer","Server fout",e) }
            }.start()
        }
        return START_STICKY
    }
    private fun isRoot(): Boolean = try {
        val p = Runtime.getRuntime().exec(arrayOf("su","-c","id"))
        val out = BufferedReader(InputStreamReader(p.inputStream)).readText()
        p.waitFor(); out.contains("uid=0")
    } catch(_:Exception){ false }
    override fun onDestroy() { running=false; wakeLock?.release(); super.onDestroy() }
}
