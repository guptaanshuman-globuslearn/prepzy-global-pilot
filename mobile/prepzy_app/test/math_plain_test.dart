import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:prepzy_app/util/math_text.dart';

/// typesetPlain() turns the question bank's plain-text maths (3^(2x), sqrt(x), a_1, <=, 4*x) into readable Unicode.
/// The pairs in test/math_plain_goldens.json come from the JavaScript twin in tool/gen_plain_goldens.js, which runs the
/// real mathText() from web/app.html. Regenerate with: node tool/gen_plain_goldens.js
void main() {
  final data = jsonDecode(File('test/math_plain_goldens.json').readAsStringSync()) as Map<String, dynamic>;
  final cases = (data['cases'] as List<dynamic>).cast<Map<String, dynamic>>();

  group('typesetPlain matches the golden pairs', () {
    for (var i = 0; i < cases.length; i++) {
      final input = cases[i]['input'] as String;
      final expected = cases[i]['expected'] as String;
      test('case $i', () {
        expect(typesetPlain(input), expected, reason: 'input: ${jsonEncode(input)}');
      });
    }
  });

  test('currency and words are left alone', () {
    expect(typesetPlain(r'A jacket costs $40 after a 20% discount.'), r'A jacket costs $40 after a 20% discount.');
  });

  test('null is treated as empty', () {
    expect(typesetPlain(null), '');
  });

  test('there are enough golden cases', () {
    expect(cases.length, greaterThan(100));
  });
}
