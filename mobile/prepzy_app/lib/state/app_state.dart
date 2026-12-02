import 'dart:async';

import 'package:flutter/foundation.dart';

import '../api/api_client.dart';
import '../api/api_exception.dart';
import '../api/secure_kv.dart';
import '../models/auth.dart';
import '../models/exams.dart';
import '../models/me.dart';
import '../repository.dart';
import '../util/drafts.dart';

enum AuthStatus {
  /// Reading the stored session.
  starting,
  signedOut,

  /// Signed in, but the server wants updated Terms and Privacy accepted first.
  needsLegal,
  signedIn,
}

/// Who is signed in, what the server says about them, and which exam is chosen.
class AppState extends ChangeNotifier {
  AppState({
    required this.api,
    required this.repo,
    required this.drafts,
    required SecureKv kv,
  }) : _kv = kv {
    api.onSessionEnded = _onSessionEnded;
    api.onLegalRequired = _onLegalRequired;
  }

  final ApiClient api;
  final Repository repo;
  final DraftStore drafts;
  final SecureKv _kv;

  static const String _kExam = 'pref.exam';

  AuthStatus status = AuthStatus.starting;
  Me? me;
  PlatformInfo platform = PlatformInfo.fallback();
  String selectedCartridge = openExamSections.first.cartridge;

  /// Documents the server wants accepted (from /v1/me or a 403 legal_reaccept_required).
  List<String> legalRequired = const <String>[];

  /// True when the session ended by itself (expired); the sign-in screen can say so.
  bool sessionExpired = false;

  /// True right after the student deleted their account here; the sign-in screen says so.
  bool accountDeleted = false;

  /// The account id, for per-account draft keys.
  String get accountId => api.tokens.studentId ?? me?.id ?? '';

  /// Reads the saved session and the public platform info, then the account.
  Future<void> start() async {
    try {
      final saved = await _kv.read(_kExam);
      if (saved != null) selectedCartridge = saved;
    } on Exception {
      // The remembered exam is a convenience; the first open exam is used.
    }
    try {
      await api.tokens.load();
    } on Exception {
      // Secure storage could not be read (a locked or reset keystore): show sign-in instead of an endless spinner.
      await _forgetDevice(drafts: false);
      status = AuthStatus.signedOut;
      notifyListeners();
      await refreshPlatform();
      return;
    }
    await refreshPlatform();
    if (api.tokens.hasSession) {
      await refreshMe();
    } else {
      status = AuthStatus.signedOut;
      notifyListeners();
    }
  }

  Future<void> refreshPlatform() async {
    try {
      platform = await repo.platform();
    } on ApiException {
      platform = PlatformInfo.fallback();
    }
    final open = platform.open;
    if (open.isNotEmpty && !open.any((e) => e.cartridge == selectedCartridge)) {
      selectedCartridge = open.first.cartridge;
    }
    notifyListeners();
  }

  /// GET /v1/me. A network failure keeps the saved session (the app shows what it can); 401 is handled by the
  /// client (sign-in).
  Future<void> refreshMe() async {
    try {
      me = await repo.me();
      legalRequired = me!.legal.required;
      status = legalRequired.isNotEmpty
          ? AuthStatus.needsLegal
          : AuthStatus.signedIn;
      sessionExpired = false;
    } on ApiException catch (e) {
      if (e.isAuth) {
        // _onSessionEnded already ran.
      } else if (e.isLegalReaccept) {
        status = AuthStatus.needsLegal;
      } else if (status == AuthStatus.starting ||
          (status == AuthStatus.signedOut && api.tokens.hasSession)) {
        // Offline at start with a saved session, or just signed in and /v1/me failed on the network: the tokens
        // are saved, so let the student in; screens show their own retry states.
        status = AuthStatus.signedIn;
      }
    }
    notifyListeners();
  }

  Future<void> selectExam(String cartridge) async {
    selectedCartridge = cartridge;
    notifyListeners();
    try {
      await _kv.write(_kExam, cartridge);
    } on Exception {
      // Remembering the choice is a convenience; the choice itself already applies.
    }
  }

