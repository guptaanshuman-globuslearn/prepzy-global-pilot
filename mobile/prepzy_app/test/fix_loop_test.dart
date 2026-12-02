import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:provider/provider.dart';
import 'package:prepzy_app/api/api_exception.dart';
import 'package:prepzy_app/api/fix_api.dart';
import 'package:prepzy_app/models/check.dart';
import 'package:prepzy_app/models/fix.dart';
import 'package:prepzy_app/models/mistake.dart';
import 'package:prepzy_app/screens/check_screen.dart';
import 'package:prepzy_app/screens/fix_line_screen.dart';
import 'package:prepzy_app/screens/fresh_question_screen.dart';
import 'package:prepzy_app/screens/mistakes_screen.dart';
import 'package:prepzy_app/state/app_state.dart';
import 'package:prepzy_app/theme.dart';
import 'package:prepzy_app/widgets/common.dart';

import 'support/fake_server.dart';

/// A fake of the fix-loop API. Each reply is a queue: a [ApiException] in the queue is thrown, anything else is
/// returned. Every call is recorded.
class FakeFixApi implements FixApi {
  final List<Object> mistakesReplies = <Object>[];
  final List<Object> repairReplies = <Object>[];
  final List<Object> nextReplies = <Object>[];
  final List<Object> answerReplies = <Object>[];
  final List<String> calls = <String>[];
  final List<String> repairBodies = <String>[];
  final List<Object> answerResponses = <Object>[];

  T _take<T>(List<Object> q) {
    final v = q.length > 1 ? q.removeAt(0) : q.first;
    if (v is ApiException) throw v;
    return v as T;
  }

  @override
  Future<List<Mistake>> mistakes(String cartridge) async {
    calls.add('mistakes $cartridge');
    return _take<List<Mistake>>(mistakesReplies);
  }

  @override
  Future<RepairOutcome> repairLine(String mistakeId, String working) async {
    calls.add('repair $mistakeId');
    repairBodies.add(working);
    return _take<RepairOutcome>(repairReplies);
  }

  @override
  Future<FixNext> fixNext(String mistakeId) async {
    calls.add('next $mistakeId');
    return _take<FixNext>(nextReplies);
  }

  @override
  Future<FixAnswer> fixAnswer(String mistakeId, String itemId, Object response,
      {String? working}) async {
    calls.add('answer $mistakeId $itemId');
    answerResponses.add(response);
    return _take<FixAnswer>(answerReplies);
  }
}

Map<String, dynamic> mistakeJson({
  String id = 'm1',
  bool withRepair = true,
  String action = 'twin',
  String label = 'Solve 2 fresh questions',
  String state = 'diagnosed',
}) =>
    <String, dynamic>{
      'id': id,
      'name': 'Sign error when moving a term across',
      'state': state,
      'cartridge': 'sat_math',
      'misconception': 'sign_flip',
      'skill_name': 'Linear equations',
      'next_step': {'action': action, 'label': label},
      'repair': withRepair
          ? {
              'item_id': 'sat-lin-007',
              'line': 2,
              'text': '2x = 7 + 3 - 1',
              'before': ['2x + 3 = 7'],
              'prompt':
                  'Line 2 is where it first goes wrong. Rewrite your working from that line.',
            }
          : null,
    };

Mistake mistake({bool withRepair = true}) =>
    Mistake.fromJson(mistakeJson(withRepair: withRepair));

FixNext nextWithItem() => FixNext.fromJson(<String, dynamic>{
      'mistake': mistakeJson(withRepair: false),
      'item': {
        'id': 'twin-sat-lin-007-1',
        'question': 'If 3x + 4 = 10, what is x?',
        'choices': {'A': '-2', 'B': '2', 'C': '14/3', 'D': '6'},
        'answer_format': 'multiple_choice',
      },
      'show_working': false,
      'key_idea': 'Subtract the same number from both sides.',
      'unavailable': null,
    });

const Set<String> liveExams = <String>{'sat_math', 'gre_quant', 'gmat_quant'};

ApiException offline() => ApiException(status: 0, code: 'offline');

void tall(WidgetTester tester) {
  tester.view.physicalSize = const Size(800, 2400);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);
}

