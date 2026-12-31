package nl.ilovemonster.dsifacebook
import android.app.Activity
import android.content.*
import android.net.Uri
import android.os.*
import android.provider.Settings
import android.text.InputType
import android.widget.*
import java.net.NetworkInterface
import java.security.MessageDigest

class MainActivity : Activity() {
    private lateinit var log: TextView
    private fun field(hint: String, password: Boolean = false): EditText =
        EditText(this).apply { this.hint = hint; if (password) inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD }
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (Build.VERSION.SDK_INT >= 33) requestPermissions(arrayOf(android.Manifest.permission.POST_NOTIFICATIONS), 1)
        val prefs = getSharedPreferences("config", MODE_PRIVATE)
        val root = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(32,32,32,32) }
        val scroll = ScrollView(this); scroll.addView(root)
        fun add(v: android.view.View) { root.addView(v) }
        fun text(s: String) = TextView(this).apply { text = s; textSize = 16f }
        add(text("DSi Facebook Server (root-only prototype)"))
        add(text("Telefoon LAN IP: ${lanIp()}\nZet DSi DNS op dit IP. Alleen LAN/hotspot, nooit open internet."))
        val email = field("Dummy login email"); email.setText(prefs.getString("email",""))
        val pass = field("Dummy login wachtwoord (alleen hash opgeslagen)", true)
        val caption = field("Caption"); caption.setText(prefs.getString("caption","📷 Nintendo DSi"))
        add(email); add(pass); add(caption)
        add(Button(this).apply { text="Dummy login opslaan (hash)"; setOnClickListener {
            val hash = MessageDigest.getInstance("SHA-256").digest(pass.text.toString().toByteArray()).joinToString(""){"%02x".format(it)}
            prefs.edit().putString("email",email.text.toString().trim().lowercase()).putString("pass_hash",hash).putString("caption",caption.text.toString()).apply()
            pass.setText(""); appendLog("Dummy login opgeslagen als SHA-256 hash")
        }})
        val igUser = field("Instagram gebruikersnaam"); val igPass = field("Instagram wachtwoord (niet opgeslagen)", true)
        add(igUser); add(igPass)
        add(Button(this).apply { text="Instagram session aanmaken"; setOnClickListener {
            val u=igUser.text.toString(); val p=igPass.text.toString(); igPass.setText("")
            Thread { try { val r=PythonBridge.makeSession(this@MainActivity,u,p); runOnUiThread{appendLog(r)} }
                catch(e:Exception){ runOnUiThread{appendLog("Session fout: ${e.message}")} } }.start()
        }})
        add(Button(this).apply { text="Server starten (root vereist)"; setOnClickListener {
            startForegroundService(Intent(this@MainActivity, ServerService::class.java)); appendLog("Start aangevraagd")
        }})
        add(Button(this).apply { text="Server stoppen"; setOnClickListener {
            stopService(Intent(this@MainActivity, ServerService::class.java)); appendLog("Stop aangevraagd")
        }})
        add(Button(this).apply { text="Batterij-optimalisatie uitzetten"; setOnClickListener {
            startActivity(Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:$packageName")))
        }})
        add(text("Testfoto: gebruik alleen test/kat foto, geen persoonlijke foto's. Upload via DSi zelf."))
        log = text("Logs:\n"); add(log)
        setContentView(scroll)
    }
    fun appendLog(s:String){ log.append(s+"\n") }
    private fun lanIp(): String {
        try { for (n in NetworkInterface.getNetworkInterfaces()) for (a in n.inetAddresses)
            if (!a.isLoopbackAddress && a.hostAddress?.contains('.')==true) return a.hostAddress!! } catch(_:Exception){}
        return "onbekend"
    }
}
