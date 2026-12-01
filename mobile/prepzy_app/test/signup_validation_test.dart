import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:provider/provider.dart';
import 'package:prepzy_app/screens/sign_up_screen.dart';
import 'package:prepzy_app/state/app_state.dart';
import 'package:prepzy_app/util/links.dart';
import 'package:prepzy_app/util/validators.dart';
import 'package:prepzy_app/config.dart';
import 'package:prepzy_app/theme.dart';

import 'support/fake_server.dart';

void main() {
  group('Validators', () {
    test('email', () {
      expect(Validators.email(''), isNotNull);
      expect(Validators.email('nope'), isNotNull);
      expect(Validators.email('a@b'), isNotNull);
      expect(Validators.email('asha@example.test'), isNull);
    });

    test('password needs 8 characters (server: min_length 8)', () {
      expect(Validators.password('1234567'), isNotNull);
      expect(Validators.password('12345678'), isNull);
    });

    test('birth year range matches the server (1940 to 2025)', () {
      expect(Validators.birthYear('', currentYear: 2026), isNotNull);
      expect(Validators.birthYear('abcd', currentYear: 2026), isNotNull);
      expect(Validators.birthYear('1939', currentYear: 2026), isNotNull);
      expect(Validators.birthYear('2026', currentYear: 2026), isNotNull);
      expect(Validators.birthYear('2025', currentYear: 2026), isNull);
      expect(Validators.birthYear('1940', currentYear: 2026), isNull);
    });

    test('possibly under 18 follows consent.possibly_minor', () {
      // In 2026: (2026 - year - 1) < 18 means born after 2007.
      expect(Validators.possiblyMinor(2008, currentYear: 2026), isTrue);
      expect(Validators.possiblyMinor(2007, currentYear: 2026), isFalse);
      expect(Validators.possiblyMinor(2012, currentYear: 2026), isTrue);
      expect(Validators.possiblyMinor(1999, currentYear: 2026), isFalse);
      expect(Validators.possiblyMinor(null, currentYear: 2026), isFalse);
    });

    test('guardian email is required for a possible minor and must not be the student\'s own', () {
      expect(Validators.guardianEmail('', required: true), isNotNull);
      expect(Validators.guardianEmail('', required: false), isNull);
      expect(Validators.guardianEmail('bad', required: true), isNotNull);
      expect(
        Validators.guardianEmail('ASHA@example.test', required: true, ownEmail: 'asha@example.test'),
        isNotNull,
      );
      expect(
        Validators.guardianEmail('parent@example.test', required: true, ownEmail: 'asha@example.test'),
        isNull,
      );
    });

    test('terms must be ticked', () {
      expect(Validators.terms(false), isNotNull);
      expect(Validators.terms(true), isNull);
    });
  });

  group('SignUpScreen', () {
    late FakeServer server;
    late Harness h;
    final opened = <Uri>[];

    setUp(() {
      opened.clear();
      server = FakeServer({
        'POST /v1/auth/signup': (r) => jsonResponse(200, {
              'student_id': 's_test',
              'token': 'access-1',
              'refresh_token': 'refresh-1',
              'expires_in': 900,
              'consent_required': false,
            }),
        'GET /v1/me': (r) => jsonResponse(200, meJson()),
      });
      h = Harness(server);
    });

    Future<void> pump(WidgetTester tester) async {
      tester.view.physicalSize = const Size(900, 3000);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      await tester.pumpWidget(
        MultiProvider(
          providers: [
            Provider<AppConfig>.value(value: Harness.config),
            Provider<LinkOpener>.value(value: (Uri u) async {
              opened.add(u);
              return true;
            }),
            ChangeNotifierProvider<AppState>.value(value: h.app),
          ],
          child: MaterialApp(
            theme: buildTheme(Brightness.light),
            home: SignUpScreen(now: DateTime(2026, 11, 19)),
          ),
        ),
      );
    }

    Future<void> fillValid(WidgetTester tester, {String birthYear = '2000'}) async {
      await tester.enterText(find.byKey(const Key('signup-name')), 'Asha');
      await tester.enterText(find.byKey(const Key('signup-email')), 'asha@example.test');
      await tester.enterText(find.byKey(const Key('signup-password')), 'longenough');
      await tester.enterText(find.byKey(const Key('signup-birth-year')), birthYear);
      await tester.pump();
    }

    testWidgets('the terms checkbox is required and nothing is sent without it', (tester) async {
      await pump(tester);
      await fillValid(tester);
      await tester.tap(find.byKey(const Key('signup-submit')));
      await tester.pump();
      expect(find.byKey(const Key('signup-terms-error')), findsOneWidget);
      expect(server.calls, isEmpty);
    });

    testWidgets('research consent starts off and is not a way around the terms checkbox', (tester) async {
      await pump(tester);
      final research = tester.widget<Checkbox>(find.byKey(const Key('signup-research')));
      expect(research.value, isFalse);
      final terms = tester.widget<Checkbox>(find.byKey(const Key('signup-terms')));
      expect(terms.value, isFalse);
    });

    testWidgets('an adult signs up with accept_terms true and research_consent false by default', (tester) async {
      await pump(tester);
      await fillValid(tester);
      await tester.tap(find.byKey(const Key('signup-terms')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('signup-submit')));
      await tester.pump();
      await tester.pump();
      final body = server.callsTo('POST', '/v1/auth/signup').single.json;
      expect(body['accept_terms'], isTrue);
      expect(body['research_consent'], isFalse);
      expect(body['birth_year'], 2000);
      expect(body.containsKey('guardian_email'), isFalse);
    });

    testWidgets('under 18 shows the guardian email field and explains that AI stays off', (tester) async {
      await pump(tester);
      expect(find.byKey(const Key('signup-guardian-email')), findsNothing);
      await tester.enterText(find.byKey(const Key('signup-birth-year')), '2010');
      await tester.pump();
      expect(find.byKey(const Key('signup-guardian-email')), findsOneWidget);
      expect(find.textContaining('stay off until your guardian approves'), findsOneWidget);
      // A possible minor is not offered the research choice.
      expect(find.byKey(const Key('signup-research')), findsNothing);
    });

    testWidgets('the guardian email is required under 18 and is sent with the sign-up', (tester) async {
      await pump(tester);
      await fillValid(tester, birthYear: '2010');
      await tester.tap(find.byKey(const Key('signup-terms')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('signup-submit')));
      await tester.pump();
      expect(server.calls, isEmpty); // guardian email missing
      await tester.enterText(
          find.byKey(const Key('signup-guardian-email')), 'parent@example.test');
      await tester.pump();
      await tester.tap(find.byKey(const Key('signup-submit')));
      await tester.pump();
      await tester.pump();
      final body = server.callsTo('POST', '/v1/auth/signup').single.json;
      expect(body['guardian_email'], 'parent@example.test');
      expect(body['research_consent'], isFalse);
    });

    testWidgets('the terms sentence is one Text with two tappable links', (tester) async {
      await pump(tester);
      final rich = find.byWidgetPredicate((w) =>
          w is RichText &&
          w.text.toPlainText(includeSemanticsLabels: false) ==
              'I accept the Terms of Service and the Privacy Notice.');
      expect(rich, findsOneWidget);
    });

    testWidgets('the password can be shown and hidden', (tester) async {
      await pump(tester);
      expect(find.byTooltip('Show password'), findsOneWidget);
      await tester.tap(find.byTooltip('Show password'));
      await tester.pump();
      expect(find.byTooltip('Hide password'), findsOneWidget);
    });
  });
}
