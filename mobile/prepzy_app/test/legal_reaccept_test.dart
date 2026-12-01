import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:provider/provider.dart';
import 'package:prepzy_app/app.dart';
import 'package:prepzy_app/config.dart';
import 'package:prepzy_app/repository.dart';
import 'package:prepzy_app/state/app_state.dart';
import 'package:prepzy_app/util/drafts.dart';
import 'package:prepzy_app/util/links.dart';

import 'support/fake_server.dart';

/// A 403 `legal_reaccept_required` from ANY protected route must send the student to the accept-updated-terms
/// screen; accepting calls POST /v1/me/legal and the app carries on.
void main() {
  Future<void> pumpApp(WidgetTester tester, Harness h) async {
    tester.view.physicalSize = const Size(500, 1200);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    await tester.pumpWidget(
      MultiProvider(
        providers: [
          Provider<AppConfig>.value(value: Harness.config),
          Provider<LinkOpener>.value(value: (Uri u) async => true),
          Provider<Repository>.value(value: h.repo),
          Provider<DraftStore>.value(value: h.drafts),
          ChangeNotifierProvider<AppState>.value(value: h.app),
        ],
        child: const PrepzyApp(),
      ),
    );
  }

  testWidgets('a 403 legal_reaccept_required from a practice call shows the accept screen, then carries on',
      (tester) async {
    var accepted = false;
    final server = FakeServer({
      'GET /v1/platform': (r) => jsonResponse(200, platformJson()),
      'GET /v1/me': (r) => jsonResponse(200, meJson()),
      'GET /v1/practice/sessions/active': (r) => accepted
          ? jsonResponse(200, {'sessions': <dynamic>[]})
          : jsonResponse(403, {
              'detail': 'Please read and accept the updated Terms and Privacy Notice to continue.',
              'code': 'legal_reaccept_required',
              'required': ['terms', 'privacy'],
            }),
      'POST /v1/me/legal': (r) {
        accepted = true;
        return jsonResponse(200, {
          'versions': {'terms': 'v2', 'privacy': 'v2'},
          'required': <String>[],
          'first_time': false,
          'research': false,
        });
      },
    });
    final h = Harness(server, stored: signedInStore());
    await pumpApp(tester, h);
    unawaited(h.app.start());
    await tester.pumpAndSettle();

    // Signed in: Today.
    expect(find.byKey(const Key('today-practise')), findsOneWidget);

    // The student starts practising; the server says the terms changed.
    await tester.tap(find.byKey(const Key('today-practise')));
    await tester.pumpAndSettle();

    expect(h.app.status, AuthStatus.needsLegal);
    expect(find.byKey(const Key('accept-checkbox')), findsOneWidget);
    expect(find.byKey(const Key('today-practise')), findsNothing);

    // The accept button stays off until the box is ticked.
    final button = tester.widget<FilledButton>(find.byKey(const Key('accept-button')));
    expect(button.onPressed, isNull);

    await tester.tap(find.byKey(const Key('accept-checkbox')));
    await tester.pump();
    await tester.tap(find.byKey(const Key('accept-button')));
    await tester.pumpAndSettle();

    final post = server.callsTo('POST', '/v1/me/legal').single;
    expect(post.json['accept'], ['terms', 'privacy']);
    expect(h.app.status, AuthStatus.signedIn);
    expect(find.byKey(const Key('today-practise')), findsOneWidget);
  });

  testWidgets('GET /v1/me listing documents in legal.required also shows the accept screen', (tester) async {
    final server = FakeServer({
      'GET /v1/platform': (r) => jsonResponse(200, platformJson()),
      'GET /v1/me': (r) => jsonResponse(200, meJson(legalRequired: ['terms'])),
    });
    final h = Harness(server, stored: signedInStore());
    await pumpApp(tester, h);
    unawaited(h.app.start());
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('accept-checkbox')), findsOneWidget);
  });

  testWidgets('an expired session that cannot be refreshed lands on sign-in', (tester) async {
    final server = FakeServer({
      'GET /v1/platform': (r) => jsonResponse(200, platformJson()),
      'GET /v1/me': (r) => jsonResponse(401, {'detail': 'sign in first', 'code': 'auth_required'}),
      'POST /v1/auth/refresh': (r) =>
          jsonResponse(401, {'detail': 'invalid refresh token', 'code': 'session_expired'}),
    });
    final h = Harness(server, stored: signedInStore());
    await pumpApp(tester, h);
    unawaited(h.app.start());
    await tester.pumpAndSettle();
    expect(h.app.status, AuthStatus.signedOut);
    expect(find.text('Sign in'), findsWidgets);
  });

  test('AppState: acceptUpdatedTerms posts exactly the documents the server listed', () async {
    final server = FakeServer({
      'GET /v1/me': (r) => jsonResponse(200, meJson(legalRequired: ['privacy'])),
      'POST /v1/me/legal': (r) => jsonResponse(200, {'required': <String>[], 'research': false}),
    });
    final h = Harness(server, stored: signedInStore());
    await h.app.start();
    // /v1/platform is not routed in this fake: the app falls back to the built-in open list.
    expect(h.app.status, AuthStatus.needsLegal);
    expect(h.app.legalRequired, ['privacy']);
    await h.app.acceptUpdatedTerms();
    expect(server.callsTo('POST', '/v1/me/legal').single.json['accept'], ['privacy']);
  });
}
