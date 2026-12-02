import '../util/json.dart';
import 'check.dart';
import 'mistake.dart';
import 'practice.dart';

/// POST /v1/learning/mistakes/{mid}/repair -> {repaired, verdict, message, first_wrong_step, mistake}.
/// The same deterministic checker as every other check decides; the app only shows the reply.
class RepairOutcome {
  const RepairOutcome({
    required this.repaired,
    required this.verdict,
    required this.message,
    this.firstWrongStep,
  });

  /// True only when the server says so. Anything missing or unexpected reads as not repaired (fail closed).
  final bool repaired;

  /// correct | incorrect | anything else the checker returns (a line it could not check)
  final String verdict;
  final String message;
  final WrongStep? firstWrongStep;

  /// The server checked the line and it still does not follow.
  bool get stillWrong => !repaired && verdict == 'incorrect';

  factory RepairOutcome.fromJson(Map<String, dynamic> j) {
    final verdict = str(j['verdict']);
    final fws = j['first_wrong_step'];
    return RepairOutcome(
      // both fields must agree before the app ever says "Fixed"
      repaired: j['repaired'] == true && verdict == 'correct',
      verdict: verdict,
      message: str(j['message']),
      firstWrongStep: fws is Map ? WrongStep.fromJson(asMap(fws)) : null,
    );
  }
}

/// POST /v1/learning/mistakes/{mid}/next -> {mistake, item, show_working, key_idea, unavailable}
class FixNext {
  const FixNext({
    required this.mistake,
    this.item,
    this.showWorking = false,
    this.keyIdea,
    this.unavailable,
  });

  final Mistake mistake;

  /// The fresh question to answer, or null when there is none to serve right now.
  final Question? item;
  final bool showWorking;
  final String? keyIdea;
  final String? unavailable;

  factory FixNext.fromJson(Map<String, dynamic> j) {
    final item = j['item'];
    final q = item is Map ? Question.fromJson(asMap(item)) : null;
    return FixNext(
      mistake: Mistake.fromJson(asMap(j['mistake'])),
      item: (q == null || q.id.isEmpty) ? null : q,
      showWorking: boolOf(j['show_working']),
      keyIdea: strOrNull(j['key_idea']),
      unavailable: strOrNull(j['unavailable']),
    );
  }
}

/// POST /v1/learning/mistakes/{mid}/answer -> {correct, counted, grade, message, working_verdict, mistake}
class FixAnswer {
  const FixAnswer({
    required this.correct,
    required this.counted,
    required this.mistake,
    this.message,
    this.workingVerdict,
    this.correctAnswer,
    this.why,
    this.correctedStep,
    this.solution = const <String>[],
  });

  final bool correct;
  final bool counted;
  final Mistake mistake;
  final String? message;
  final String? workingVerdict;
  final String? correctAnswer;
  final String? why;
  final String? correctedStep;
  final List<String> solution;

  factory FixAnswer.fromJson(Map<String, dynamic> j) {
    final g = asMap(j['grade']);
    // correct only when the server's top-level flag and its grade agree (fail closed)
    final correct = j['correct'] == true && g['correct'] != false;
    return FixAnswer(
      correct: correct,
      counted: correct && j['counted'] == true,
      mistake: Mistake.fromJson(asMap(j['mistake'])),
      message: strOrNull(j['message']),
      workingVerdict: strOrNull(j['working_verdict']),
      correctAnswer: strOrNull(g['correct_answer']),
      why: strOrNull(g['why']),
      correctedStep: strOrNull(g['corrected_step']),
      solution: strList(g['solution']),
    );
  }

  /// The headline, worded as the web app words it.
  String get title {
    if (!correct) return 'Not this time.';
    if (counted) {
      return workingVerdict == 'correct'
          ? 'Right, and every step checks out. That counts.'
          : 'Right, on your own. That counts.';
    }
    return message != null
        ? 'Right answer.'
        : 'Right, with a hint. Good practice; it does not count yet.';
  }
}