Widget host(Widget child) =>
    MaterialApp(theme: buildTheme(Brightness.light), home: child);

void main() {
  group('Fix this line', () {
    testWidgets(
        'shows the proven wrong line and only the server\'s verdict; input is kept',
        (tester) async {
      tall(tester);
      final api = FakeFixApi()
        ..mistakesReplies.add(<Mistake>[mistake()])
        ..repairReplies.addAll(<Object>[
          RepairOutcome.fromJson({
            'repaired': false,
            'verdict': 'incorrect',
            'message': 'Not yet: line 2 still does not follow.',
          }),
          RepairOutcome.fromJson({
            'repaired': true,
            'verdict': 'correct',
            'message':
                'That step is right now, and the working reaches the answer.',
          }),
        ]);
      await tester.pumpWidget(host(FixLineScreen(
          api: api,
          openExams: liveExams,
          cartridge: 'sat_math',
          questionId: 'sat-lin-007',
          misconception: 'sign_flip')));
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('fix-wrong-line')), findsOneWidget);
      expect(find.text('Where it first goes wrong, line 2:'), findsOneWidget);

      // nothing is sent without text
      await tester.tap(find.byKey(const Key('fix-submit')));
      await tester.pump();
      expect(find.byKey(const Key('fix-note')), findsOneWidget);
      expect(api.calls.where((c) => c.startsWith('repair')), isEmpty);

      await tester.enterText(
          find.byKey(const Key('fix-working-field')), '2x = 7 - 3\nx = 3');
      await tester.tap(find.byKey(const Key('fix-submit')));
      await tester.pumpAndSettle();
      expect(api.calls, contains('repair m1'));
      expect(api.repairBodies.single, '2x = 7 - 3\nx = 3');
      expect(find.text('Not yet.'), findsOneWidget);
      expect(
          find.text('Not yet: line 2 still does not follow.'), findsOneWidget);
      expect(find.byKey(const Key('fix-next')), findsNothing);
      // the student's text stays in the box
      expect(find.text('2x = 7 - 3\nx = 3'), findsOneWidget);

      await tester.enterText(
          find.byKey(const Key('fix-working-field')), '2x = 4\nx = 2');
      await tester.tap(find.byKey(const Key('fix-submit')));
      await tester.pumpAndSettle();
      expect(find.text('Fixed.'), findsOneWidget);
      expect(find.byKey(const Key('fix-next')), findsOneWidget);

      // then a fresh question for the same mistake
      api.nextReplies.add(nextWithItem());
      await tester.ensureVisible(find.byKey(const Key('fix-next')));
      await tester.tap(find.byKey(const Key('fix-next')));
      await tester.pumpAndSettle();
      expect(find.byType(FreshQuestionScreen), findsOneWidget);
      expect(api.calls.last, 'next m1');
    });

    testWidgets(
        'fails closed: "repaired" without a correct verdict is never shown as fixed',
        (tester) async {
      tall(tester);
      final api = FakeFixApi()
        ..mistakesReplies.add(<Mistake>[mistake()])
        ..repairReplies.add(RepairOutcome.fromJson({
          'repaired': true,
          'verdict': 'needs_review',
          'message':
              'We could not check this line. Write it as an equation, or skip to a fresh question.',
        }));
      await tester.pumpWidget(host(FixLineScreen(
          api: api,
          openExams: liveExams,
          cartridge: 'sat_math',
          questionId: 'sat-lin-007',
          misconception: 'sign_flip')));
      await tester.pumpAndSettle();
      await tester.enterText(
          find.byKey(const Key('fix-working-field')), 'x = 2');
      await tester.tap(find.byKey(const Key('fix-submit')));
      await tester.pumpAndSettle();
      expect(find.text('Fixed.'), findsNothing);
      expect(find.text('Not checked.'), findsOneWidget);
      expect(find.byKey(const Key('fix-next')), findsNothing);
    });

    testWidgets('an error keeps the input and offers exactly one retry',
        (tester) async {
      tall(tester);
      final api = FakeFixApi()
        ..mistakesReplies.add(<Mistake>[mistake()])
        ..repairReplies.add(offline());
      await tester.pumpWidget(host(FixLineScreen(
          api: api,
          openExams: liveExams,
          cartridge: 'sat_math',
          questionId: 'sat-lin-007',
          misconception: 'sign_flip')));
      await tester.pumpAndSettle();
      await tester.enterText(
          find.byKey(const Key('fix-working-field')), '2x = 4');
      await tester.tap(find.byKey(const Key('fix-submit')));
      await tester.pumpAndSettle();
      expect(find.text('No connection'), findsOneWidget);
      expect(find.text('Try again'), findsOneWidget);
      expect(find.text('2x = 4'), findsOneWidget);

      await tester.tap(find.text('Try again'));
      await tester.pumpAndSettle();
      expect(api.repairBodies, <String>['2x = 4', '2x = 4']);
      expect(find.text('Try again'), findsNothing);
      expect(find.byKey(const Key('fix-retry-spent')), findsOneWidget);
      expect(find.text('2x = 4'), findsOneWidget);
    });

    testWidgets(
        'no line to rewrite: a calm message and the fresh question instead',
        (tester) async {
      tall(tester);
      final api = FakeFixApi()
        ..mistakesReplies.add(<Mistake>[mistake(withRepair: false)]);
      await tester.pumpWidget(host(FixLineScreen(
          api: api,
          openExams: liveExams,
          cartridge: 'sat_math',
          questionId: 'sat-lin-007',
          misconception: 'sign_flip')));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('fix-nothing-to-repair')), findsOneWidget);
      expect(find.byKey(const Key('fix-fresh')), findsOneWidget);
      expect(find.byKey(const Key('fix-working-field')), findsNothing);
    });

    testWidgets('a section that is not open makes no call', (tester) async {
      tall(tester);
      final api = FakeFixApi();
      await tester.pumpWidget(host(FixLineScreen(
          api: api,
          openExams: liveExams,
          cartridge: 'act_math',
          questionId: 'act-1',
          misconception: 'x')));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('fix-not-open')), findsOneWidget);
      expect(api.calls, isEmpty);
    });
  });

  group('Fresh question', () {
    testWidgets(
        'finds the named mistake, sends the choice, and shows the server\'s verdict',
        (tester) async {
      tall(tester);
      final api = FakeFixApi()
        ..mistakesReplies.add(<Mistake>[mistake()])
        ..nextReplies.add(nextWithItem())
        ..answerReplies.add(FixAnswer.fromJson({
          'correct': false,
          'counted': false,
          'grade': {
            'correct': false,
            'correct_answer': 'B',
            'why': 'You added 4 instead of subtracting it.',
            'corrected_step': '3x = 10 - 4',
            'solution': ['3x = 6', 'x = 2'],
          },
          'mistake':
              mistakeJson(withRepair: false, label: 'Solve 2 fresh questions'),
        }));
      await tester.pumpWidget(host(FreshQuestionScreen(
          api: api,
          openExams: liveExams, cartridge: 'sat_math', misconception: 'sign_flip')));
      await tester.pumpAndSettle();

      expect(api.calls, <String>['mistakes sat_math', 'next m1']);
      expect(find.text('If 3x + 4 = 10, what is x?'), findsOneWidget);
      expect(find.byType(ChoiceButton), findsNWidgets(4));

      await tester.tap(find.byKey(const Key('fresh-submit')));
      await tester.pump();
      expect(find.byKey(const Key('fresh-note')), findsOneWidget);
      expect(api.calls.where((c) => c.startsWith('answer')), isEmpty);

      await tester.tap(find.text('14/3'));
      await tester.pump();
      await tester.tap(find.byKey(const Key('fresh-submit')));
      await tester.pumpAndSettle();
      expect(api.answerResponses.single, 'C');
      expect(find.text('Not this time.'), findsOneWidget);
      expect(find.text('Answer: B.'), findsOneWidget);
      expect(find.byKey(const Key('fresh-again')), findsOneWidget);
    });

    testWidgets(
        'a right answer that counts says so; the next step loads a new question',
        (tester) async {
      tall(tester);
      final api = FakeFixApi()
        ..nextReplies.add(nextWithItem())
        ..answerReplies.add(FixAnswer.fromJson({
          'correct': true,
          'counted': true,
          'grade': {
            'correct': true,
            'correct_answer': 'B',
            'solution': <String>[]
          },
          'mistake':
              mistakeJson(withRepair: false, label: 'Solve 1 fresh question'),
        }));
      await tester.pumpWidget(host(FreshQuestionScreen(
          api: api,
          openExams: liveExams, cartridge: 'sat_math', mistakeId: 'm1')));
      await tester.pumpAndSettle();
      await tester.tap(find.text('2'));
      await tester.pump();
      await tester.tap(find.byKey(const Key('fresh-submit')));
      await tester.pumpAndSettle();
      expect(find.text('Right, on your own. That counts.'), findsOneWidget);
      await tester.ensureVisible(find.byKey(const Key('fresh-again')));
      await tester.tap(find.byKey(const Key('fresh-again')));
      await tester.pumpAndSettle();
      expect(api.calls.where((c) => c == 'next m1').length, 2);
      expect(find.byKey(const Key('fresh-submit')), findsOneWidget);
    });

    testWidgets(
        'fails closed: a correct flag the grade contradicts is shown as not right',
        (tester) async {
      tall(tester);
      final a = FixAnswer.fromJson({
        'correct': true,
        'counted': true,
        'grade': {'correct': false},
        'mistake': mistakeJson(),
      });
      expect(a.correct, isFalse);
      expect(a.counted, isFalse);
      expect(a.title, 'Not this time.');
    });

    testWidgets('no question to serve: the server\'s reason, calmly',
        (tester) async {
      tall(tester);
      final api = FakeFixApi()
        ..nextReplies.add(FixNext.fromJson({
          'mistake': mistakeJson(action: 'transfer'),
          'item': null,
          'unavailable':
              'No fresh question of the required kind exists for this skill yet.',
        }));
      await tester.pumpWidget(host(FreshQuestionScreen(
          api: api,
          openExams: liveExams, cartridge: 'sat_math', mistakeId: 'm1')));
      await tester.pumpAndSettle();
      expect(
          find.text(
              'No fresh question of the required kind exists for this skill yet.'),
          findsOneWidget);
      expect(find.byKey(const Key('fresh-submit')), findsNothing);
    });

    testWidgets('a load error offers one retry, then a calm note',
        (tester) async {
      tall(tester);
      final api = FakeFixApi()..nextReplies.add(offline());
      await tester.pumpWidget(host(FreshQuestionScreen(
          api: api,
          openExams: liveExams, cartridge: 'gre_quant', mistakeId: 'm1')));
      await tester.pumpAndSettle();
      expect(find.text('Try again'), findsOneWidget);
      await tester.tap(find.text('Try again'));
      await tester.pumpAndSettle();
      expect(api.calls, <String>['next m1', 'next m1']);
      expect(find.text('Try again'), findsNothing);
      expect(find.byKey(const Key('fix-retry-spent')), findsOneWidget);
    });

    testWidgets('a section that is not open makes no call', (tester) async {
      tall(tester);
      final api = FakeFixApi();
      await tester.pumpWidget(host(FreshQuestionScreen(
          api: api,
          openExams: liveExams, cartridge: 'gmat_verbal', mistakeId: 'm1')));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('fresh-not-open')), findsOneWidget);
      expect(api.calls, isEmpty);
    });
  });

  group('Check result entry points', () {
    CheckResult result(String basis) => CheckResult.fromJson({
          'verdict': 'incorrect',
          'headline': 'Line 2 is wrong.',
          'misconception': 'sign_flip',
          'question': {'question_id': 'sat-lin-007', 'cartridge': 'sat_math'},
          'first_wrong_step': {
            'line_number': 2,
            'text': '2x = 7 + 3',
            'basis': basis
          },
        });

    testWidgets('"Fix this line" only for a proven wrong line', (tester) async {
      tall(tester);
      for (final basis in <String>['proof', 'known_trap', 'ai_suggestion']) {
        await tester.pumpWidget(host(Scaffold(
            body: SingleChildScrollView(
                child: CheckResultView(
                    result: result(basis),
                    onFixLine: () {},
                    onFreshQuestion: () {})))));
        expect(find.byKey(const Key('check-fix-line')),
            basis == 'proof' ? findsOneWidget : findsNothing,
            reason: basis);
        expect(find.byKey(const Key('check-fresh-question')), findsOneWidget);
      }
      expect(result('proof').questionId, 'sat-lin-007');
      expect(result('proof').cartridge, 'sat_math');
    });
  });

  group('Mistake detail after the fix loop', () {
    Future<List<String>> pumpDetail(WidgetTester tester, FakeFixApi api) async {
      tall(tester);
      final refreshed = <String>[];
      final h = Harness(FakeServer(), stored: signedInStore());
      await tester.pumpWidget(ChangeNotifierProvider<AppState>.value(
        value: h.app,
        child: host(Scaffold(
            body: SingleChildScrollView(
                child: MistakeDetail(
                    mistake: mistake(),
                    api: api,
                    onRefreshed: (cart, list) => refreshed.add('$cart ${list.length}'))))),
      ));
      return refreshed;
    }

    Future<void> fixAndComeBack(WidgetTester tester) async {
      await tester.tap(find.byKey(const Key('mistake-fix-line')));
      await tester.pumpAndSettle();
      await tester.enterText(find.byKey(const Key('fix-working-field')), '2x = 4');
      await tester.tap(find.byKey(const Key('fix-submit')));
      await tester.pumpAndSettle();
      expect(find.text('Fixed.'), findsOneWidget);
      await tester.pageBack();
      await tester.pumpAndSettle();
    }

    final fixed = Mistake.fromJson(mistakeJson(
        withRepair: false,
        state: 'practising',
        label: 'Solve one more fresh question'));

    testWidgets('shows where the mistake stands now, with one request shared with the list',
        (tester) async {
      final api = FakeFixApi()
        ..mistakesReplies.addAll(<Object>[
          <Mistake>[mistake()],
          <Mistake>[fixed],
        ])
        ..repairReplies.add(RepairOutcome.fromJson({
          'repaired': true,
          'verdict': 'correct',
          'message': 'That step is right now.',
        }));
      final refreshed = await pumpDetail(tester, api);
      expect(find.text('Where it stands: Understood'), findsOneWidget);
      expect(find.text('Solve 2 fresh questions'), findsOneWidget);

      await fixAndComeBack(tester);

      expect(find.byKey(const Key('mistake-fix-line')), findsNothing);
      expect(find.byKey(const Key('mistake-fresh')), findsOneWidget);
      expect(find.text('Where it stands: Practising'), findsOneWidget);
      expect(find.text('Solve one more fresh question'), findsOneWidget);
      expect(find.text('Solve 2 fresh questions'), findsNothing);
      expect(api.calls.where((c) => c == 'mistakes sat_math'), hasLength(2),
          reason: 'one for Fix this line, one for the reload');
      expect(refreshed, <String>['sat_math 1']);
      expect(find.byKey(const Key('mistake-refreshing')), findsNothing);
    });

    testWidgets('a failed reload keeps what is shown, says so calmly and offers one retry',
        (tester) async {
      final api = FakeFixApi()
        ..mistakesReplies.addAll(<Object>[
          <Mistake>[mistake()],
          offline(),
          offline(),
        ])
        ..repairReplies.add(RepairOutcome.fromJson({
          'repaired': true,
          'verdict': 'correct',
          'message': 'That step is right now.',
        }));
      final refreshed = await pumpDetail(tester, api);
      await fixAndComeBack(tester);

      expect(find.text('Where it stands: Understood'), findsOneWidget);
      expect(find.byKey(const Key('mistake-fix-line')), findsOneWidget);
      expect(find.byKey(const Key('mistake-refresh-error')), findsOneWidget);
      await tester.tap(find.text('Try again'));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('mistake-refresh-spent')), findsOneWidget);
      expect(find.text('Try again'), findsNothing);
      expect(find.text('Where it stands: Understood'), findsOneWidget);
      expect(refreshed, isEmpty);
    });
  });
}
