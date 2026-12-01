import 'dart:async';

import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'package:provider/provider.dart';

import 'api/api_client.dart';
import 'api/secure_kv.dart';
import 'api/token_store.dart';
import 'app.dart';
import 'config.dart';
import 'repository.dart';
import 'state/app_state.dart';
import 'util/drafts.dart';
import 'util/links.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();

  final config = AppConfig.fromEnvironment();
  final kv = FlutterSecureKv();
  final tokens = TokenStore(kv);
  final api = ApiClient(
    baseUrl: config.apiBase,
    httpClient: http.Client(),
    tokens: tokens,
  );
  final repo = Repository(api);
  final drafts = DraftStore(kv);
  final app = AppState(api: api, repo: repo, drafts: drafts, kv: kv);
  if (!config.missing) {
    // Read the saved session; the gate shows a spinner until this finishes.
    unawaited(app.start());
  }

  runApp(
    MultiProvider(
      providers: [
        Provider<AppConfig>.value(value: config),
        Provider<LinkOpener>.value(value: openExternally),
        Provider<Repository>.value(value: repo),
        Provider<DraftStore>.value(value: drafts),
        ChangeNotifierProvider<AppState>.value(value: app),
      ],
      child: const PrepzyApp(),
    ),
  );
}
