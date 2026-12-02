import 'dart:async';
import 'dart:convert';
import 'dart:io' show IOException;

import 'package:http/http.dart' as http;

import 'api_exception.dart';
import 'token_store.dart';

typedef JsonMap = Map<String, dynamic>;

/// What came back: the HTTP status (200 or 202 for success) and the decoded JSON body.
class ApiResult {
  const ApiResult(this.status, this.body);
  final int status;
  final dynamic body;

  JsonMap get map =>
      body is Map ? Map<String, dynamic>.from(body as Map) : <String, dynamic>{};
  List<dynamic> get list => body is List ? body as List<dynamic> : <dynamic>[];
}

/// Thin HTTP client for the Prepzy API.
///
///  * base URL comes from AppConfig (--dart-define=PREPZY_API_BASE), never hard-coded;
///  * `Authorization: Bearer <access token>` on every signed-in call;
///  * 401 on a signed-in call: one refresh (POST /v1/auth/refresh), then one retry of the call; if that fails the
///    session is cleared and [onSessionEnded] fires (the app shows sign-in);
///  * 403 `legal_reaccept_required` fires [onLegalRequired] (the app shows the accept-updated-terms screen);
///  * 429 and 503 `service_unavailable` honour the server's `Retry-After` (up to [maxRetryWait]) for calls that are
///    safe to repeat (every GET, and POSTs the caller marks `retry: true` because the server de-duplicates them);
///  * nothing the student typed is ever logged or printed.
class ApiClient {
  ApiClient({
    required String baseUrl,
    required http.Client httpClient,
    required this.tokens,
    this.timeout = const Duration(seconds: 25),
    this.maxRetryWait = const Duration(seconds: 8),
    Future<void> Function(Duration)? sleep,
  })  : baseUrl = _trimSlash(baseUrl),
        _http = httpClient,
        _sleep = sleep ?? ((Duration d) => Future<void>.delayed(d));

  final String baseUrl;
  final http.Client _http;
  final TokenStore tokens;
  final Duration timeout;
  final Duration maxRetryWait;
  final Future<void> Function(Duration) _sleep;

  /// The session could not be recovered: show sign-in.
  void Function()? onSessionEnded;

  /// The server wants the student to accept updated documents.
  void Function(List<String> required)? onLegalRequired;

  Future<bool>? _refreshing;

  static String _trimSlash(String s) {
    var out = s.trim();
    while (out.endsWith('/')) {
      out = out.substring(0, out.length - 1);
    }
    return out;
  }

  Future<ApiResult> get(
    String path, {
    Map<String, String>? query,
    bool auth = true,
  }) =>
      _request('GET', path,
          query: query, auth: auth, maxRetries: 2, retryable: true);

  Future<ApiResult> post(
    String path, {
    Object? body,
    bool auth = true,
    bool retry = false,
    Duration? timeout,
  }) =>
      _request('POST', path,
          body: body,
          auth: auth,
          maxRetries: retry ? 2 : 0,
          retryable: retry,
          timeout: timeout);

  Future<ApiResult> patch(String path, {Object? body}) =>
      _request('PATCH', path, body: body, auth: true);

  Future<ApiResult> put(String path, {Object? body}) =>
      _request('PUT', path, body: body, auth: true);

  Future<ApiResult> _request(
    String method,
    String path, {
    Map<String, String>? query,
    Object? body,
    required bool auth,
    int maxRetries = 0,
    bool retryable = false,
    Duration? timeout,
  }) async {
    var attempt = 0;
    while (true) {
      try {
        return await _once(method, path,
            query: query, body: body, auth: auth, timeout: timeout);
      } on ApiException catch (e) {
        final wait = _retryWait(e, attempt);
        if (retryable && attempt < maxRetries && wait != null) {
          attempt++;
          await _sleep(wait);
          continue;
        }
        rethrow;
      }
    }
  }

  /// How long to wait before repeating, or null when the failure should not be repeated automatically.
  Duration? _retryWait(ApiException e, int attempt) {
    final retriable = e.status == 429 ||
        (e.status == 503 && e.code == 'service_unavailable');
    if (!retriable) return null;
    final seconds = e.retryAfter ?? (attempt + 1);
    final wait = Duration(seconds: seconds < 1 ? 1 : seconds);
    if (wait > maxRetryWait) return null;
    return wait;
  }

  Uri _uri(String path, Map<String, String>? query) {
    final base = Uri.parse('$baseUrl$path');
    if (query == null || query.isEmpty) return base;
    return base.replace(queryParameters: query);
  }

