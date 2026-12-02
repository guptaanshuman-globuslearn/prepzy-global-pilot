/// Every failure the app can show. `code` is the stable machine-readable code from the server's error envelope
/// `{detail, code}` (src/prepzy_check/errors.py), or one of the client-side codes `offline`, `timeout`,
/// `bad_response`.
class ApiException implements Exception {
  ApiException({
    required this.status,
    required this.code,
    this.detail,
    this.retryAfter,
    this.resetAt,
    this.required = const <String>[],
  });

  /// HTTP status, or 0 when there was no response.
  final int status;
  final String code;
  final String? detail;
  final int? retryAfter;
  final String? resetAt;

  /// For legal_reaccept_required: the documents to accept (`terms`, `privacy`).
  final List<String> required;

  bool get isOffline => code == 'offline' || code == 'timeout';
  bool get isAuth => status == 401;
  bool get isLegalReaccept => code == 'legal_reaccept_required';

  /// Needs a paid plan or today's free allowance is used. The app has no purchase screen: it points to the website.
  bool get needsPass => code == 'quota_exceeded' || code == 'paid_feature';

  /// Plain wording for a student. Server `detail` text is used only where the code has no entry here.
  String get message => messageForCode(code, detail);

  @override
  String toString() => 'ApiException($status, $code)';

  static String messageForCode(String code, String? detail) {
    switch (code) {
      case 'offline':
        return 'You seem to be offline. Check your connection and try again. What you typed is kept.';
      case 'timeout':
        return 'That is taking too long. Check your connection and try again.';
      case 'auth_required':
      case 'session_expired':
        return 'Please sign in again.';
      case 'wrong_password':
        return 'The password is not right.';
      case 'bad_credentials':
        return 'Email or password is not right. Check them and sign in again.';
      case 'rate_limited':
        return 'Too many tries. Please wait a little and try again.';
      case 'email_taken':
        return 'An account with this email already exists. Try signing in instead.';
      case 'bad_email':
        return 'Enter a valid email address.';
      case 'weak_password':
        return 'Use a password of at least 8 characters.';
      case 'guardian_email_required':
        return 'Students under 18 need a parent or guardian email.';
      case 'guardian_email_same':
        return 'Use your parent or guardian\'s own email, not your own.';
      case 'terms_required':
        return 'Please accept the Terms of Service and the Privacy Notice to continue.';
      case 'legal_reaccept_required':
        return 'We have updated our Terms and Privacy Notice. Please read and accept them to continue.';
      case 'consent_required':
        return 'This feature stays off until your parent or guardian approves it. You can still practise questions.';
      case 'age_unverified':
        return 'We need your age before this feature can be used. You can add it on the Prepzy website.';
      case 'under_13':
        return 'This feature is not available for this account.';
      case 'quota_exceeded':
        return 'You have used today\'s free allowance. It resets at midnight UTC. '
            'A prep pass, bought on the Prepzy website, gives higher daily limits. Nothing you have done is lost.';
      case 'paid_feature':
        return 'This comes with a prep pass, which you can buy on the Prepzy website. '
            'Practice and fixing your mistakes stay available on the free plan.';
      case 'coming_soon':
        return 'This exam or section is coming soon. Maths for the SAT, GRE and GMAT is open now.';
      case 'item_withdrawn':
        return 'We are reviewing this question, so it is not being marked for now. Try another question.';
      case 'already_answered':
        return 'This question was already answered with a different answer.';
      case 'check_in_progress':
        return 'This check is still being worked on. Try again in a moment; it will not be counted twice.';
      case 'ai_paused':
        return 'Some extra help is paused right now. Your working is still checked.';
      case 'nothing_to_repair':
        return 'There is no step to rewrite for this mistake right now. Try a fresh question instead.';
      case 'repair_unavailable':
        return 'This step cannot be checked right now. Try writing the step as an equation, or skip to a fresh question.';
      case 'not_found':
        return 'We could not find that. Go back and try again.';
      case 'service_unavailable':
      case 'model_unavailable':
        return 'The service is busy right now. Please try again in a moment.';
      case 'server_error':
        return 'Something went wrong on our side. Please try again.';
      case 'bad_response':
        return 'The app could not read the reply. Please try again.';
      case 'forbidden':
        return (detail != null && detail.isNotEmpty)
            ? detail
            : 'That is not available right now.';
      case 'invalid_input':
        return (detail != null && detail.isNotEmpty)
            ? detail
            : 'Please check what you entered and try again.';
      default:
        return (detail != null && detail.isNotEmpty)
            ? detail
            : 'Something unexpected happened. Please try again.';
    }
  }
}
