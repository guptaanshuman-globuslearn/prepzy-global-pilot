import '../util/json.dart';

/// Body of POST /v1/auth/signin and of a 200 POST /v1/auth/signup:
/// {student_id, token, refresh_token, expires_in, consent_required?}
class AuthSession {
  const AuthSession({
    required this.studentId,
    required this.token,
    this.refreshToken,
    this.consentRequired = false,
  });

  final String studentId;
  final String token;
  final String? refreshToken;
  final bool consentRequired;

  factory AuthSession.fromJson(Map<String, dynamic> j) => AuthSession(
        studentId: str(j['student_id']),
        token: str(j['token']),
        refreshToken: strOrNull(j['refresh_token']),
        consentRequired: boolOf(j['consent_required']),
      );

  bool get valid => token.isNotEmpty && studentId.isNotEmpty;
}

/// POST /v1/auth/signup answers either a session (200) or, when the server verifies email addresses first,
/// 202 {status: "check_email", message}.
class SignUpOutcome {
  const SignUpOutcome.signedIn(AuthSession this.session)
      : checkEmailMessage = null;
  const SignUpOutcome.checkEmail(String this.checkEmailMessage)
      : session = null;

  final AuthSession? session;
  final String? checkEmailMessage;
}
