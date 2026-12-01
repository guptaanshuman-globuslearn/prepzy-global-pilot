/// Sign-up validation. Mirrors the server's rules (SignUp in src/prepzy_check/app_routes.py, consent.possibly_minor)
/// so a student sees the problem before sending; the server still decides.
class Validators {
  Validators._();

  static final RegExp _email = RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$');

  /// SignUp.birth_year is 1940 to 2025.
  static const int minBirthYear = 1940;
  static const int maxBirthYear = 2025;

  static const int passwordMin = 8;
  static const int passwordMax = 200;

  static String? name(String? v) {
    final s = (v ?? '').trim();
    if (s.isEmpty) return 'Enter your name.';
    if (s.length > 80) return 'Use at most 80 characters.';
    return null;
  }

  static String? email(String? v) {
    final s = (v ?? '').trim();
    if (s.isEmpty) return 'Enter your email address.';
    if (s.length > 254 || !_email.hasMatch(s)) {
      return 'Enter a valid email address.';
    }
    return null;
  }

  static String? password(String? v) {
    final s = v ?? '';
    if (s.length < passwordMin) {
      return 'Use a password of at least $passwordMin characters.';
    }
    if (s.length > passwordMax) return 'Use at most $passwordMax characters.';
    return null;
  }

  static int? parseBirthYear(String? v) => int.tryParse((v ?? '').trim());

  static String? birthYear(String? v, {required int currentYear}) {
    final y = parseBirthYear(v);
    if (y == null) return 'Enter the year you were born, for example 2007.';
    if (y < minBirthYear || y > maxBirthYear || y > currentYear) {
      return 'Enter a year between $minBirthYear and ${currentYear < maxBirthYear ? currentYear : maxBirthYear}.';
    }
    return null;
  }

  /// consent.possibly_minor: (this year - birth year - 1) < 18. With only the year known, the younger reading is
  /// assumed, so someone born in 2008 counts as possibly under 18 in 2026.
  static bool possiblyMinor(int? birthYear, {required int currentYear}) =>
      birthYear != null && (currentYear - birthYear - 1) < 18;

  /// Required when the student may be under 18; must differ from the student's own email.
  static String? guardianEmail(String? v,
      {required bool required, String? ownEmail}) {
    final s = (v ?? '').trim();
    if (!required) return null;
    if (s.isEmpty) {
      return 'Enter a parent or guardian email. Students under 18 need one.';
    }
    final bad = email(s);
    if (bad != null) return bad;
    if (ownEmail != null && s.toLowerCase() == ownEmail.trim().toLowerCase()) {
      return 'Use your parent or guardian\'s own email, not your own.';
    }
    return null;
  }

  static String? terms(bool accepted) => accepted
      ? null
      : 'Please accept the Terms of Service and the Privacy Notice to create an account.';
}
