import '../models/fix.dart';
import '../models/mistake.dart';

/// The calls behind "Fix this line" and "Fresh question" (the web's Fix my mistakes loop). [Repository] implements
/// it against the server; widget tests use a fake. Every verdict comes from the server.
abstract class FixApi {
  /// GET /v1/learning/mistakes?cartridge=
  Future<List<Mistake>> mistakes(String cartridge);

  /// POST /v1/learning/mistakes/{mid}/repair {working}
  Future<RepairOutcome> repairLine(String mistakeId, String working);

  /// POST /v1/learning/mistakes/{mid}/next
  Future<FixNext> fixNext(String mistakeId);

  /// POST /v1/learning/mistakes/{mid}/answer {item_id, response, working}
  Future<FixAnswer> fixAnswer(String mistakeId, String itemId, Object response,
      {String? working});
}
