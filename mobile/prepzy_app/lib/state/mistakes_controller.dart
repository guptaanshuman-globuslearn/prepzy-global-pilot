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

  Future<void> load(String cartridge) async {
    loading = true;
    error = null;
    if (!_disposed) notifyListeners();
    try {
      items = await repo.mistakes(cartridge);
      loaded = true;
      final id = selected?.id;
      Mistake? again;
      for (final m in items) {
        if (m.id == id) again = m;
      }
      selected = again;
    } on ApiException catch (e) {
      error = e;
    }
    loading = false;
    if (!_disposed) notifyListeners();
  }

  void select(Mistake? m) {
    selected = m;
    if (!_disposed) notifyListeners();
  }
}
