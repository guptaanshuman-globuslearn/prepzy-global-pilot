import 'dart:math';

import 'api/api_client.dart';
import 'api/api_exception.dart';
import 'api/fix_api.dart';
import 'models/auth.dart';
import 'models/check.dart';
import 'models/exams.dart';
import 'models/fix.dart';
import 'models/me.dart';
import 'models/mistake.dart';
import 'models/practice.dart';
import 'util/json.dart';

/// Everything the app asks the server. Every method is one API call; the comment on each names it.
/// The server decides correctness, limits and consent; this layer only sends and parses.
class Repository implements FixApi {
  Repository(this._api);

  final ApiClient _api;

  // ---- accounts -------------------------------------------------------------------------------------------

  /// POST /v1/auth/signin
  Future<AuthSession> signIn(String email, String password) async {
    final r = await _api.post('/v1/auth/signin',
        body: <String, dynamic>{'email': email.trim(), 'password': password},
        auth: false);
    return AuthSession.fromJson(r.map);
  }

  /// POST /v1/auth/signup. `accept_terms` is required by the server (422 terms_required without it).
  Future<SignUpOutcome> signUp({
    required String name,
    required String email,
    required String password,
    required int birthYear,
    required String country,
    required bool acceptTerms,
    required bool researchConsent,
    String? guardianEmail,
  }) async {
    final body = <String, dynamic>{
      'email': email.trim(),
      'password': password,
      'name': name.trim(),
      'country': country.trim().toUpperCase(),
      'birth_year': birthYear,
      'accept_terms': acceptTerms,
      'research_consent': researchConsent,
    };
    final g = (guardianEmail ?? '').trim();
    if (g.isNotEmpty) body['guardian_email'] = g;
    final r = await _api.post('/v1/auth/signup', body: body, auth: false);
    if (r.status == 202) {
      return SignUpOutcome.checkEmail(
        str(r.map['message'],
            'Check your inbox. We have sent a link to finish signing up.'),
      );
    }
    final session = AuthSession.fromJson(r.map);
    return SignUpOutcome.signedIn(session);
  }

  /// POST /v1/auth/logout (best effort; the caller clears the device whatever happens). The server ends the session
  /// from the refresh token alone, so this can run after the device has already forgotten its tokens.
  Future<void> signOutOnServer({String? refreshToken}) async {
    final refresh = refreshToken ?? _api.tokens.refresh;
    try {
      await _api.post('/v1/auth/logout',
          body: <String, dynamic>{
            if (refresh != null) 'refresh_token': refresh,
          },
          auth: false,
          timeout: const Duration(seconds: 10));
    } on Exception {
      // Signing out on this device does not wait for the network.
    }
  }

  /// GET /v1/me
  Future<Me> me() async => Me.fromJson((await _api.get('/v1/me')).map);

  /// POST /v1/me/legal: accept the current Terms and Privacy; `research` is optional and only sent when changed.
  Future<LegalStatus> acceptLegal(List<String> documents,
      {bool? research}) async {
    final body = <String, dynamic>{'accept': documents};
    if (research != null) body['research'] = research;
    final r = await _api.post('/v1/me/legal', body: body);
    return LegalStatus.fromJson(r.map);
  }

  /// POST /v1/me/erase: permanently erases the account. The server needs the password again and the exact text
  /// "ERASE MY DATA"; a wrong password is 403 wrong_password.
  Future<void> eraseAccount(String password) async {
    await _api.post('/v1/me/erase', body: <String, dynamic>{
      'password': password,
      'confirm': 'ERASE MY DATA',
    });
  }

  /// POST /v1/guardian/request: emails the guardian saved at sign-up a single-use approval link. Returns the
  /// masked address the email went to.
  Future<String> requestGuardianApproval() async {
    final r = await _api.post('/v1/guardian/request',
        body: <String, dynamic>{'guardian_email': null});
    return str(r.map['guardian_email_hint']);
  }

  /// GET /v1/platform (public): which sections are open and which are coming soon.
  Future<PlatformInfo> platform() async {
    final r = await _api.get('/v1/platform', auth: false);
    return PlatformInfo.fromJson(r.map);
  }

  // ---- practice -------------------------------------------------------------------------------------------

  /// POST /v1/practice/sessions
  Future<SessionState> startPractice(String cartridge,
      {String mode = 'adaptive', int length = 10}) async {
    final r = await _api.post('/v1/practice/sessions', body: <String, dynamic>{
      'cartridge': cartridge,
      'mode': mode,
      'length': length,
    });
    return SessionState.fromJson(r.map);
  }

  /// GET /v1/practice/sessions/active (unfinished sets, for "Continue your set")
  Future<List<ActiveSession>> activeSessions() async {
    final r = await _api.get('/v1/practice/sessions/active');
    return asList(r.map['sessions'])
        .map((e) => ActiveSession.fromJson(asMap(e)))
        .toList(growable: false);
  }

  /// GET /v1/practice/sessions/{sid}/next
  Future<NextItem> nextQuestion(String sessionId) async {
    final r = await _api.get('/v1/practice/sessions/$sessionId/next');
    return NextItem.fromJson(r.map);
  }

