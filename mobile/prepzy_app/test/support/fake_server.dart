import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:prepzy_app/api/api_client.dart';
import 'package:prepzy_app/api/secure_kv.dart';
import 'package:prepzy_app/api/token_store.dart';
import 'package:prepzy_app/config.dart';
import 'package:prepzy_app/repository.dart';
import 'package:prepzy_app/state/app_state.dart';
import 'package:prepzy_app/util/drafts.dart';

/// One request the fake server saw.
class Seen {
  Seen(this.method, this.url, this.headers, this.body);

  final String method;
  final Uri url;
  final Map<String, String> headers;
  final String body;

  String get path => url.path;
  Map<String, dynamic> get json =>
      body.isEmpty ? <String, dynamic>{} : jsonDecode(body) as Map<String, dynamic>;
}

http.Response jsonResponse(int status, Object body,
        {Map<String, String> headers = const <String, String>{}}) =>
    http.Response(
      jsonEncode(body),
      status,
      headers: <String, String>{'content-type': 'application/json', ...headers},
    );

typedef Handler = http.Response Function(Seen request);

/// A fake Prepzy server: routes are keyed "METHOD /path" and return a response (or throw, to simulate being
/// offline). Every request is recorded in [calls].
class FakeServer {
  FakeServer([Map<String, Handler>? routes]) : routes = routes ?? <String, Handler>{} {
    client = MockClient((request) async {
      final seen = Seen(request.method, request.url, request.headers, request.body);
      calls.add(seen);
      final handler = this.routes['${request.method} ${request.url.path}'];
      if (handler == null) {
        return jsonResponse(404, <String, dynamic>{
          'detail': 'no route',
          'code': 'not_found',
        });
      }
      return handler(seen);
    });
  }

  final Map<String, Handler> routes;
  final List<Seen> calls = <Seen>[];
  late final MockClient client;

  Iterable<Seen> callsTo(String method, String path) =>
      calls.where((c) => c.method == method && c.path == path);
}

const String testApiBase = 'https://api.example.test';

/// Everything wired to a [FakeServer] and an in-memory secure store.
class Harness {
  Harness(this.server, {Map<String, String>? stored, List<Duration>? sleeps})
      : kv = MemoryKv() {
    if (stored != null) kv.data.addAll(stored);
    tokens = TokenStore(kv);
    api = ApiClient(
      baseUrl: testApiBase,
      httpClient: server.client,
      tokens: tokens,
      sleep: (d) async => (sleeps ?? <Duration>[]).add(d),
    );
    repo = Repository(api);
    drafts = DraftStore(kv);
    app = AppState(api: api, repo: repo, drafts: drafts, kv: kv);
  }

  final FakeServer server;
  final MemoryKv kv;
  late final TokenStore tokens;
  late final ApiClient api;
  late final Repository repo;
  late final DraftStore drafts;
  late final AppState app;

  static const AppConfig config =
      AppConfig(apiBase: testApiBase, webBase: 'https://web.example.test');
}

Map<String, String> signedInStore() => <String, String>{
      'auth.access': 'access-1',
      'auth.refresh': 'refresh-1',
      'auth.student': 's_test',
    };

Map<String, dynamic> meJson({
  List<String> legalRequired = const <String>[],
  int birthYear = 2000,
  String guardianState = 'adult',
  String plan = 'free',
}) =>
    <String, dynamic>{
      'id': 's_test',
      'email': 'asha@example.test',
      'name': 'Asha',
      'country': 'IN',
      'exam': 'sat',
      'birth_year': birthYear,
      'entitlement': <String, dynamic>{
        'plan': plan,
        'active_until': null,
        'limits': <String, dynamic>{'practice': 20},
        'used_today': <String, dynamic>{'practice': 3},
      },
      'consent': <String, dynamic>{'state': guardianState},
      'legal': <String, dynamic>{
        'required': legalRequired,
        'first_time': false,
        'research': false,
      },
      'features': <String, dynamic>{'typed_check': true},
    };

Map<String, dynamic> platformJson() => <String, dynamic>{
      'disabled_exams': <String>[],
      'coming_soon': <String>[
        'act_math',
        'act_english',
        'act_science',
        'gmat_di',
        'gmat_verbal',
        'gre_verbal',
        'ielts_english',
        'lsat',
        'sat_rw',
        'toefl_english',
      ],
      'coming_soon_exams': <String>['act', 'ielts', 'lsat', 'toefl'],
    };
