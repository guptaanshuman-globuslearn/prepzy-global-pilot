import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:provider/provider.dart';
import 'package:prepzy_app/api/api_exception.dart';
import 'package:prepzy_app/api/secure_kv.dart';
import 'package:prepzy_app/api/token_store.dart';
import 'package:prepzy_app/api/api_client.dart';
import 'package:prepzy_app/models/me.dart';
import 'package:prepzy_app/repository.dart';
import 'package:prepzy_app/screens/today_screen.dart';
import 'package:prepzy_app/state/app_state.dart';
import 'package:prepzy_app/state/mistakes_controller.dart';
import 'package:prepzy_app/state/practice_controller.dart';
import 'package:prepzy_app/theme.dart';
import 'package:prepzy_app/util/drafts.dart';

import 'support/fake_server.dart';

/// Secure storage that fails the way a locked or reset Android keystore does.
class BrokenKv extends MemoryKv {
  BrokenKv({this.failReads = false, this.failDeletes = false, this.failWrites = false});

  final bool failReads;
  final bool failDeletes;
  final bool failWrites;

  @override
  Future<String?> read(String key) async {
    if (failReads) throw Exception('keystore unavailable');
    return super.read(key);
  }

  @override
  Future<void> write(String key, String value) async {
    if (failWrites) throw Exception('keystore unavailable');
    return super.write(key, value);
  }

  @override
  Future<void> delete(String key) async {
    if (failDeletes) throw Exception('keystore unavailable');
    return super.delete(key);
  }

  @override
  Future<Map<String, String>> readAll() async {
    if (failDeletes || failReads) throw Exception('keystore unavailable');
    return super.readAll();
  }
}

AppState _appWith(SecureKv kv, FakeServer server) {
  final api = ApiClient(baseUrl: testApiBase, httpClient: server.client, tokens: TokenStore(kv));
  final repo = Repository(api);
  return AppState(api: api, repo: repo, drafts: DraftStore(kv), kv: kv);
}

http.Response _html(int status) => http.Response('<html>Sign in to the Wi-Fi</html>', status,
    headers: <String, String>{'content-type': 'text/html'});

Map<String, dynamic> _q(String id) => <String, dynamic>{
      'id': id,
      'question': 'What is 2 + 2?',
      'choices': <String, String>{'A': '3', 'B': '4'},
      'answer_format': 'multiple_choice',
    };

