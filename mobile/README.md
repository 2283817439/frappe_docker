# ERP扫码 手机/PDA APP

安卓工程在 `android/`，GitHub Actions 自动打包 APK
（`.github/workflows/build-android-apk.yml`）。
页面本体是 ERPNext 条码应用的 `/scan-app`（PWA），
APP 是 WebView 壳 + PDA 扫码广播接收。
使用说明见 `docs/11-how-to/17-mobile-pda-app.md`。
