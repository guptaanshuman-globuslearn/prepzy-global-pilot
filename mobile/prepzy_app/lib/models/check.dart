import '../util/json.dart';

/// One question from GET /v1/cartridges/{id}/questions (text and choices only, never answers).
class BankQuestion {
  const BankQuestion({
    required this.id,
    required this.text,
    this.choices = const <String, String>{},
    this.contentArea = '',
  });

  final String id;
  final String text;
  final Map<String, String> choices;
  final String contentArea;

  factory BankQuestion.fromJson(Map<String, dynamic> j) => BankQuestion(
        id: str(j['id']),
        text: str(j['question']),
        choices: strMap(j['choices']),
        contentArea: str(j['content_area']),
      );
}

class CheckedLine {
  const CheckedLine({
    required this.index,
    required this.text,
    required this.status,
  });

  final int index;
  final String text;

  /// ok | wrong | look_again | off_track | unchecked | answer | after_error (CheckResult.LineResult)
  final String status;

  factory CheckedLine.fromJson(Map<String, dynamic> j) => CheckedLine(
        index: intOf(j['index']),
        text: str(j['text']),
        status: str(j['status'], 'unchecked'),
      );
}

class WrongStep {
  const WrongStep({
    required this.lineNumber,
    required this.text,
    required this.basis,
    this.reason = '',
    this.evidence,
    this.hint,
  });

  /// 1-based, for display.
  final int lineNumber;
  final String text;

  /// proof | known_trap | ai_suggestion
  final String basis;
  final String reason;
  final String? evidence;
  final String? hint;

  factory WrongStep.fromJson(Map<String, dynamic> j) => WrongStep(
        lineNumber: intOf(j['line_number']),
        text: str(j['text']),
        basis: str(j['basis']),
        reason: str(j['reason']),
        evidence: strOrNull(j['evidence']),
        hint: strOrNull(j['hint']),
      );
}

class CheckExplanation {
  const CheckExplanation({
    this.whatWentWrong,
    this.correctedStep,
    this.correctAnswer,
    this.fullSolution = const <String>[],
    this.fasterMethod,
  });

  final String? whatWentWrong;
  final String? correctedStep;
  final String? correctAnswer;
  final List<String> fullSolution;
  final String? fasterMethod;

  factory CheckExplanation.fromJson(Map<String, dynamic> j) => CheckExplanation(
        whatWentWrong: strOrNull(j['what_went_wrong']),
        correctedStep: strOrNull(j['corrected_step']),
        correctAnswer: strOrNull(j['correct_answer']),
        fullSolution: strList(j['full_solution']),
        fasterMethod: strOrNull(j['faster_method']),
      );

  bool get isEmpty =>
      (whatWentWrong ?? '').isEmpty &&
      (correctedStep ?? '').isEmpty &&
      (correctAnswer ?? '').isEmpty &&
      fullSolution.isEmpty &&
      (fasterMethod ?? '').isEmpty;
}

/// POST /v1/check (CheckResult in src/prepzy_check/result.py). The verdict is decided by the server; the app
/// only displays it.
class CheckResult {
  const CheckResult({
    required this.verdict,
    required this.headline,
    this.lines = const <CheckedLine>[],
    this.firstWrongStep,
    this.explanation,
    this.answerStatus = '',
    this.studentAnswer,
    this.notes = const <String>[],
    this.coaching = const <String>[],
    this.questionText,
    this.aiPaused,
    this.misconception,
    this.questionId,
    this.cartridge,
  });

  /// correct | incorrect | confirm_reading | no_answer | needs_review
  final String verdict;
  final String headline;
  final List<CheckedLine> lines;
  final WrongStep? firstWrongStep;
  final CheckExplanation? explanation;
  final String answerStatus;
  final String? studentAnswer;
  final List<String> notes;
  final List<String> coaching;
  final String? questionText;
  final String? aiPaused;

  /// The mistake-library id behind the error, when a known one matched (names the mistake to fix).
  final String? misconception;

  /// The bank question that was checked (question.question_id / question.cartridge).
  final String? questionId;
  final String? cartridge;

  /// The server proved a line wrong (not a known trap, not an AI suggestion). Only then is "Fix this line" offered.
  bool get hasProvenWrongLine =>
      verdict == 'incorrect' && firstWrongStep?.basis == 'proof';

  /// The server could not decide without guessing: shown as "I can't pin down the line".
  bool get abstained => verdict == 'needs_review';

  factory CheckResult.fromJson(Map<String, dynamic> j) {
    final fws = j['first_wrong_step'];
    final exp = j['explanation'];
    return CheckResult(
      verdict: str(j['verdict']),
      headline: str(j['headline']),
      lines: asList(j['lines'])
          .map((e) => CheckedLine.fromJson(asMap(e)))
          .toList(growable: false),
      firstWrongStep: fws is Map ? WrongStep.fromJson(asMap(fws)) : null,
      explanation: exp is Map ? CheckExplanation.fromJson(asMap(exp)) : null,
      answerStatus: str(j['answer_status']),
      studentAnswer: strOrNull(j['student_answer']),
      notes: strList(j['notes']),
      coaching: strList(j['coaching']),
      questionText: strOrNull(asMap(j['question'])['question']),
      aiPaused: strOrNull(j['ai_paused']),
      misconception: strOrNull(j['misconception']),
      questionId: strOrNull(asMap(j['question'])['question_id']),
      cartridge: strOrNull(asMap(j['question'])['cartridge']),
    );
  }
}
