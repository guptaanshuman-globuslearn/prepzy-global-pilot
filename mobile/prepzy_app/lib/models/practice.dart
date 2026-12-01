import '../util/json.dart';

/// A figure shown with a question (stimulus.figure): a graph or diagram drawn by the server as an SVG data URI, its
/// description for screen readers and the table of what it labels. Same-origin data only; nothing is fetched.
class Figure {
  const Figure({
    required this.src,
    required this.alt,
    this.caption,
    this.tableCaption = '',
    this.headers = const <String>[],
    this.rows = const <List<String>>[],
  });

  final String src;
  final String alt;
  final String? caption;
  final String tableCaption;
  final List<String> headers;
  final List<List<String>> rows;

  /// The SVG bytes when `src` is a base64 SVG data URI; null for anything else (never a remote URL).
  String? get svgBase64 {
    const prefix = 'data:image/svg+xml;base64,';
    return src.startsWith(prefix) ? src.substring(prefix.length) : null;
  }

  static Figure? fromStimulus(Object? stimulus) {
    final fig = asMap(asMap(stimulus)['figure']);
    final src = str(fig['src']);
    if (src.isEmpty) return null;
    final table = asMap(fig['data_table']);
    return Figure(
      src: src,
      alt: str(fig['alt'], 'Figure'),
      caption: strOrNull(fig['caption']),
      tableCaption: str(table['caption']),
      headers: strList(table['headers']),
      rows: asList(table['rows']).map((r) => strList(r)).toList(growable: false),
    );
  }
}

/// A question as the server serves it (practice.public in src/prepzy_check/practice.py): never the key.
class Question {
  const Question({
    required this.id,
    required this.text,
    required this.choices,
    required this.answerFormat,
    this.multi = false,
    this.skill = '',
    this.contentArea = '',
    this.position,
    this.total,
    this.responseHint,
    this.figure,
  });

  final String id;
  final String text;

  /// Letter -> choice text, in the server's order. Empty means the student types the answer.
  final Map<String, String> choices;
  final String answerFormat;
  final bool multi;
  final String skill;
  final String contentArea;
  final int? position;
  final int? total;
  final String? responseHint;
  final Figure? figure;

  bool get hasChoices => choices.isNotEmpty;

  factory Question.fromJson(Map<String, dynamic> j) => Question(
        id: str(j['id']),
        text: str(j['question']),
        choices: strMap(j['choices']),
        answerFormat: str(j['answer_format']),
        multi: boolOf(j['multi']),
        skill: str(j['skill']),
        contentArea: str(j['content_area']),
        position: intOrNull(j['position']),
        total: intOrNull(j['total']),
        responseHint: strOrNull(j['response_hint']),
        figure: Figure.fromStimulus(j['stimulus']),
      );
}

/// `progress` (practice.state) inside an answer result, and the body of POST /v1/practice/sessions.
class SessionState {
  const SessionState({
    required this.sessionId,
    required this.cartridge,
    this.mode = '',
    this.length = 0,
    this.answered = 0,
    this.finished = false,
  });

  final String sessionId;
  final String cartridge;
  final String mode;
  final int length;
  final int answered;
  final bool finished;

  factory SessionState.fromJson(Map<String, dynamic> j) => SessionState(
        sessionId: str(j['session_id']),
        cartridge: str(j['cartridge']),
        mode: str(j['mode']),
        length: intOf(j['length']),
        answered: intOf(j['answered']),
        finished: boolOf(j['finished']),
      );
}

/// GET /v1/practice/sessions/{sid}/next -> {done, item, mode}
class NextItem {
  const NextItem({required this.done, this.question});
  final bool done;
  final Question? question;

  factory NextItem.fromJson(Map<String, dynamic> j) {
    final item = j['item'];
    return NextItem(
      done: boolOf(j['done']),
      question: item is Map ? Question.fromJson(asMap(item)) : null,
    );
  }
}

/// The mistake the server opened or updated for this answer (answer response `learning`).
class LearningNote {
  const LearningNote({
    required this.mistakeId,
    this.name = '',
    this.state = '',
    this.nextStepLabel = '',
  });

  final String mistakeId;
  final String name;
  final String state;
  final String nextStepLabel;

  factory LearningNote.fromJson(Map<String, dynamic> j) => LearningNote(
        mistakeId: str(j['mistake_id']),
        name: str(j['name']),
        state: str(j['state']),
        nextStepLabel: str(asMap(j['next_step'])['label']),
      );
}

/// POST /v1/practice/sessions/{sid}/answer. `correct` is the server's verdict; the app only displays it.
class AnswerResult {
  const AnswerResult({
    required this.correct,
    required this.correctAnswer,
    required this.response,
    this.why,
    this.correctedStep,
    this.solution = const <String>[],
    this.fasterMethod,
    this.paceNote,
    this.replayed = false,
    this.finished = false,
    this.learning,
  });

  final bool correct;
  final String correctAnswer;
  final String response;
  final String? why;
  final String? correctedStep;
  final List<String> solution;
  final String? fasterMethod;
  final String? paceNote;
  final bool replayed;
  final bool finished;
  final LearningNote? learning;

  factory AnswerResult.fromJson(Map<String, dynamic> j) {
    final learning = j['learning'];
    return AnswerResult(
      correct: boolOf(j['correct']),
      correctAnswer: str(j['correct_answer']),
      response: str(j['response']),
      why: strOrNull(j['why']),
      correctedStep: strOrNull(j['corrected_step']),
      solution: strList(j['solution']),
      fasterMethod: strOrNull(j['faster_method']),
      paceNote: strOrNull(j['pace_note']),
      replayed: boolOf(j['replayed']),
      finished: boolOf(asMap(j['progress'])['finished']),
      learning: learning is Map ? LearningNote.fromJson(asMap(learning)) : null,
    );
  }
}

/// One entry of GET /v1/practice/sessions/active
class ActiveSession {
  const ActiveSession({
    required this.sessionId,
    required this.cartridge,
    this.length = 0,
    this.answered = 0,
  });

  final String sessionId;
  final String cartridge;
  final int length;
  final int answered;

  factory ActiveSession.fromJson(Map<String, dynamic> j) => ActiveSession(
        sessionId: str(j['session_id']),
        cartridge: str(j['cartridge']),
        length: intOf(j['length']),
        answered: intOf(j['answered']),
      );
}

/// GET /v1/practice/sessions/{sid}/summary (the parts shown).
class SessionSummary {
  const SessionSummary({
    this.answered = 0,
    this.correct = 0,
    this.mistakeNames = const <String>[],
  });

  final int answered;
  final int correct;
  final List<String> mistakeNames;

  factory SessionSummary.fromJson(Map<String, dynamic> j) => SessionSummary(
        answered: intOf(j['answered']),
        correct: intOf(j['correct']),
        mistakeNames: asList(j['mistakes'])
            .map((e) => str(asMap(e)['name']))
            .where((s) => s.isNotEmpty)
            .toList(growable: false),
      );
}