  Future<ApiResult> _once(
    String method,
    String path, {
    Map<String, String>? query,
    Object? body,
    required bool auth,
    Duration? timeout,
    bool afterRefresh = false,
  }) async {
    final request = http.Request(method, _uri(path, query));
    request.headers['Accept'] = 'application/json';
    String? sentToken;
    if (body != null) {
      request.headers['Content-Type'] = 'application/json; charset=utf-8';
      request.body = jsonEncode(body);
    }
    if (auth) {
      await tokens.load();
      final token = tokens.access;
      if (token != null && token.isNotEmpty) {
        sentToken = token;
        request.headers['Authorization'] = 'Bearer $token';
      }
    }

    http.Response response;
    try {
      final streamed = await _http.send(request).timeout(timeout ?? this.timeout);
      response = await http.Response.fromStream(streamed)
          .timeout(timeout ?? this.timeout);
    } on TimeoutException {
      throw ApiException(status: 0, code: 'timeout');
    } on IOException {
      throw ApiException(status: 0, code: 'offline');
    } on http.ClientException {
      throw ApiException(status: 0, code: 'offline');
    }

    final dynamic decoded = _decode(response);

    if (response.statusCode >= 200 && response.statusCode < 300) {
      // A success status with a body that is not JSON (a captive Wi-Fi portal, a proxy page) is not the server's
      // reply: reading it as an empty map would turn "no verdict" into "not correct".
      if (decoded == null) {
        throw ApiException(status: response.statusCode, code: 'bad_response');
      }
      return ApiResult(response.statusCode, decoded);
    }

    final error = _toException(response, decoded);

    if (response.statusCode == 401 && auth) {
      if (!afterRefresh && (tokens.refresh ?? '').isNotEmpty) {
        // A call sent with the old token can see its 401 after another call already rotated the tokens: repeat
        // it with the new access token instead of spending the (rotated) refresh token a second time.
        final rotated = _refreshing == null &&
            (tokens.access ?? '').isNotEmpty &&
            tokens.access != sentToken;
        // A refresh that could not be attempted or answered (offline, timeout, 429, 5xx) throws from here and
        // leaves the session in place; only a refusal of the refresh token ends it.
        final ok = rotated || await _refreshSession();
        if (ok) {
          return _once(method, path,
              query: query,
              body: body,
              auth: auth,
              timeout: timeout,
              afterRefresh: true);
        }
      }
      // Several calls can fail on the same refused refresh: only the first one that still held a session ends it,
      // so the app is told (and shows sign-in) once.
      final hadSession = (tokens.access ?? '').isNotEmpty ||
          (tokens.refresh ?? '').isNotEmpty;
      await tokens.clear();
      if (hadSession) onSessionEnded?.call();
      throw ApiException(
        status: 401,
        code: 'session_expired',
        detail: error.detail,
      );
    }

    if (response.statusCode == 403 && error.isLegalReaccept) {
      onLegalRequired?.call(error.required);
    }
    throw error;
  }

  dynamic _decode(http.Response response) {
    if (response.bodyBytes.isEmpty) return <String, dynamic>{};
    try {
      return jsonDecode(utf8.decode(response.bodyBytes));
    } on FormatException {
      return null;
    }
  }

  ApiException _toException(http.Response response, dynamic decoded) {
    String code = '';
    String? detail;
    String? resetAt;
    int? retryAfter;
    var required = <String>[];
    if (decoded is Map) {
      final c = decoded['code'];
      if (c is String) code = c;
      final d = decoded['detail'];
      if (d is String) detail = d;
      final r = decoded['reset_at'];
      if (r is String) resetAt = r;
      final ra = decoded['retry_after'];
      if (ra is int) retryAfter = ra;
      final req = decoded['required'];
      if (req is List) required = req.map((e) => e.toString()).toList();
    }
    final header = response.headers['retry-after'];
    if (retryAfter == null && header != null) {
      retryAfter = int.tryParse(header.trim());
    }
    if (code.isEmpty) code = _fallbackCode(response.statusCode);
    return ApiException(
      status: response.statusCode,
      code: code,
      detail: detail,
      retryAfter: retryAfter,
      resetAt: resetAt,
      required: required,
    );
  }

  static String _fallbackCode(int status) {
    switch (status) {
      case 401:
        return 'session_expired';
      case 403:
        return 'forbidden';
      case 404:
        return 'not_found';
      case 409:
        return 'conflict';
      case 422:
        return 'invalid_input';
      case 429:
        return 'rate_limited';
      case 503:
        return 'service_unavailable';
      default:
        return status >= 500 ? 'server_error' : 'invalid_input';
    }
  }

  /// One refresh at a time. Rotation means a second parallel refresh with the same token would end the session.
  Future<bool> _refreshSession() {
    final running = _refreshing;
    if (running != null) return running;
    final future = _doRefresh().whenComplete(() => _refreshing = null);
    _refreshing = future;
    return future;
  }

  Future<bool> _doRefresh() async {
    final refresh = tokens.refresh;
    if (refresh == null || refresh.isEmpty) return false;
    try {
      final result = await _once('POST', '/v1/auth/refresh',
          body: <String, dynamic>{'refresh_token': refresh}, auth: false);
      final map = result.map;
      final token = map['token'];
      if (token is! String || token.isEmpty) {
        // Not the server's answer (a portal page, a proxy): no refusal was given, so the session stays.
        throw ApiException(status: result.status, code: 'bad_response');
      }
      final next = map['refresh_token'];
      await tokens.save(
        access: token,
        refresh: next is String ? next : null,
      );
      return true;
    } on ApiException catch (e) {
      if (e.status == 0 ||
          e.status == 429 ||
          e.status >= 500 ||
          e.code == 'bad_response') {
        rethrow;
      }
      return false;
    }
  }
}
