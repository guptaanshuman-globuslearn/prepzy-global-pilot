import 'secure_kv.dart';

/// Holds the access token, the refresh token and the student id. Tokens live in secure storage only; they are
/// never written to logs or shown.
class TokenStore {
  TokenStore(this._kv);

  final SecureKv _kv;

  static const String _kAccess = 'auth.access';
  static const String _kRefresh = 'auth.refresh';
  static const String _kStudent = 'auth.student';

  String? _access;
  String? _refresh;
  String? _student;
  bool _loaded = false;

  Future<void> load() async {
    if (_loaded) return;
    _access = await _kv.read(_kAccess);
    _refresh = await _kv.read(_kRefresh);
    _student = await _kv.read(_kStudent);
    _loaded = true;
  }

  String? get access => _access;
  String? get refresh => _refresh;
  String? get studentId => _student;
  bool get hasSession => _access != null && _access!.isNotEmpty;

  Future<void> save({
    required String access,
    String? refresh,
    String? studentId,
  }) async {
    _loaded = true;
    _access = access;
    await _kv.write(_kAccess, access);
    if (refresh != null) {
      _refresh = refresh;
      await _kv.write(_kRefresh, refresh);
    }
    if (studentId != null) {
      _student = studentId;
      await _kv.write(_kStudent, studentId);
    }
  }

  Future<void> clear() async {
    _access = null;
    _refresh = null;
    _student = null;
    _loaded = true;
    await _kv.delete(_kAccess);
    await _kv.delete(_kRefresh);
    await _kv.delete(_kStudent);
  }
}
