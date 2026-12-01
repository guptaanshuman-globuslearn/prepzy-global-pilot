import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:prepzy_app/models/practice.dart';
import 'package:prepzy_app/widgets/figure_card.dart';

const String _svg =
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 380" width="640" height="380">'
    '<rect width="640" height="380" fill="#fff"/><line x1="10" y1="10" x2="600" y2="300" stroke="#000" stroke-width="2"/>'
    '<text x="320" y="190" font-size="16" text-anchor="middle">x</text></svg>';

Map<String, dynamic> _item() => <String, dynamic>{
      'id': 'q1',
      'question': 'In the figure shown, what is the value of x?',
      'choices': <String, dynamic>{'A': '5', 'B': '6'},
      'answer_format': 'multiple_choice',
      'stimulus': <String, dynamic>{
        'type': 'figure',
        'figure': <String, dynamic>{
          'src': 'data:image/svg+xml;base64,${base64Encode(utf8.encode(_svg))}',
          'alt': 'Right triangle ABC with legs 3 and 4.',
          'caption': null,
          'data_table': <String, dynamic>{
            'caption': 'Right triangle ABC',
            'headers': <String>['Part of the figure', 'Label'],
            'rows': <List<String>>[
              <String>['CB', '3'],
              <String>['CA', '4'],
            ],
          },
        },
      },
    };

void main() {
  test('a question with a stimulus figure keeps it', () {
    final q = Question.fromJson(_item());
    expect(q.figure, isNotNull);
    expect(q.figure!.alt, startsWith('Right triangle'));
    expect(q.figure!.rows.length, 2);
    expect(q.figure!.svgBase64, isNotNull);
  });

  test('a question without a figure has none, and a remote URL is never used', () {
    final plain = Question.fromJson(<String, dynamic>{'id': 'q2', 'question': 'What is 2 + 2?'});
    expect(plain.figure, isNull);
    final remote = Figure.fromStimulus(<String, dynamic>{
      'figure': <String, dynamic>{'src': 'https://example.com/x.svg', 'alt': 'x'},
    });
    expect(remote, isNotNull);
    expect(remote!.svgBase64, isNull);
  });

  testWidgets('the figure card draws the picture and offers the table', (tester) async {
    final figure = Question.fromJson(_item()).figure!;
    await tester.pumpWidget(MaterialApp(home: Scaffold(body: SingleChildScrollView(child: FigureCard(figure)))));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('question-figure')), findsOneWidget);
    expect(find.byKey(const Key('figure-table')), findsOneWidget);
    expect(find.bySemanticsLabel('Right triangle ABC with legs 3 and 4.'), findsOneWidget);
  });
}
