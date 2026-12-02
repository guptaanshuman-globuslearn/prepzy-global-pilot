import 'package:flutter/foundation.dart';

import '../api/api_exception.dart';
import '../models/mistake.dart';
import '../repository.dart';

/// My mistakes: GET /v1/learning/mistakes. Read only; the server owns every state change.
class MistakesController extends ChangeNotifier {
  MistakesController(this.repo);

  final Repository repo;

  List<Mistake> items = const <Mistake>[];
  bool loading = false;
  bool loaded = false;
  ApiException? error;
  Mistake? selected;
  bool _disposed = false;

  @override
  void dispose() {
    _disposed = true;
    super.dispose();
  }

  int _seq = 0;
  String? _cartridge;

  Future<void> load(String cartridge) async {
    // The newest request wins: a slow reply for the exam the student just left must not replace the list for the
    // exam they chose.
    final seq = ++_seq;
    _cartridge = cartridge;
    loading = true;
    error = null;
    if (!_disposed) notifyListeners();
    try {
      final found = await repo.mistakes(cartridge);
      if (seq != _seq) return;
      _take(found);
    } on ApiException catch (e) {
      if (seq != _seq) return;
      error = e;
    }
    loading = false;
    if (!_disposed) notifyListeners();
  }

  /// A list the mistake detail has just fetched for [cartridge] after a return from the fix loop: shown without
  /// asking the server again, and it wins over any load still on its way. Ignored when the list shows another exam.
  void adopt(String cartridge, List<Mistake> found) {
    if (_disposed || cartridge != _cartridge) return;
    ++_seq;
    _take(found);
    loading = false;
    error = null;
    notifyListeners();
  }

  void _take(List<Mistake> found) {
    items = found;
    loaded = true;
    final id = selected?.id;
    Mistake? again;
    for (final m in items) {
      if (m.id == id) again = m;
    }
    selected = again;
  }

  void select(Mistake? m) {
    selected = m;
    if (!_disposed) notifyListeners();
  }
}
