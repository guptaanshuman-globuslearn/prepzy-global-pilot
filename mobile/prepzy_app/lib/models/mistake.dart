import '../util/json.dart';

/// One item of GET /v1/learning/mistakes -> {mistakes: [...], next_action}. The list is learning.mistake(): the
/// `mistakes` table row plus name, skill_name, next_step, under_review and evidence_note.
class Mistake {
  const Mistake({
    required this.id,
    required this.name,
    required this.state,
    this.skillName = '',
    this.evidence = '',
    this.nextStepLabel = '',
    this.nextStepAction = '',
    this.underReview = false,
    this.evidenceNote,
    this.occurrences = 0,
    this.misconception,
    this.cartridge = '',
    this.repair,
  });

  final String id;
  final String name;

  /// detected | diagnosed | practising | review_due | provisionally_mastered | mastered | reopened
  final String state;
  final String skillName;
  final String evidence;
  final String nextStepLabel;
  final String nextStepAction;
  final bool underReview;
  final String? evidenceNote;
  final int occurrences;

  /// Mistake-library id, or null for "mistakes on this skill (no pattern identified)".
  final String? misconception;
  final String cartridge;

  /// The proven wrong line to rewrite first, when there is one (web: m.repair).
  final RepairTarget? repair;

  /// Plain-language state for a student.
  String get stateLabel {
    switch (state) {
      case 'detected':
        return 'Spotted';
      case 'diagnosed':
        return 'Understood';
      case 'practising':
        return 'Practising';
      case 'review_due':
        return 'Review coming up';
      case 'provisionally_mastered':
        return 'Nearly fixed';
      case 'mastered':
        return 'Fixed';
      case 'reopened':
        return 'Came back';
      default:
        return state;
    }
  }

  bool get isFixed => state == 'mastered';

  factory Mistake.fromJson(Map<String, dynamic> j) {
    final next = asMap(j['next_step']);
    return Mistake(
      id: str(j['id']),
      name: str(j['name'], 'Mistake'),
      state: str(j['state']),
      skillName: str(j['skill_name'], str(j['skill'])),
      evidence: str(j['evidence']),
      nextStepLabel: str(next['label']),
      nextStepAction: str(next['action']),
      underReview: boolOf(j['under_review']),
      evidenceNote: strOrNull(j['evidence_note']),
      occurrences: intOf(j['occurrences']),
      misconception: strOrNull(j['misconception']),
      cartridge: str(j['cartridge']),
      repair: RepairTarget.fromJson(j['repair']),
    );
  }
}

/// The first PROVEN wrong line of the latest checked working for a mistake, while it has not been repaired
/// (learning.repair_context in src/prepzy_check/learning.py). Null on the server when there is no line to fix.
class RepairTarget {
  const RepairTarget({
    required this.itemId,
    required this.line,
    required this.text,
    this.before = const <String>[],
    this.prompt = '',
  });

  final String itemId;

  /// 1-based line number of the first wrong line.
  final int line;
  final String text;

  /// The student's lines before the wrong one; the server keeps them as they are.
  final List<String> before;
  final String prompt;

  static RepairTarget? fromJson(Object? v) {
    if (v is! Map) return null;
    final j = asMap(v);
    final line = intOrNull(j['line']);
    if (line == null) return null;
    return RepairTarget(
      itemId: str(j['item_id']),
      line: line,
      text: str(j['text']),
      before: strList(j['before']),
      prompt: str(j['prompt']),
    );
  }
}
