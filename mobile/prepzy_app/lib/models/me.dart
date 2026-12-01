import '../util/json.dart';

class Entitlement {
  const Entitlement({
    this.plan = 'free',
    this.activeUntil,
    this.practiceLimit,
    this.practiceUsed = 0,
  });

  final String plan;
  final String? activeUntil;
  final int? practiceLimit;
  final int practiceUsed;

  bool get isFree => plan == 'free';

  /// Practice questions left today on the free plan, or null when unlimited or unknown.
  int? get practiceLeft {
    final limit = practiceLimit;
    if (limit == null || limit >= 100000) return null;
    final left = limit - practiceUsed;
    return left < 0 ? 0 : left;
  }

  factory Entitlement.fromJson(Map<String, dynamic> j) {
    final limits = asMap(j['limits']);
    final used = asMap(j['used_today']);
    return Entitlement(
      plan: str(j['plan'], 'free'),
      activeUntil: strOrNull(j['active_until']),
      practiceLimit: intOrNull(limits['practice']),
      practiceUsed: intOf(used['practice']),
    );
  }
}

/// `legal` block of GET /v1/me (consent.legal_status): which documents still need accepting, research choice.
class LegalStatus {
  const LegalStatus({
    this.required = const <String>[],
    this.firstTime = false,
    this.research = false,
  });

  final List<String> required;
  final bool firstTime;
  final bool research;

  bool get needsAccept => required.isNotEmpty;

  factory LegalStatus.fromJson(Map<String, dynamic> j) => LegalStatus(
        required: strList(j['required']),
        firstTime: boolOf(j['first_time']),
        research: boolOf(j['research']),
      );
}

/// GET /v1/me
class Me {
  const Me({
    required this.id,
    required this.email,
    this.name = '',
    this.country = '',
    this.exam = '',
    this.birthYear,
    this.entitlement = const Entitlement(),
    this.legal = const LegalStatus(),
    this.guardianState = 'adult',
    this.guardianEmailHint = '',
    this.typedCheckAllowed = true,
  });

  final String id;
  final String email;
  final String name;
  final String country;
  final String exam;
  final int? birthYear;
  final Entitlement entitlement;
  final LegalStatus legal;

  /// consent.state from guardian.status: adult | unknown_age | under_13 | none | pending | approved | declined |
  /// revoked.
  final String guardianState;
  final String guardianEmailHint;
  final bool typedCheckAllowed;

  /// True when a guardian has not approved yet and the account is one that needs it.
  bool get guardianPending => const <String>{
        'none',
        'pending',
        'declined',
        'revoked',
      }.contains(guardianState);

  factory Me.fromJson(Map<String, dynamic> j) {
    final consent = asMap(j['consent']);
    final features = asMap(j['features']);
    return Me(
      id: str(j['id']),
      email: str(j['email']),
      name: str(j['name']),
      country: str(j['country']),
      exam: str(j['exam']),
      birthYear: intOrNull(j['birth_year']),
      entitlement: Entitlement.fromJson(asMap(j['entitlement'])),
      legal: LegalStatus.fromJson(asMap(j['legal'])),
      guardianState: str(consent['state'], 'adult'),
      guardianEmailHint: str(consent['guardian_email_hint']),
      typedCheckAllowed: features.containsKey('typed_check')
          ? boolOf(features['typed_check'], true)
          : true,
    );
  }
}