void main() {
  group('no verdict is invented from an unreadable reply', () {
    test('a 200 HTML page (captive portal) on a practice answer is an error, not "Not correct"', () async {
      final server = FakeServer({
        'POST /v1/practice/sessions/s1/answer': (r) => _html(200),
      });
      final h = Harness(server, stored: signedInStore());
      await expectLater(
        h.repo.answer('s1', 'q1', 'B'),
        throwsA(isA<ApiException>().having((e) => e.code, 'code', 'bad_response')),
      );
    });

    test('a JSON reply without `correct` is not read as wrong', () async {
      final server = FakeServer({
        'POST /v1/practice/sessions/s1/answer': (r) => jsonResponse(200, <String, dynamic>{}),
        'POST /v1/learning/mistakes/m1/answer': (r) => jsonResponse(200, {'mistake': <String, dynamic>{}}),
        'POST /v1/check': (r) => jsonResponse(200, {'headline': ''}),
      });
      final h = Harness(server, stored: signedInStore());
      final bad = throwsA(isA<ApiException>().having((e) => e.code, 'code', 'bad_response'));
      await expectLater(h.repo.answer('s1', 'q1', 'B'), bad);
      await expectLater(h.repo.fixAnswer('m1', 'q1', 'B'), bad);
      await expectLater(
          h.repo.check(cartridge: 'sat_math', questionId: 'q1', working: 'x=1', attemptKey: 'chk12345678'),
          bad);
    });

    test('an empty 200 body is still fine where no verdict is expected', () async {
      final server = FakeServer({
        'POST /v1/auth/logout': (r) => http.Response('', 200),
      });
      final h = Harness(server, stored: signedInStore());
      await h.repo.signOutOnServer();
      expect(server.callsTo('POST', '/v1/auth/logout'), hasLength(1));
    });

    test('an unreadable refresh reply keeps the session (only a refusal ends it)', () async {
      final server = FakeServer({
        'GET /v1/me': (r) => jsonResponse(401, {'detail': 'sign in first', 'code': 'auth_required'}),
        'POST /v1/auth/refresh': (r) => _html(200),
      });
      final h = Harness(server, stored: signedInStore());
      var ended = 0;
      h.api.onSessionEnded = () => ended++;
      await expectLater(h.repo.me(), throwsA(isA<ApiException>()));
      expect(ended, 0);
      expect(h.tokens.refresh, 'refresh-1');
      expect(h.kv.data['auth.access'], 'access-1');
    });
  });

  group('secure storage failures', () {
    test('start() with an unreadable keystore shows sign-in instead of spinning forever', () async {
      final server = FakeServer({'GET /v1/platform': (r) => jsonResponse(200, platformJson())});
      final app = _appWith(BrokenKv(failReads: true), server);
      await app.start();
      expect(app.status, AuthStatus.signedOut);
    });

    test('sign-out ends the session even when the keystore cannot delete', () async {
      final kv = BrokenKv(failDeletes: true)..data.addAll(signedInStore());
      final server = FakeServer({'POST /v1/auth/logout': (r) => jsonResponse(200, {'signed_out': true})});
      final app = _appWith(kv, server);
      await app.api.tokens.load();
      app.status = AuthStatus.signedIn;
      await app.signOut();
      expect(app.status, AuthStatus.signedOut);
      expect(app.api.tokens.hasSession, isFalse);
    });

    test('choosing an exam applies even when it cannot be remembered', () async {
      final app = _appWith(BrokenKv(failWrites: true), FakeServer());
      var notified = 0;
      app.addListener(() => notified++);
      await app.selectExam('gre_quant');
      expect(app.selectedCartridge, 'gre_quant');
      expect(notified, 1);
    });
  });

  group('practice', () {
    Map<String, Handler> routes({required http.Response Function() summary, bool done = false}) => {
          'GET /v1/practice/sessions/active': (r) => jsonResponse(200, {'sessions': <dynamic>[]}),
          'POST /v1/practice/sessions': (r) =>
              jsonResponse(200, {'session_id': 's1', 'cartridge': 'sat_math', 'length': 1}),
          'GET /v1/practice/sessions/s1/next': (r) => jsonResponse(200, {'done': done, 'item': done ? null : _q('q1')}),
          'POST /v1/practice/sessions/s1/answer': (r) =>
              jsonResponse(200, {'correct': true, 'correct_answer': 'B', 'response': 'B'}),
          'GET /v1/practice/sessions/s1/summary': (r) => summary(),
        };

    test('a failed summary does not reopen the answered question for another answer', () async {
      var done = false;
      final server = FakeServer();
      final h = Harness(server, stored: signedInStore());
      server.routes.addAll(routes(summary: () => jsonResponse(503, {'code': 'server_error'})));
      server.routes['GET /v1/practice/sessions/s1/next'] =
          (r) => jsonResponse(200, {'done': done, 'item': done ? null : _q('q1')});
      final c = PracticeController(repo: h.repo, drafts: h.drafts, accountId: () => 's_test');
      await c.start('sat_math');
      c.toggleChoice('B');
      await c.submit();
      done = true;
      await c.next();
      expect(c.stage, PracticeStage.failed);
      expect(c.question, isNull);
      expect(c.canSubmit, isFalse);
    });

    test('a double tap on Next asks for one question, not two', () async {
      final server = FakeServer();
      final h = Harness(server, stored: signedInStore());
      server.routes.addAll(routes(summary: () => jsonResponse(200, {'answered': 1, 'correct': 1})));
      final c = PracticeController(repo: h.repo, drafts: h.drafts, accountId: () => 's_test');
      await c.start('sat_math');
      c.toggleChoice('B');
      await c.submit();
      final before = server.callsTo('GET', '/v1/practice/sessions/s1/next').length;
      await Future.wait([c.next(), c.next()]);
      expect(server.callsTo('GET', '/v1/practice/sessions/s1/next').length, before + 1);
    });
  });

  test('My mistakes: a slow reply for the exam just left does not replace the new list', () async {
    final slow = Completer<http.Response>();
    final server = FakeServer();
    final h = Harness(server, stored: signedInStore());
    final client = _RoutingClient({
      'sat_math': () => slow.future,
      'gre_quant': () async => jsonResponse(200, {
            'mistakes': [
              {'id': 'g1', 'name': 'GRE mistake', 'state': 'detected'}
            ]
          }),
    });
    final api = ApiClient(baseUrl: testApiBase, httpClient: client, tokens: h.tokens);
    final c = MistakesController(Repository(api));
    final first = c.load('sat_math');
    await c.load('gre_quant');
    slow.complete(jsonResponse(200, {
      'mistakes': [
        {'id': 's1', 'name': 'SAT mistake', 'state': 'detected'}
      ]
    }));
    await first;
    expect(c.items.single.name, 'GRE mistake');
  });

  testWidgets('dark mode: the guardian approval button stays readable on the yellow card', (tester) async {
    final h = Harness(FakeServer(), stored: signedInStore());
    const me = Me(id: 's_test', email: 'a@example.test', guardianState: 'pending');
    await tester.pumpWidget(MultiProvider(
      providers: [Provider<Repository>.value(value: h.repo)],
      child: MaterialApp(
        theme: buildTheme(Brightness.dark),
        home: const Scaffold(body: GuardianBanner(me: me)),
      ),
    ));
    final button = tester.widget<OutlinedButton>(find.byKey(const Key('guardian-ask')));
    final fg = button.style!.foregroundColor!.resolve(<WidgetState>{});
    expect(fg, Brand.ink);
  });
}

/// Answers GET /v1/learning/mistakes per cartridge, each with its own timing.
class _RoutingClient extends http.BaseClient {
  _RoutingClient(this.byCartridge);

  final Map<String, Future<http.Response> Function()> byCartridge;

  @override
  Future<http.StreamedResponse> send(http.BaseRequest request) async {
    final r = await byCartridge[request.url.queryParameters['cartridge']]!();
    return http.StreamedResponse(Stream<List<int>>.value(r.bodyBytes), r.statusCode, headers: r.headers);
  }
}
