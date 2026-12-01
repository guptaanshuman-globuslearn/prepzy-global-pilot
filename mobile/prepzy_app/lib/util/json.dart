/// Defensive readers for server JSON. A missing or oddly typed field never throws; it gives a neutral default.
Map<String, dynamic> asMap(Object? v) =>
    v is Map ? Map<String, dynamic>.from(v) : <String, dynamic>{};

List<dynamic> asList(Object? v) => v is List ? v : <dynamic>[];

String? strOrNull(Object? v) => v is String ? v : (v == null ? null : v.toString());

String str(Object? v, [String fallback = '']) => strOrNull(v) ?? fallback;

int? intOrNull(Object? v) {
  if (v is int) return v;
  if (v is num) return v.isFinite ? v.toInt() : null;
  if (v is String) return int.tryParse(v);
  return null;
}

int intOf(Object? v, [int fallback = 0]) => intOrNull(v) ?? fallback;

bool boolOf(Object? v, [bool fallback = false]) => v is bool ? v : fallback;

List<String> strList(Object? v) =>
    asList(v).map((e) => e.toString()).toList(growable: false);

/// Keeps the server's order (a decoded JSON object preserves insertion order).
Map<String, String> strMap(Object? v) {
  final out = <String, String>{};
  asMap(v).forEach((k, val) => out[k] = str(val));
  return out;
}