  /// POST /v1/practice/sessions/{sid}/answer. Safe to repeat: the server replays the first result for the same
  /// answer (`replayed: true`) and records nothing twice, so a retry after a lost reply cannot double count.
  Future<AnswerResult> answer(
    String sessionId,
    String itemId,
    Object response, {
    double? seconds,
  }) async {
    final body = <String, dynamic>{
      'item_id': itemId,
      'response': response,
    };
    if (seconds != null) body['seconds'] = seconds;
    final r = await _api.post('/v1/practice/sessions/$sessionId/answer',
        body: body, retry: true);
    _requireVerdict(r, r.map['correct'] is bool);
    return AnswerResult.fromJson(r.map);
  }

  /// GET /v1/practice/sessions/{sid}/summary
  Future<SessionSummary> summary(String sessionId) async {
    final r = await _api.get('/v1/practice/sessions/$sessionId/summary');
    return SessionSummary.fromJson(r.map);
  }

  // ---- check my working (typed lines only) ----------------------------------------------------------------

  /// GET /v1/cartridges/{id}/questions?q=&limit=
  Future<List<BankQuestion>> bankQuestions(String cartridge,
      {String query = '', int limit = 30}) async {
    final r = await _api.get('/v1/cartridges/$cartridge/questions',
        query: <String, String>{'q': query.trim(), 'limit': '$limit'});
    return r.list
        .map((e) => BankQuestion.fromJson(asMap(e)))
        .toList(growable: false);
  }

  /// POST /v1/check. `attemptKey` (8 to 64 letters, digits, _ or -) makes a retry of the same submission free:
  /// the server returns the first result and does not count it again.
  Future<CheckResult> check({
    required String cartridge,
    required String questionId,
    required String working,
    required String attemptKey,
    double? secondsSpent,
  }) async {
    final body = <String, dynamic>{
      'cartridge': cartridge,
      'question_id': questionId,
      'working': working,
      'attempt_key': attemptKey,
    };
    if (secondsSpent != null) body['seconds_spent'] = secondsSpent;
    final r = await _api.post('/v1/check',
        body: body, retry: true, timeout: const Duration(seconds: 60));
    final verdict = r.map['verdict'];
    _requireVerdict(r, verdict is String && verdict.isNotEmpty);
    return CheckResult.fromJson(r.map);
  }

  // ---- mistakes -------------------------------------------------------------------------------------------

  /// GET /v1/learning/mistakes?cartridge=
  @override
  Future<List<Mistake>> mistakes(String cartridge) async {
    final r = await _api.get('/v1/learning/mistakes',
        query: <String, String>{'cartridge': cartridge});
    return asList(r.map['mistakes'])
        .map((e) => Mistake.fromJson(asMap(e)))
        .toList(growable: false);
  }

  // ---- fix this line, then a fresh question (web: viewFix) ------------------------------------------------

  /// POST /v1/learning/mistakes/{mid}/repair. The rewritten lines from the wrong line on; the server keeps the lines
  /// before it and runs the same checker. 409 nothing_to_repair / repair_unavailable when there is no line to check.
  @override
  Future<RepairOutcome> repairLine(String mistakeId, String working) async {
    final r = await _api.post('/v1/learning/mistakes/${Uri.encodeComponent(mistakeId)}/repair',
        body: <String, dynamic>{'working': working});
    return RepairOutcome.fromJson(r.map);
  }

  /// POST /v1/learning/mistakes/{mid}/next: the fresh question for this mistake (or why there is none yet).
  @override
  Future<FixNext> fixNext(String mistakeId) async {
    final r = await _api.post('/v1/learning/mistakes/${Uri.encodeComponent(mistakeId)}/next');
    return FixNext.fromJson(r.map);
  }

  /// POST /v1/learning/mistakes/{mid}/answer. Safe to repeat: the server records the same answer once.
  @override
  Future<FixAnswer> fixAnswer(String mistakeId, String itemId, Object response,
      {String? working}) async {
    final r = await _api.post('/v1/learning/mistakes/${Uri.encodeComponent(mistakeId)}/answer',
        body: <String, dynamic>{
          'item_id': itemId,
          'response': response,
          if (working != null) 'working': working,
        },
        retry: true);
    _requireVerdict(r, r.map['correct'] is bool);
    return FixAnswer.fromJson(r.map);
  }

  /// A marking reply without the server's verdict is never shown as one (no "Not correct" invented from a missing
  /// field): the student sees "could not read the reply" and can send again (the server replays the first result).
  static void _requireVerdict(ApiResult r, bool present) {
    if (!present) throw ApiException(status: r.status, code: 'bad_response');
  }
}

/// A random key for one logical check submission (matches ^[A-Za-z0-9_-]{8,64}$).
String newAttemptKey([Random? random]) {
  final rng = random ?? Random.secure();
  const alphabet = 'abcdefghijklmnopqrstuvwxyz0123456789';
  final out = StringBuffer('chk');
  for (var i = 0; i < 24; i++) {
    out.write(alphabet[rng.nextInt(alphabet.length)]);
  }
  return out.toString();
}
