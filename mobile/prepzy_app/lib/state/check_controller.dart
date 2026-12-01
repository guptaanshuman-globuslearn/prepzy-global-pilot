import 'dart:async';

import 'package:flutter/foundation.dart';

import '../api/api_exception.dart';
import '../models/check.dart';
import '../repository.dart';
import '../util/drafts.dart';

/// Check my working: the student picks a question from the bank, types their steps one per line, and sends them.
/// The server decides the verdict; this controller only keeps the draft, the retry key and the result.
class CheckController extends ChangeNotifier {
  CheckController({
    required this.repo,
    required this.drafts,
    required this.accountId,
    String Function()? keyFactory,
  }) : _newKey = keyFactory ?? newAttemptKey;

  final Repository repo;
  final DraftStore drafts;
  final String Function() accountId;
  final String Function() _newKey;

  String? cartridge;
  List<BankQuestion> bank = const <BankQuestion>[];
  bool loadingBank = false;
  bool bankLoaded = false;
  ApiException? bankError;

  BankQuestion? chosen;
  String working = '';
  bool draftSaved = false;

  bool submitting = false;
  CheckResult? result;
  ApiException? error;

  String? _attemptKey;
  String? _keyedWorking;
  bool _disposed = false;

  @override
  void dispose() {
    _disposed = true;
    super.dispose();
  }

  void _notify() {
    if (!_disposed) notifyListeners();
  }

  /// Load the bank the first time, or when the exam changed.
  Future<void> ensureBank(String cartridgeId) async {
    if (bankLoaded && cartridge == cartridgeId) return;
    await loadBank(cartridgeId);
  }

  int _bankSeq = 0;

  Future<void> loadBank(String cartridgeId, {String query = ''}) async {
    final seq = ++_bankSeq;
    if (cartridge != cartridgeId) {
      cartridge = cartridgeId;
      bank = const <BankQuestion>[];
      chosen = null;
      working = '';
      result = null;
      error = null;
    }
    loadingBank = true;
    bankError = null;
    _notify();
    try {
      final found = await repo.bankQuestions(cartridgeId, query: query);
      if (seq != _bankSeq) return; // a newer search or exam choice has taken over
      bank = found;
      bankLoaded = true;
    } on ApiException catch (e) {
      if (seq != _bankSeq) return;
      bankError = e;
    }
    loadingBank = false;
    _notify();
  }

  Future<void> choose(BankQuestion q) async {
    // Read the saved draft first and switch question in one step, so the workspace never opens with an empty box
    // that would then overwrite the saved draft.
    String? saved;
    try {
      saved = await drafts.load(accountId(), 'check', q.id);
    } on Exception {
      saved = null;
    }
    chosen = q;
    result = null;
    error = null;
    _attemptKey = null;
    working = saved ?? '';
    draftSaved = saved != null && saved.isNotEmpty;
    _notify();
  }

  void backToList() {
    chosen = null;
    result = null;
    error = null;
    _notify();
  }

  void setWorking(String text) {
    working = text;
    final q = chosen;
    if (q != null) {
      drafts.remember(accountId(), 'check', q.id, text);
      unawaited(_persistDraft(q.id, text));
    }
    _notify();
  }

  Future<void> _persistDraft(String questionId, String text) async {
    try {
      await drafts.persist(accountId(), 'check', questionId, text);
      draftSaved = text.isNotEmpty;
    } on Exception {
      draftSaved = false;
    }
    _notify();
  }

  bool get canSubmit =>
      chosen != null && !submitting && working.trim().isNotEmpty;

  /// One logical submission = one key. A retry of the same text after a failure reuses the key, so the server
  /// returns the first result and counts it once. Changed text gets a new key.
  String _keyFor(String text) {
    if (_attemptKey == null || _keyedWorking != text) {
      _attemptKey = _newKey();
      _keyedWorking = text;
    }
    return _attemptKey!;
  }

  Future<void> submit() async {
    final q = chosen;
    final c = cartridge;
    if (q == null || c == null || !canSubmit) return;
    final text = working.trim();
    final key = _keyFor(text);
    submitting = true;
    error = null;
    _notify();
    try {
      final r = await repo.check(
        cartridge: c,
        questionId: q.id,
        working: text,
        attemptKey: key,
      );
      _attemptKey = null;
      _keyedWorking = null;
      // The student may have gone back to the list or picked another question while this was in flight.
      if (identical(chosen, q)) result = r;
    } on ApiException catch (e) {
      if (identical(chosen, q)) error = e;
    }
    submitting = false;
    _notify();
  }

  /// Try the same question again with new working. The draft stays until the student changes it.
  void editWorking() {
    result = null;
    _notify();
  }
}
