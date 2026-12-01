import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter/semantics.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:prepzy_app/models/check.dart';
import 'package:prepzy_app/screens/check_screen.dart';
import 'package:prepzy_app/theme.dart';
import 'package:prepzy_app/widgets/common.dart';
import 'package:prepzy_app/widgets/handwriting_placeholder.dart';

Widget _wrap(Widget child, {double textScale = 1.0, bool reduceMotion = false}) {
  return MaterialApp(
    theme: buildTheme(Brightness.light),
    home: Builder(
      builder: (context) => MediaQuery(
        data: MediaQuery.of(context).copyWith(
          textScaler: TextScaler.linear(textScale),
          disableAnimations: reduceMotion,
        ),
        child: Scaffold(body: SingleChildScrollView(child: child)),
      ),
    ),
  );
}

CheckResult _result(String verdict,
    {bool withWrong = false, List<CheckedLine>? lines}) {
  return CheckResult(
    verdict: verdict,
    headline: 'Your answer is incorrect. Line 2 is wrong.',
    lines: lines ??
        const [
          CheckedLine(index: 0, text: '3x + 5 = 20', status: 'ok'),
          CheckedLine(index: 1, text: '3x = 25', status: 'wrong'),
          CheckedLine(index: 2, text: 'Answer: C', status: 'answer'),
        ],
    firstWrongStep: withWrong
        ? const WrongStep(
            lineNumber: 2,
            text: '3x = 25',
            basis: 'proof',
            reason: 'This line does not follow from the one before.',
            evidence: 'x = 5 makes the line before true, but not this line.',
          )
        : null,
  );
}

