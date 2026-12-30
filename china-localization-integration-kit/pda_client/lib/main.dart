import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_plugin_pda_scanner/pda_utils.dart';
import 'package:http/http.dart' as http;

const String _scanTag = 'barcode';
const String _frappeBaseUrl = String.fromEnvironment(
  'FRAPPE_BASE_URL',
  defaultValue: 'https://erp.example.cn',
);

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();

  // For devices supported by the plugin's default broadcast profile.
  await PdaUtils.init();

  // If the PDA requires a vendor-specific broadcast action, replace init()
  // with: await PdaUtils.initByCustom('YOUR_VENDOR_SCAN_ACTION', _scanTag);
  runApp(const PdaClientApp());
}

class PdaClientApp extends StatelessWidget {
  const PdaClientApp({super.key});

  @override
  Widget build(BuildContext context) => MaterialApp(
        title: 'ERP PDA 扫码',
        theme: ThemeData(colorSchemeSeed: Colors.indigo, useMaterial3: true),
        home: const ScanPage(),
      );
}

class ScanPage extends StatefulWidget {
  const ScanPage({super.key});

  @override
  State<ScanPage> createState() => _ScanPageState();
}

class _ScanPageState extends State<ScanPage> {
  String _barcode = '';
  String _status = '等待扫码';
  bool _sending = false;

  @override
  void initState() {
    super.initState();
    PdaUtils.on(_scanTag, (value) {
      if (!mounted) return;
      setState(() {
        _barcode = value;
        _status = '已读取条码，请核对后提交';
      });
    });
  }

  @override
  void dispose() {
    PdaUtils.off(_scanTag);
    super.dispose();
  }

  Future<void> _submit() async {
    if (_barcode.trim().isEmpty || _sending) return;
    setState(() {
      _sending = true;
      _status = '正在提交…';
    });

    try {
      // Implement this provider using Frappe OAuth / a short-lived user token.
      // Never embed an Administrator API key or secret in the APK.
      final accessToken = await getShortLivedAccessToken();
      final api = FrappeScanApi(
        baseUrl: _frappeBaseUrl,
        accessToken: accessToken,
      );
      await api.receiveScan(barcode: _barcode, operation: 'lookup');
      if (mounted) setState(() => _status = '已提交');
    } catch (error) {
      if (mounted) setState(() => _status = '提交失败：$error');
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }
}

/// Replace with the organization's OAuth flow and secure token storage.
/// Do not put access tokens in source code, assets, build args, or Dart defines.
Future<String> getShortLivedAccessToken() async {
  throw UnimplementedError('请接入 Frappe OAuth 登录和安全令牌存储');
}

class FrappeScanApi {
  FrappeScanApi({required this.baseUrl, required this.accessToken});

  final String baseUrl;
  final String accessToken;

  Future<void> receiveScan({
    required String barcode,
    required String operation,
  }) async {
    final endpoint = Uri.parse(
      '${baseUrl.replaceFirst(RegExp(r'/+$'), '')}'
      '/api/method/china_localization.api.pda.receive_scan',
    );
    final response = await http.post(
      endpoint,
      headers: {
        'Authorization': 'Bearer $accessToken',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
      body: jsonEncode({
        'barcode': barcode,
        'operation': operation,
        // Production: add a generated idempotency key and client/device ID.
      }),
    );

    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw Exception('Frappe API HTTP ${response.statusCode}: ${response.body}');
    }
  }
}
