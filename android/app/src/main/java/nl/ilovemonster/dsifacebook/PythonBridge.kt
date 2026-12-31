package nl.ilovemonster.dsifacebook
import android.content.Context
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform

object PythonBridge {
    private fun py(ctx: Context): Python {
        if (!Python.isStarted()) Python.start(AndroidPlatform(ctx))
        return Python.getInstance()
    }
    fun runServers(ctx: Context) {
        val prefs = ctx.getSharedPreferences("config", Context.MODE_PRIVATE)
        py(ctx).getModule("android_main").callAttr("run_servers",
            ctx.filesDir.absolutePath,
            prefs.getString("email","") ?: "",
            prefs.getString("pass_hash","") ?: "",
            prefs.getString("caption","📷 Nintendo DSi") ?: "📷 Nintendo DSi",
            ctx.applicationInfo.sourceDir)
    }
    fun makeSession(ctx: Context, user: String, pass: String): String =
        py(ctx).getModule("android_main").callAttr("make_session",
            ctx.filesDir.absolutePath, user, pass,
            ctx.applicationInfo.sourceDir).toString()
}
