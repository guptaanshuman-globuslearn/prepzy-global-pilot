import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:provider/provider.dart';
import 'package:prepzy_app/api/api_client.dart';
import 'package:prepzy_app/api/api_exception.dart';
import 'package:prepzy_app/models/exams.dart';
import 'package:prepzy_app/models/mistake.dart';
import 'package:prepzy_app/repository.dart';
import 'package:prepzy_app/screens/fix_line_screen.dart';
import 'package:prepzy_app/screens/fresh_question_screen.dart';
import 'package:prepzy_app/screens/mistakes_screen.dart';
import 'package:prepzy_app/state/app_state.dart';
import 'package:prepzy_app/theme.dart';
import 'package:prepzy_app/widgets/common.dart';

import 'support/fake_server.dart';

Mistake _mistake({bool repair = false, String action = 'twin', String cartridge = 'sat_math'}) =>
    Mistake.fromJson(<String, dynamic>{
      'id': 'm1',
      'name': 'Sign error',
      'state': 'diagnosed',
      'cartridge': cartridge,
      'misconception': 'sign_flip',
      'next_step': {'action': action, 'label': 'Solve a fresh question'},
      'repair': repair
          ? {'item_id': 'sat-lin-007', 'line': 2, 'text': '2x = 7 + 3', 'before': <String>[], 'prompt': 'Rewrite it.'}
          : null,
    });

Future<void> _pumpDetail(WidgetTester tester, Harness h, Mistake m) async {
  tester.view.physicalSize = const Size(800, 2000);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);
  await tester.pumpWidget(MultiProvider(
    providers: [
      Provider<Repository>.value(value: h.repo),
      ChangeNotifierProvider<AppState>.value(value: h.app),
    ],
    child: MaterialApp(
      theme: buildTheme(Brightness.light),
      home: Scaffold(body: SingleChildScrollView(child: MistakeDetail(key: UniqueKey(), mistake: m))),
    ),
  ));
}

void main() {
  test('sign-out ends the local session at once and tells the server in the background', () async {
    final reply = Completer<http.Response>();
    final h = Harness(FakeServer(), stored: signedInStore());
    final api = ApiClient(
      baseUrl: testApiBase,
      httpClient: _HangingClient(reply.future),
      tokens: h.tokens,
    );
    final app = AppState(api: api, repo: Repository(api), drafts: h.drafts, kv: h.kv);
    await h.tokens.load();
    app.status = AuthStatus.signedIn;
    // The server never answers during this await; sign-out must not wait for it.
    await app.signOut().timeout(const Duration(seconds: 1));
    expect(app.status, AuthStatus.signedOut);
    expect(h.tokens.hasSession, isFalse);
    reply.complete(jsonResponse(200, {'signed_out': true}));
  });

  test('sign-out still sends the refresh token to the server', () async {
    final server = FakeServer({'POST /v1/auth/logout': (r) => jsonResponse(200, {'signed_out': true})});
    final h = Harness(server, stored: signedInStore());
    await h.tokens.load();
    await h.app.signOut();
    await Future<void>.delayed(Duration.zero);
    expect(server.callsTo('POST', '/v1/auth/logout').single.json['refresh_token'], 'refresh-1');
  });

  testWidgets('a wrong password says so plainly, with no Try again', (tester) async {
    final e = ApiException(status: 401, code: 'bad_credentials', detail: 'email or password is wrong');
    await tester.pumpWidget(MaterialApp(home: Scaffold(body: ErrorPanel(error: e, onRetry: () {}))));
    expect(find.textContaining('Email or password is not right'), findsOneWidget);
    expect(find.text('Try again'), findsNothing);
  });

  test('two calls failing on one refused refresh show sign-in once', () async {
    final server = FakeServer({
      'GET /v1/me': (r) => jsonResponse(401, {'detail': 'sign in first', 'code': 'auth_required'}),
      'GET /v1/practice/sessions/active': (r) =>
          jsonResponse(401, {'detail': 'sign in first', 'code': 'auth_required'}),
      'POST /v1/auth/refresh': (r) => jsonResponse(401, {'detail': 'invalid refresh token'}),
    });
    final h = Harness(server, stored: signedInStore());
    var ended = 0;
    h.api.onSessionEnded = () => ended++;
    await Future.wait<Object?>([
      h.repo.me().then<Object?>((v) => v, onError: (Object _) => null),
      h.repo.activeSessions().then<Object?>((v) => v, onError: (Object _) => null),
    ]);
    expect(ended, 1);
    expect(server.callsTo('POST', '/v1/auth/refresh'), hasLength(1));
  });

  group('My mistakes opens the fix loop', () {
    testWidgets('a mistake with a proven wrong line opens Fix this line', (tester) async {
      final h = Harness(
          FakeServer({
            'GET /v1/learning/mistakes': (r) => jsonResponse(200, {'mistakes': <dynamic>[]}),
          }),
          stored: signedInStore());
      await _pumpDetail(tester, h, _mistake(repair: true));
      expect(find.byKey(const Key('mistake-fresh')), findsNothing);
      await tester.tap(find.byKey(const Key('mistake-fix-line')));
      await tester.pumpAndSettle();
      expect(find.byType(FixLineScreen), findsOneWidget);
    });

    testWidgets('otherwise a fresh question, when the next step is one to do now', (tester) async {
      final h = Harness(FakeServer(), stored: signedInStore());
      await _pumpDetail(tester, h, _mistake());
      expect(find.byKey(const Key('mistake-fix-line')), findsNothing);
      await tester.tap(find.byKey(const Key('mistake-fresh')));
      await tester.pumpAndSettle();
      expect(find.byType(FreshQuestionScreen), findsOneWidget);
    });

    testWidgets('nothing to do now, or a section that is not open: no button', (tester) async {
      final h = Harness(FakeServer(), stored: signedInStore());
      await _pumpDetail(tester, h, _mistake(action: 'wait'));
      expect(find.byKey(const Key('mistake-fresh')), findsNothing);
      await _pumpDetail(tester, h, _mistake(cartridge: 'act_math'));
      expect(find.byKey(const Key('mistake-fresh')), findsNothing);
    });
  });

  testWidgets('a section the server has switched off is not open in the fix loop', (tester) async {
    final h = Harness(FakeServer(), stored: signedInStore());
    h.app.platform = const PlatformInfo(comingSoon: <String>{}, disabledFamilies: <String>{'sat'});
    expect(h.app.openCartridges, isNot(contains('sat_math')));
    expect(h.app.openCartridges, contains('gre_quant'));
    await tester.pumpWidget(MaterialApp(
      home: FixLineScreen(
        api: h.repo,
        openExams: h.app.openCartridges,
        cartridge: 'sat_math',
        questionId: 'q1',
      ),
    ));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('fix-not-open')), findsOneWidget);
    expect(h.server.calls, isEmpty);
  });
}

class _HangingClient extends http.BaseClient {
  _HangingClient(this.reply);
  final Future<http.Response> reply;

  @override
  Future<http.StreamedResponse> send(http.BaseRequest request) async {
    final r = await reply;
    return http.StreamedResponse(Stream<List<int>>.value(r.bodyBytes), r.statusCode, headers: r.headers);
  }
}
