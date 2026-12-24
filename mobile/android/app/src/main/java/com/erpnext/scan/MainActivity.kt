package com.erpnext.scan

import android.Manifest
import android.annotation.SuppressLint
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.view.KeyEvent
import android.webkit.CookieManager
import android.webkit.PermissionRequest
import android.webkit.WebChromeClient
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.EditText
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import org.json.JSONObject

/**
 * ERP扫码：WebView 加载服务器上的 /scan-app 页面。
 * PDA 硬件扫码头两种模式都支持：
 * 1. 键盘模式：扫码头把条码当键盘输入打进页面扫码框（不用配置）；
 * 2. 广播模式：监听各品牌 PDA 的扫码广播，注入页面 onPdaScan()。
 *    PDA 设置里把扫码输出改成「广播/Broadcast」即可，常见品牌动作名已内置。
 */
class MainActivity : AppCompatActivity() {

    private lateinit var webView: WebView
    private var scanReceiver: BroadcastReceiver? = null

    companion object {
        // 各品牌 PDA 扫码广播动作名与数据字段名
        private val SCAN_ACTIONS = listOf(
            "com.symbol.datawedge.api.RESULT_ACTION",          // 斑马 Zebra DataWedge
            "com.honeywell.decode.intent.action.EDIT_DATA",    // 霍尼韦尔 Honeywell
            "android.intent.action.DECODE_DATA",               // 优博讯 Urovo
            "com.seuic.scanner.action.scanner_result",         // 东大集成 SEUIC
            "com.android.server.scannerservice.broadcast",     // 商米/通用
            "nlscan.action.SCANNER_RESULT",                    // 新大陆 Newland
            "com.cipherlab.barcodebaseapi.PASS_DATA_2_APP",    // 欣技 CipherLab
        )
        private val SCAN_EXTRAS = listOf(
            "com.symbol.datawedge.data_string", "data", "barcode_string",
            "scannerdata", "decode_data", "SCAN_BARCODE1", "barcode",
        )
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        webView = WebView(this)
        setContentView(webView)

        webView.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            mediaPlaybackRequiresUserGesture = false
        }
        CookieManager.getInstance().setAcceptCookie(true)
        CookieManager.getInstance().setAcceptThirdPartyCookies(webView, true)
        webView.webViewClient = WebViewClient()
        webView.webChromeClient = object : WebChromeClient() {
            override fun onPermissionRequest(request: PermissionRequest) {
                // 摄像头扫码：页面请求摄像头时放行（APP 层权限已申请）
                request.grant(request.resources)
            }
        }
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA)
            != PackageManager.PERMISSION_GRANTED
        ) {
            ActivityCompat.requestPermissions(this, arrayOf(Manifest.permission.CAMERA), 1)
        }

        registerScanReceiver()
        val server = getSharedPreferences("erp", MODE_PRIVATE).getString("server", null)
        if (server.isNullOrBlank()) askServer() else load(server)
    }

    private fun load(server: String) {
        webView.loadUrl(server.trimEnd('/') + "/scan-app")
    }

    private fun askServer() {
        val input = EditText(this).apply {
            hint = "如 https://你的花生壳域名 或 http://192.168.1.100:8080"
            setPadding(48, 32, 48, 32)
        }
        AlertDialog.Builder(this)
            .setTitle("填写 ERPNext 服务器地址")
            .setView(input)
            .setCancelable(false)
            .setPositiveButton("确定") { _, _ ->
                var url = input.text.toString().trim()
                if (url.isNotBlank() && !url.startsWith("http")) url = "http://$url"
                if (url.isBlank()) { askServer(); return@setPositiveButton }
                getSharedPreferences("erp", MODE_PRIVATE).edit().putString("server", url).apply()
                load(url)
            }
            .show()
    }

    private fun registerScanReceiver() {
        val filter = IntentFilter()
        SCAN_ACTIONS.forEach { filter.addAction(it) }
        scanReceiver = object : BroadcastReceiver() {
            override fun onReceive(context: Context, intent: Intent) {
                val code = SCAN_EXTRAS.firstNotNullOfOrNull { key ->
                    intent.getStringExtra(key)?.takeIf { it.isNotBlank() }
                } ?: return
                val js = "window.onPdaScan && window.onPdaScan(${JSONObject.quote(code.trim())})"
                webView.evaluateJavascript(js, null)
            }
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            registerReceiver(scanReceiver, filter, Context.RECEIVER_EXPORTED)
        } else {
            @Suppress("UnspecifiedRegisterReceiverFlag")
            registerReceiver(scanReceiver, filter)
        }
    }

    override fun onKeyDown(keyCode: Int, event: KeyEvent?): Boolean {
        // 长按菜单键/音量下键重新填写服务器地址
        if (keyCode == KeyEvent.KEYCODE_MENU) { askServer(); return true }
        if (keyCode == KeyEvent.KEYCODE_BACK && webView.canGoBack()) {
            webView.goBack(); return true
        }
        return super.onKeyDown(keyCode, event)
    }

    override fun onDestroy() {
        scanReceiver?.let { unregisterReceiver(it) }
        super.onDestroy()
    }
}
