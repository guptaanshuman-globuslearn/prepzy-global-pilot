/// Port of `mathText(t)` from web/app.html (about line 632). Question text arrives with LaTeX-like markup; the
/// web app turns it into readable Unicode, and so does this function. Keep it identical: test/math_text_test.dart
/// compares it with golden pairs generated from the JavaScript original (tool/gen_math_goldens.js).
///
/// Display only: the stored text is never changed.
library;

final RegExp _frac = RegExp(r'\\[dt]?frac\{([^{}]*)\}\{([^{}]*)\}');
final RegExp _simple = RegExp(r'^[\w.]+$');
final RegExp _sqrt = RegExp(r'\\sqrt\{([^{}]*)\}');
final RegExp _degrees = RegExp(r'\^\{\\circ\}|\^\\circ');
final RegExp _supDigits = RegExp(r'\^\{([0-9n+\-x]{1,3})\}|\^([0-9n])');
final RegExp _supOther = RegExp(r'\^\{([^{}]*)\}');
final RegExp _braces = RegExp(r'[{}]');
final RegExp _spaces = RegExp(r'\s+');

const Map<String, String> _sup = {
  '0': '\u2070',
  '1': '\u00B9',
  '2': '\u00B2',
  '3': '\u00B3',
  '4': '\u2074',
  '5': '\u2075',
  '6': '\u2076',
  '7': '\u2077',
  '8': '\u2078',
  '9': '\u2079',
  '-': '\u207B',
  '+': '\u207A',
  'n': '\u207F',
  'x': '\u02E3',
};

final List<List<Object>> _symbols = <List<Object>>[
  <Object>[RegExp(r'\\pi(?![a-zA-Z])'), '\u03C0'],
  <Object>[RegExp(r'\\cdot(?![a-zA-Z])'), '\u00B7'],
  <Object>[RegExp(r'\\times(?![a-zA-Z])'), '\u00D7'],
  <Object>[RegExp(r'\\div(?![a-zA-Z])'), '\u00F7'],
  <Object>[RegExp(r'\\leq?(?![a-zA-Z])'), '\u2264'],
  <Object>[RegExp(r'\\geq?(?![a-zA-Z])'), '\u2265'],
  <Object>[RegExp(r'\\neq(?![a-zA-Z])'), '\u2260'],
  <Object>[RegExp(r'\\pm(?![a-zA-Z])'), '\u00B1'],
  <Object>[RegExp(r'\\approx(?![a-zA-Z])'), '\u2248'],
  <Object>[RegExp(r'\\theta(?![a-zA-Z])'), '\u03B8'],
  <Object>[RegExp(r'\\infty(?![a-zA-Z])'), '\u221E'],
  <Object>[RegExp(r'\\(?:left|right|text|mathrm)(?![a-zA-Z])'), ''],
  <Object>[RegExp(r'\\[,;!]|\\quad'), ' '],
];

String _fracPart(String s) => _simple.hasMatch(s) ? s : '($s)';

/// Returns readable Unicode maths for [t] (null is treated as empty).
String mathText(String? t) {
  var x = t ?? '';
  for (var i = 0; i < 4; i++) {
    x = x.replaceAllMapped(
      _frac,
      (Match m) => '${_fracPart(m[1]!)}/${_fracPart(m[2]!)}',
    );
  }
  x = x.replaceAllMapped(_sqrt, (Match m) => '\u221A(${m[1]})');
  x = x.replaceAll(_degrees, '\u00B0');
  x = x.replaceAllMapped(_supDigits, (Match m) {
    final src = m[1] ?? m[2] ?? '';
    final out = StringBuffer();
    for (final rune in src.runes) {
      final c = String.fromCharCode(rune);
      out.write(_sup[c] ?? c);
    }
    return out.toString();
  });
  x = x.replaceAllMapped(_supOther, (Match m) => '^(${m[1]})');
  for (final pair in _symbols) {
    x = x.replaceAll(pair[0] as RegExp, pair[1] as String);
  }
  x = x.replaceAll(_braces, '').replaceAll(_spaces, ' ');
  // JavaScript's trim(): after the collapse above the only white space left is a single space.
  if (x.startsWith(' ')) x = x.substring(1);
  if (x.endsWith(' ')) x = x.substring(0, x.length - 1);
  return x;
}

// ---- plain-text maths as the question bank writes it ------------------------------------------------------------
// The bank mostly writes maths as plain text: 3^(2x), sqrt(x + 1), a_1, x <= 5, 4*x. The web app typesets these
// (mx() in web/app.html). Here they become Unicode where Unicode has the character, and stay readable text where it
// does not. mathText() above is the unchanged port of the web's older LaTeX-only function; typesetPlain() runs these
// extra rules first and then mathText().

final RegExp _powParen = RegExp(r'\^\(((?:[^()]|\([^()]*\)){1,24})\)');
final RegExp _sqrtParen = RegExp(r'\bsqrt\(((?:[^()]|\([^()]*\))*)\)');
final RegExp _subscript = RegExp(r'\b([A-Za-z])_(\{[^{}]{1,6}\}|\d{1,3}|[a-z])(?![A-Za-z0-9])');
final RegExp _timesDigits = RegExp(r'(\d)\s*\*\s*(?=\d)');
final RegExp _star = RegExp(r'\s*\*\s*');

const Map<String, String> _sub = {
  '0': '\u2080',
  '1': '\u2081',
  '2': '\u2082',
  '3': '\u2083',
  '4': '\u2084',
  '5': '\u2085',
  '6': '\u2086',
  '7': '\u2087',
  '8': '\u2088',
  '9': '\u2089',
};

String _mapAll(String s, Map<String, String> table) {
  final out = StringBuffer();
  for (final rune in s.runes) {
    final c = String.fromCharCode(rune);
    final m = table[c];
    if (m == null) return '';
    out.write(m);
  }
  return out.toString();
}

/// The question bank's plain-text maths as readable Unicode (null is treated as empty).
String typesetPlain(String? t) {
  var x = t ?? '';
  x = x.replaceAllMapped(_powParen, (Match m) {
    final inner = m[1]!.replaceAll(' ', '');
    final mapped = _mapAll(inner, _sup);
    return mapped.isNotEmpty ? mapped : '^(${m[1]})';
  });
  x = x.replaceAllMapped(_sqrtParen, (Match m) => '\u221A(${m[1]})');
  x = x.replaceAllMapped(_subscript, (Match m) {
    final raw = m[2]!;
    final inner = raw.startsWith('{') ? raw.substring(1, raw.length - 1) : raw;
    final mapped = _mapAll(inner, _sub);
    return mapped.isNotEmpty ? '${m[1]}$mapped' : m[0]!;
  });
  x = x.replaceAll('<=', '\u2264').replaceAll('>=', '\u2265');
  x = x.replaceAllMapped(_timesDigits, (Match m) => '${m[1]} \u00D7 ').replaceAll(_star, '\u00B7');
  return mathText(x);
}
