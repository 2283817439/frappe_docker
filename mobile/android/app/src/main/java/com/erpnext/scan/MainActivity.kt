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
        // 各品牌 PDA 扫码广播动作名（市面主流品牌全内置，装上就能用；
        // 列表外品牌可在设置里填自定义动作名，见 askServer）
        private val SCAN_ACTIONS = listOf(
            "com.symbol.datawedge.api.RESULT_ACTION",          // 斑马 Zebra DataWedge
            "com.honeywell.decode.intent.action.EDIT_DATA",    // 霍尼韦尔 Honeywell
            "com.honeywell.intent.action.DATA_RESULT",         // 霍尼韦尔新款
            "android.intent.action.DECODE_DATA",               // 优博讯 Urovo
            "com.ubx.datawedge.ACTION",                        // 优博讯新款
            "com.seuic.scanner.action.scanner_result",         // 东大集成 SEUIC
            "com.android.server.scannerservice.broadcast",     // 商米 Sunmi/通用
            "com.sunmi.scanner.ACTION_DATA_CODE_RECEIVED",     // 商米新款
            "nlscan.action.SCANNER_RESULT",                    // 新大陆 Newland
            "com.nlscan.android.scanner.ACTION",               // 新大陆新款
            "com.cipherlab.barcodebaseapi.PASS_DATA_2_APP",    // 欣技 CipherLab
            "com.datalogic.decodewedge.decode_action",         // 得利捷 Datalogic
            "com.rscja.scanner.action.scanner_result",         // 成都链宇 Chainway
            "com.scanner.broadcast",                           // iData/通用
            "android.intent.action.SCANRESULT",                // iData
            "com.android.scanner.service_settings",            // 通用杂牌
            "com.m3mobile.scanner.action.BARCODE_RESULT",      // M3 Mobile
            "device.scanner.EVENT",                            // Point Mobile
            "kr.co.bluebird.android.bbapi.action.BARCODE_CALLBACK_DECODING_DATA", // Bluebird
            "com.keyence.autoid.action.DATA_RECEIVED",         // 基恩士 Keyence
            "com.unitech.scanner.action.DATA",                 // 精联 Unitech
            "com.janam.scanner.action.DATA",                   // Janam
            "com.pidion.scanner.action.DATA",                  // Pidion
            "com.casio.scanner.action.DATA",                   // 卡西欧 Casio
            "com.opticon.scanner.action.DATA",                 // 欧光 Opticon
            "com.amltd.scanner.action.DATA",                   // AML
            "com.bitatek.scanner.action.DATA",                 // Bitatek
            "com.godex.scanner.action.DATA",                   // 科诚 Godex
            "com.urovo.scanner.action.DATA",                   // 优博讯别名
            "com.zebra.scanner.action.DATA",                   // 斑马别名
        )
        private val SCAN_EXTRAS = listOf(
            "com.symbol.datawedge.data_string", "data", "barcode_string",
            "scannerdata", "decode_data", "SCAN_BARCODE1", "barcode",
            "result", "code", "value", "text", "scanResult", "decodedData",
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
        val prefs = getSharedPreferences("erp", MODE_PRIVATE)
        val input = EditText(this).apply {
            hint = "服务器地址，如 https://花生壳域名 或 http://192.168.1.100:8080"
            setText(prefs.getString("server", ""))
            setPadding(48, 32, 48, 32)
        }
        val actionInput = EditText(this).apply {
            hint = "PDA扫码广播动作名（一般不用填，主流品牌已内置）"
            setText(prefs.getString("scan_action", ""))
            setPadding(48, 32, 48, 32)
        }
        val layout = android.widget.LinearLayout(this).apply {
            orientation = android.widget.LinearLayout.VERTICAL
            addView(input)
            addView(actionInput)
        }
        AlertDialog.Builder(this)
            .setTitle("ERP扫码设置")
            .setView(layout)
            .setCancelable(false)
            .setPositiveButton("确定") { _, _ ->
                var url = input.text.toString().trim()
                if (url.isNotBlank() && !url.startsWith("http")) url = "http://$url"
                if (url.isBlank()) { askServer(); return@setPositiveButton }
                prefs.edit()
                    .putString("server", url)
                    .putString("scan_action", actionInput.text.toString().trim())
                    .apply()
                // 自定义动作名变了就重新注册广播接收
                scanReceiver?.let { unregisterReceiver(it) }
                registerScanReceiver()
                load(url)
            }
            .show()
    }

    private fun registerScanReceiver() {
        val filter = IntentFilter()
        SCAN_ACTIONS.forEach { filter.addAction(it) }
        getSharedPreferences("erp", MODE_PRIVATE).getString("scan_action", null)
            ?.takeIf { it.isNotBlank() }?.let { filter.addAction(it.trim()) }
        scanReceiver = object : BroadcastReceiver() {
            override fun onReceive(context: Context, intent: Intent) {
                var code = SCAN_EXTRAS.firstNotNullOfOrNull { key ->
                    intent.getStringExtra(key)?.takeIf { it.isNotBlank() }
                }
                if (code == null) {
                    // 字段名不在列表里时，把广播里所有字符串/字节数据都试一遍
                    val extras = intent.extras
                    if (extras != null) {
                        for (key in extras.keySet()) {
                            @Suppress("DEPRECATION")
                            val v = extras.get(key)
                            val str = when (v) {
                                is String -> v
                                is ByteArray -> String(v, Charsets.UTF_8)
                                else -> null
                            }
                            if (!str.isNullOrBlank() && str.length <= 200) { code = str; break }
                        }
                    }
                }
                if (code == null) return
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
