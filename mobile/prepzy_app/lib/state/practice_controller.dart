import 'dart:async';

import 'package:flutter/foundation.dart';

import '../api/api_exception.dart';
import '../models/practice.dart';
import '../repository.dart';
import '../util/drafts.dart';

enum PracticeStage {
  /// Nothing started yet: show the start button.
  idle,
  loading,

  /// A question is on screen and can be answered.
  question,
  submitting,

  /// The server's verdict is on screen.
  answered,

  /// The set is over: show the summary.
  finished,

  /// A call failed; [PracticeController.error] says why and [PracticeController.retry] repeats it.
  failed,
}

/// One practice set: create (or resume) a session, fetch the next question, send an answer, show the server's
/// verdict. The app never decides correctness.
class PracticeController extends ChangeNotifier {
  PracticeController({
    required this.repo,
    required this.drafts,
    required this.accountId,
    Stopwatch Function()? stopwatchFactory,
  }) : _newStopwatch = stopwatchFactory ?? Stopwatch.new;

  final Repository repo;
  final DraftStore drafts;
  final String Function() accountId;
  final Stopwatch Function() _newStopwatch;

  PracticeStage stage = PracticeStage.idle;
  String? cartridge;
  SessionState? session;
  Question? question;
  AnswerResult? result;
  SessionSummary? summary;
  ApiException? error;

  /// Letters chosen for a multiple-choice question.
  final Set<String> selected = <String>{};

  /// Text typed for a numeric-entry question.
  String typed = '';

  bool draftSaved = false;

  Future<void> Function()? _retry;
  Stopwatch _clock = Stopwatch();
  bool _disposed = false;

  @override
  void dispose() {
    _disposed = true;
    super.dispose();
  }

  void _notify() {
    if (!_disposed) notifyListeners();
  }

  /// Start a set for [cartridgeId], or resume an unfinished one for the same section.
  Future<void> start(String cartridgeId) async {
    // A call is already running, or a set for this section is already on screen (Today's button): carry on with it.
    if (stage == PracticeStage.loading || stage == PracticeStage.submitting) {
      return;
    }
    if (question != null &&
        cartridge == cartridgeId &&
        stage != PracticeStage.finished &&
        stage != PracticeStage.idle) {
      return;
    }
    cartridge = cartridgeId;
    await _run(() async {
      stage = PracticeStage.loading;
      _notify();
      var resumed = false;
      try {
        final active = await repo.activeSessions();
        for (final a in active) {
          if (a.cartridge == cartridgeId) {
            session = SessionState(
              sessionId: a.sessionId,
              cartridge: a.cartridge,
              length: a.length,
              answered: a.answered,
            );
            resumed = true;
            break;
          }
        }
      } on ApiException catch (e) {
        // Resuming is a convenience; a refusal that matters (sign-in, terms) will repeat on the next call.
        if (e.isAuth || e.isLegalReaccept) rethrow;
      }
      if (!resumed) {
        session = await repo.startPractice(cartridgeId);
      }
      await _loadNext();
    });
  }

  Future<void> _loadNext() async {
    final s = session;
    if (s == null) return;
    final next = await repo.nextQuestion(s.sessionId);
    result = null;
    selected.clear();
    typed = '';
    draftSaved = false;
    if (next.done || next.question == null) {
      // The answered question leaves the screen before the summary is asked for: if that call fails, the retry
      // screen must not offer the already-answered question again as if it were open.
      question = null;
      summary = await repo.summary(s.sessionId);
      stage = PracticeStage.finished;
      return;
    }
    final q = next.question!;
    question = q;
    String? saved;
    try {
      saved = await drafts.load(accountId(), 'practice', q.id);
    } on Exception {
      saved = null; // secure storage unavailable: start with an empty box rather than fail the question
    }
    if (saved != null && saved.isNotEmpty && !q.hasChoices) {
      typed = saved;
      draftSaved = true;
    }
    _clock = _newStopwatch()..start();
    stage = PracticeStage.question;
  }

  /// The question can be (re)submitted: it is on screen unanswered, or the last send of it failed.
  bool get _open =>
      stage == PracticeStage.question ||
      (stage == PracticeStage.failed && result == null);

  void toggleChoice(String letter) {
    final q = question;
    if (q == null || !_open) return;
    if (q.multi) {
      if (!selected.remove(letter)) selected.add(letter);
    } else {
      selected
        ..clear()
        ..add(letter);
    }
    _notify();
  }

  /// Keep what is typed in memory at once and on this device shortly after.
  void setTyped(String text) {
    typed = text;
    final q = question;
    if (q != null) {
      drafts.remember(accountId(), 'practice', q.id, text);
      unawaited(_persistDraft(q.id, text));
    }
    _notify();
  }

  Future<void> _persistDraft(String questionId, String text) async {
    try {
      await drafts.persist(accountId(), 'practice', questionId, text);
      draftSaved = text.isNotEmpty;
    } on Exception {
      draftSaved = false; // still kept in memory for this session
    }
    _notify();
  }

  bool get canSubmit {
    final q = question;
    if (q == null || !_open) return false;
    return q.hasChoices ? selected.isNotEmpty : typed.trim().isNotEmpty;
  }

  Future<void> submit() async {
    final q = question;
    final s = session;
    if (q == null || s == null || !canSubmit) return;
    final Object response;
    if (q.hasChoices) {
      final letters = selected.toList()..sort();
      response = q.multi ? letters : letters.first;
    } else {
      response = typed.trim();
    }
    final seconds = _clock.elapsedMilliseconds / 1000.0;
    await _run(() async {
      stage = PracticeStage.submitting;
      _notify();
      // Repeating this call is safe: the server replays the first result for the same answer.
      result = await repo.answer(s.sessionId, q.id, response,
          seconds: seconds > 3600 ? null : seconds);
      stage = PracticeStage.answered;
      try {
        await drafts.clear(accountId(), 'practice', q.id);
      } on Exception {
        // The draft is only a convenience; the server has the answer.
      }
      draftSaved = false;
    }, retryWith: submit);
  }

  Future<void> next() async {
    // A second tap before the first reply would ask for (and could skip past) another question.
    if (stage == PracticeStage.loading || stage == PracticeStage.submitting) {
      return;
    }
    await _run(() async {
      stage = PracticeStage.loading;
      _notify();
      await _loadNext();
    });
  }

  /// Repeat the call that failed.
  Future<void> retry() async {
    final r = _retry;
    if (r != null) await _run(r);
  }

  void reset() {
    stage = PracticeStage.idle;
    session = null;
    question = null;
    result = null;
    summary = null;
    error = null;
    selected.clear();
    typed = '';
    _retry = null;
    _notify();
  }

  Future<void> _run(Future<void> Function() action,
      {Future<void> Function()? retryWith}) async {
    error = null;
    // A failed send is repeated from what is on screen now, so an answer changed after the failure is the one sent.
    _retry = retryWith ?? action;
    try {
      await action();
    } on ApiException catch (e) {
      error = e;
      // The question, the typed answer and any result stay in memory; the screen shows the error above them.
      stage = PracticeStage.failed;
    }
    _notify();
  }
}