void main() {
  group('accessibility', () {
    testWidgets('choice buttons are at least 48 dp tall and wide', (tester) async {
      await tester.pumpWidget(_wrap(Column(
        children: [
          ChoiceButton(letter: 'A', text: '3', selected: false, onTap: () {}),
          ChoiceButton(letter: 'B', text: '\\frac{1}{2}', selected: true, onTap: () {}),
        ],
      )));
      for (final f in find.byType(ChoiceButton).evaluate()) {
        final size = tester.getSize(find.byWidget(f.widget));
        expect(size.height, greaterThanOrEqualTo(48));
        expect(size.width, greaterThanOrEqualTo(48));
      }
    });

    testWidgets('a choice button is read as "Choice B, 1/2" and reports selection', (tester) async {
      final handle = tester.ensureSemantics();
      await tester.pumpWidget(_wrap(
        ChoiceButton(letter: 'B', text: '\\frac{1}{2}', selected: true, onTap: () {}),
      ));
      final node = tester.getSemantics(find.byType(ChoiceButton));
      expect(node.label, 'Choice B, 1/2');
      expect(node.hasFlag(SemanticsFlag.isSelected), isTrue);
      expect(node.hasFlag(SemanticsFlag.isButton), isTrue);
      handle.dispose();
    });

    testWidgets('text at 200 percent does not overflow', (tester) async {
      await tester.pumpWidget(_wrap(
        Column(
          children: [
            ChoiceButton(
              letter: 'C',
              text: 'A fairly long answer choice that has to wrap onto several lines',
              selected: false,
              onTap: () {},
            ),
            CheckResultView(result: _result('incorrect', withWrong: true)),
          ],
        ),
        textScale: 2.0,
      ));
      expect(tester.takeException(), isNull);
    });

    testWidgets('reduced motion gives zero-length animations', (tester) async {
      late Duration d;
      await tester.pumpWidget(_wrap(
        Builder(builder: (context) {
          d = motion(context);
          return const SizedBox();
        }),
        reduceMotion: true,
      ));
      expect(d, Duration.zero);
    });

    testWidgets('two panes only on a wide screen, and reading order is primary then secondary', (tester) async {
      Future<void> at(double width) async {
        tester.view.physicalSize = Size(width, 900);
        tester.view.devicePixelRatio = 1.0;
        await tester.pumpWidget(MaterialApp(
          home: Scaffold(
            body: TwoPane(primary: const Text('PRIMARY'), secondary: const Text('SECONDARY')),
          ),
        ));
      }

      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      await at(1000);
      expect(find.byType(VerticalDivider), findsOneWidget);
      await at(420);
      expect(find.byType(VerticalDivider), findsNothing);
      expect(tester.getTopLeft(find.text('PRIMARY')).dy,
          lessThan(tester.getTopLeft(find.text('SECONDARY')).dy));
    });
  });

  group('Check my working result', () {
    testWidgets('an incorrect check highlights the line the server named and says why', (tester) async {
      final handle = tester.ensureSemantics();
      await tester.pumpWidget(_wrap(CheckResultView(result: _result('incorrect', withWrong: true))));
      expect(find.byKey(const Key('check-verdict')), findsOneWidget);
      expect(find.text('Your working has a mistake'), findsOneWidget);
      expect(find.text('This step is wrong (line 2)'), findsOneWidget);
      expect(find.text('x = 5 makes the line before true, but not this line.'), findsOneWidget);
      expect(
        find.bySemanticsLabel(RegExp(r'Line 2: 3x = 25\. Wrong step\. This is the line to look at')),
        findsOneWidget,
      );
      expect(find.bySemanticsLabel(RegExp(r'Line 1: .*This is the line to look at')), findsNothing);
      handle.dispose();
    });

    testWidgets('an abstention is shown honestly with next steps and no guessed line', (tester) async {
      await tester.pumpWidget(_wrap(CheckResultView(
        result: const CheckResult(
          verdict: 'needs_review',
          headline: 'This could not be decided.',
          lines: [CheckedLine(index: 0, text: 'x = 5', status: 'unchecked')],
        ),
      )));
      expect(find.text("I can't pin down the line"), findsOneWidget);
      expect(find.textContaining('not guessing'), findsOneWidget);
      expect(find.textContaining('What you can do next'), findsOneWidget);
      expect(find.textContaining('Answer: B'), findsWidgets);
      expect(find.textContaining('This is the line to look at'), findsNothing);
    });

    testWidgets('a correct check says so', (tester) async {
      await tester.pumpWidget(_wrap(CheckResultView(
        result: const CheckResult(verdict: 'correct', headline: 'Your answer is correct.'),
      )));
      expect(find.text('Your working is correct'), findsOneWidget);
    });
  });

  group('handwriting', () {
    testWidgets('is a clearly labelled placeholder, not a drawing surface', (tester) async {
      await tester.pumpWidget(_wrap(const HandwritingPlaceholder()));
      expect(find.text('Handwriting pad: coming in a later version'), findsOneWidget);
      expect(
        find.descendant(
          of: find.byType(HandwritingPlaceholder),
          matching: find.byType(GestureDetector),
        ),
        findsNothing,
      );
    });
  });

  group('wording', () {
    test('student-visible strings avoid internal terms', () {
      final banned = RegExp(r'\b(ocr|ink|transcription|cannot_prove)\b', caseSensitive: false);
      final literal = RegExp(r'''\'([^'\n]*)'|"([^"\n]*)"''');
      final offenders = <String>[];
      for (final f in Directory('lib').listSync(recursive: true).whereType<File>()) {
        if (!f.path.endsWith('.dart')) continue;
        final lines = f.readAsLinesSync();
        for (var i = 0; i < lines.length; i++) {
          final line = lines[i];
          if (line.trimLeft().startsWith('//') || line.trimLeft().startsWith('///')) continue;
          for (final m in literal.allMatches(line)) {
            final text = m.group(1) ?? m.group(2) ?? '';
            if (banned.hasMatch(text)) offenders.add('${f.path}:${i + 1}: $text');
          }
        }
      }
      expect(offenders, isEmpty);
    });

    test('no analytics or billing packages are depended on', () {
      final pubspec = File('pubspec.yaml').readAsStringSync().toLowerCase();
      for (final word in ['firebase', 'analytics', 'sentry', 'crashlytics', 'razorpay', 'stripe', 'in_app_purchase', 'webview']) {
        expect(pubspec.contains(word), isFalse, reason: word);
      }
    });

    test('the code never prints', () {
      final offenders = <String>[];
      for (final f in Directory('lib').listSync(recursive: true).whereType<File>()) {
        if (!f.path.endsWith('.dart')) continue;
        final text = f.readAsStringSync();
        if (RegExp(r'\b(print|debugPrint)\s*\(').hasMatch(text)) offenders.add(f.path);
      }
      expect(offenders, isEmpty);
    });
  });
}
