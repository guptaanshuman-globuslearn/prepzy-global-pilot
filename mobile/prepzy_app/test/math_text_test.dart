import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:prepzy_app/util/math_text.dart';

/// The golden pairs in test/math_text_goldens.json were produced by running the real mathText() from
/// web/app.html under node (tool/gen_math_goldens.js). Every pair must match exactly.
void main() {
  final file = File('test/math_text_goldens.json');
  final data = jsonDecode(file.readAsStringSync()) as Map<String, dynamic>;
  final cases = (data['cases'] as List<dynamic>).cast<Map<String, dynamic>>();

  group('mathText matches the web app', () {
    for (var i = 0; i < cases.length; i++) {
      final input = cases[i]['input'] as String;
      final expected = cases[i]['expected'] as String;
      test('case $i', () {
        expect(mathText(input), expected, reason: 'input: ${jsonEncode(input)}');
      });
    }
  });

  test('null is treated as empty', () {
    expect(mathText(null), '');
  });

  test('there are enough golden cases', () {
    expect(cases.length, greaterThan(30));
  });
}
