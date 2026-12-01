import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:provider/provider.dart';
import 'package:prepzy_app/screens/practice_screen.dart';
import 'package:prepzy_app/state/app_state.dart';
import 'package:prepzy_app/state/practice_controller.dart';
import 'package:prepzy_app/theme.dart';
import 'package:prepzy_app/widgets/common.dart';

import 'support/fake_server.dart';

void main() {
  testWidgets('practice: question with converted maths, 48 dp choices, and the server\'s verdict', (tester) async {
    tester.view.physicalSize = const Size(500, 1400);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    final server = FakeServer({
      'GET /v1/practice/sessions/active': (r) => jsonResponse(200, {'sessions': <dynamic>[]}),
      'POST /v1/practice/sessions': (r) => jsonResponse(
          200, {'session_id': 'p1', 'cartridge': 'sat_math', 'length': 10}),
      'GET /v1/practice/sessions/p1/next': (r) => jsonResponse(200, {
            'done': false,
            'item': {
              'id': 'sat-adv-001',
              'question': 'What is the positive solution to x^2 - 5x - 14 = 0?',
              'choices': {'A': '2', 'B': '5', 'C': '7', 'D': '14'},
              'answer_format': 'multiple_choice',
              'position': 1,
              'total': 10,
            },
          }),
      'POST /v1/practice/sessions/p1/answer': (r) => jsonResponse(200, {
            'correct': true,
            'correct_answer': 'C (7)',
            'response': 'C',
            'solution': ['(x - 7)(x + 2) = 0'],
            'progress': {'finished': false},
          }),
    });
    final h = Harness(server, stored: signedInStore());
    final controller =
        PracticeController(repo: h.repo, drafts: h.drafts, accountId: () => 's_test');
    await h.app.refreshPlatform();

    await tester.pumpWidget(
      MultiProvider(
        providers: [
          ChangeNotifierProvider<AppState>.value(value: h.app),
          ChangeNotifierProvider<PracticeController>.value(value: controller),
        ],
        child: MaterialApp(
          theme: buildTheme(Brightness.light),
          home: const Scaffold(body: PracticeScreen()),
        ),
      ),
    );

    // Start screen offers only the open exams.
    expect(find.text('SAT Math'), findsOneWidget);
    expect(find.text('GRE Quant'), findsOneWidget);
    expect(find.text('GMAT Quant'), findsOneWidget);
    expect(find.text('ACT Math'), findsNothing);

    await tester.tap(find.byKey(const Key('practice-start')));
    await tester.pumpAndSettle();

    // x^2 is shown as x² (port of web mathText).
    expect(find.text('What is the positive solution to x² - 5x - 14 = 0?'), findsOneWidget);
    expect(find.byType(ChoiceButton), findsNWidgets(4));
    for (final e in find.byType(ChoiceButton).evaluate()) {
      expect(tester.getSize(find.byWidget(e.widget)).height, greaterThanOrEqualTo(48));
    }

    await tester.tap(find.text('7'));
    await tester.pump();
    await tester.tap(find.byKey(const Key('practice-submit')));
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('practice-verdict')), findsOneWidget);
    expect(find.text('Correct'), findsOneWidget);
    expect(find.text('Next question'), findsOneWidget);
  });
}
