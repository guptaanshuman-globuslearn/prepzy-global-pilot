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
    );
  }
}