  /// Removes the tokens and (optionally) this account's drafts from the device. A storage failure never keeps the
  /// student signed in: the in-memory session is dropped whatever the keystore says.
  Future<void> _forgetDevice({required bool drafts, String account = ''}) async {
    try {
      await api.tokens.clear();
    } on Exception {
      // TokenStore.clear drops the in-memory tokens before touching storage.
    }
    if (!drafts) return;
    try {
      if (account.isEmpty) {
        await this.drafts.clearAll();
      } else {
        await this.drafts.clearAccount(account);
      }
    } on Exception {
      // Drafts left in storage are keyed to this account and unreadable to anyone signing in as someone else.
    }
  }

  /// Cartridge ids that are open now (not coming soon, not switched off), from GET /v1/platform.
  Set<String> get openCartridges =>
      platform.open.map((e) => e.cartridge).toSet();

  ExamSection get selectedSection => openExamSections.firstWhere(
        (e) => e.cartridge == selectedCartridge,
        orElse: () => openExamSections.first,
      );

  // ---- sign in / up / out ---------------------------------------------------------------------------------

  Future<void> signIn(String email, String password) async {
    final session = await repo.signIn(email, password);
    await _adopt(session);
  }

  /// Returns the "check your email" message when the server wants the address confirmed first, else null.
  Future<String?> signUp({
    required String name,
    required String email,
    required String password,
    required int birthYear,
    required String country,
    required bool acceptTerms,
    required bool researchConsent,
    String? guardianEmail,
  }) async {
    final outcome = await repo.signUp(
      name: name,
      email: email,
      password: password,
      birthYear: birthYear,
      country: country,
      acceptTerms: acceptTerms,
      researchConsent: researchConsent,
      guardianEmail: guardianEmail,
    );
    final session = outcome.session;
    if (session == null) return outcome.checkEmailMessage;
    await _adopt(session);
    return null;
  }

  Future<void> _adopt(AuthSession session) async {
    if (!session.valid) {
      throw ApiException(status: 0, code: 'bad_response');
    }
    await api.tokens.save(
      access: session.token,
      refresh: session.refreshToken,
      studentId: session.studentId,
    );
    sessionExpired = false;
    accountDeleted = false;
    await refreshMe();
  }

  /// Explicit sign-out: tells the server (best effort), then clears tokens and every draft of this account.
  Future<void> signOut() async {
    final account = accountId;
    final refresh = api.tokens.refresh;
    // The device signs out at once; the server is told in the background (it needs only the refresh token).
    final cleared = _forgetDevice(drafts: true, account: account);
    me = null;
    legalRequired = const <String>[];
    sessionExpired = false;
    status = AuthStatus.signedOut;
    notifyListeners();
    await cleared;
    if (refresh != null && refresh.isNotEmpty) {
      unawaited(repo.signOutOnServer(refreshToken: refresh));
    }
  }

  /// POST /v1/me/erase (Apple 5.1.1(v): deletion is started inside the app). The server needs the password and the
  /// confirmation text. On success every token and draft of this account is removed from the device.
  Future<void> deleteAccount(String password) async {
    final account = accountId;
    await repo.eraseAccount(password);
    await _forgetDevice(drafts: true, account: account);
    me = null;
    legalRequired = const <String>[];
    sessionExpired = false;
    accountDeleted = true;
    status = AuthStatus.signedOut;
    notifyListeners();
  }

  // ---- legal ----------------------------------------------------------------------------------------------

  /// POST /v1/me/legal for every document the server listed. On success the app carries on.
  Future<void> acceptUpdatedTerms() async {
    final docs = legalRequired.isNotEmpty
        ? legalRequired
        : const <String>['terms', 'privacy'];
    final result = await repo.acceptLegal(docs);
    legalRequired = result.required;
    if (legalRequired.isEmpty) {
      await refreshMe();
    } else {
      status = AuthStatus.needsLegal;
      notifyListeners();
    }
  }

  Future<void> setResearchConsent(bool on) async {
    await repo.acceptLegal(const <String>[], research: on);
    await refreshMe();
  }

  // ---- callbacks from the API client ----------------------------------------------------------------------

  void _onSessionEnded() {
    if (status == AuthStatus.signedOut) return; // already showing sign-in
    // The session ran out. Drafts stay on this device so the student can sign in again and find them.
    me = null;
    sessionExpired = true;
    status = AuthStatus.signedOut;
    notifyListeners();
  }

  void _onLegalRequired(List<String> required) {
    legalRequired =
        required.isEmpty ? const <String>['terms', 'privacy'] : required;
    status = AuthStatus.needsLegal;
    notifyListeners();
  }
}
