import '../api/secure_kv.dart';

/// Typed drafts are kept in memory and, per account and question, in secure storage on this device ("Saved on this
/// device"). They are cleared at sign-out. Nothing is sent anywhere until the student submits.
class DraftStore {
  DraftStore(this._kv);

  final SecureKv _kv;
  final Map<String, String> _memory = <String, String>{};

  static const String _prefix = 'draft|';

  String _key(String account, String scope, String questionId) =>
      '$_prefix$account|$scope|$questionId';

  /// Memory first, then secure storage.
  Future<String?> load(String account, String scope, String questionId) async {
    final k = _key(account, scope, questionId);
    final inMemory = _memory[k];
    if (inMemory != null) return inMemory;
    String? stored;
    try {
      stored = await _kv.read(k);
    } on Exception {
      return null; // secure storage unavailable: a missing draft must not break the question
    }
    if (stored != null) _memory[k] = stored;
    return stored;
  }

  /// Synchronous memory write (call on every keystroke); [persist] writes to secure storage.
  void remember(String account, String scope, String questionId, String text) {
    _memory[_key(account, scope, questionId)] = text;
  }

  Future<void> persist(
      String account, String scope, String questionId, String text) async {
    final k = _key(account, scope, questionId);
    _memory[k] = text;
    if (text.isEmpty) {
      await _kv.delete(k);
    } else {
      await _kv.write(k, text);
    }
  }

  Future<void> clear(String account, String scope, String questionId) async {
    final k = _key(account, scope, questionId);
    _memory.remove(k);
    await _kv.delete(k);
  }

  /// Sign-out: every draft of this account, memory and storage.
  Future<void> clearAccount(String account) async {
    final start = '$_prefix$account|';
    _memory.removeWhere((k, _) => k.startsWith(start));
    final all = await _kv.readAll();
    for (final k in all.keys) {
      if (k.startsWith(start)) await _kv.delete(k);
    }
  }

  /// Sign-out when the account is not known: every draft.
  Future<void> clearAll() async {
    _memory.clear();
    final all = await _kv.readAll();
    for (final k in all.keys) {
      if (k.startsWith(_prefix)) await _kv.delete(k);
    }
  }
}
