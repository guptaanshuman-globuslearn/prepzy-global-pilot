import 'package:flutter/material.dart';

import '../api/api_exception.dart';
import '../api/fix_api.dart';
import '../models/fix.dart';
import '../models/mistake.dart';
import '../models/practice.dart';
import '../widgets/common.dart';
import 'fix_line_screen.dart';

/// "Fresh question" (the web's "Beat this mistake"): a new question that sets the same trap as the named mistake.
/// The server serves it, marks it and moves the mistake along its ladder; this screen only shows what it says.
class FreshQuestionScreen extends StatefulWidget {
  const FreshQuestionScreen({
    super.key,
    required this.api,
    required this.openExams,
    required this.cartridge,
    this.mistakeId,
    this.misconception,
  });

  final FixApi api;

  /// The sections open right now, from the server's platform info (AppState.openCartridges): coming-soon and
  /// switched-off exams are not in it.
  final Set<String> openExams;
  final String cartridge;

  /// The mistake record, when known. Otherwise it is looked up by [misconception] on the student's list.
  final String? mistakeId;
  final String? misconception;

  @override
  State<FreshQuestionScreen> createState() => _FreshQuestionScreenState();
}

class _FreshQuestionScreenState extends State<FreshQuestionScreen> {
  final _typed = TextEditingController();
  final _working = TextEditingController();

  String? _mid;
  bool _loading = true;
  ApiException? _loadError;
  bool _loadRetried = false;
  FixNext? _next;
  bool _noRecord = false;

  final Set<String> _picked = <String>{};
  String? _note;
  bool _submitting = false;
  ApiException? _submitError;
  bool _submitRetried = false;
  FixAnswer? _answer;

  bool get _open => widget.openExams.contains(widget.cartridge);

  @override
  void initState() {
    super.initState();
    _mid = widget.mistakeId;
    if (_open) {
      _load();
    } else {
      _loading = false;
    }
  }

  @override
  void dispose() {
    _typed.dispose();
    _working.dispose();
    super.dispose();
  }

  Future<void> _load({bool retry = false}) async {
    setState(() {
      _loading = true;
      _loadError = null;
      _loadRetried = retry;
      _noRecord = false;
    });
    try {
      if (_mid == null) {
        final list = await widget.api.mistakes(widget.cartridge);
        final m = _pickForFresh(list);
        if (m == null) {
          if (!mounted) return;
          setState(() {
            _noRecord = true;
            _loading = false;
          });
          return;
        }
        _mid = m.id;
      }
      final next = await widget.api.fixNext(_mid!);
      if (!mounted) return;
      setState(() {
        _next = next;
        _answer = null;
        _picked.clear();
        _typed.clear();
        _working.clear();
        _note = null;
        _submitError = null;
        _loading = false;
      });
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _loadError = e;
        _loading = false;
      });
    }
  }

  /// web beatMistake: the record for this named mistake with a question to do.
  Mistake? _pickForFresh(List<Mistake> list) {
    const doable = <String>{'twin', 'review', 'transfer'};
    for (final m in list) {
      if (m.misconception == widget.misconception &&
          doable.contains(m.nextStepAction)) {
        return m;
      }
    }
    return pickMistake(list, misconception: widget.misconception);
  }

  Object? _response(Question q) {
    if (q.hasChoices) {
      if (_picked.isEmpty) return null;
      if (q.multi) return (_picked.toList()..sort());
      return _picked.first;
    }
    final t = _typed.text.trim();
    return t.isEmpty ? null : t;
  }

  Future<void> _submit({bool retry = false}) async {
    final next = _next;
    final q = next?.item;
    if (next == null || q == null || _submitting || _mid == null) return;
    final resp = _response(q);
    if (resp == null) {
      setState(() => _note = 'Choose or type an answer first.');
      return;
    }
    if (next.showWorking && _working.text.trim().isEmpty) {
      setState(() => _note = 'Write your working first, one step per line.');
      return;
    }
    setState(() {
      _note = null;
      _submitting = true;
      _submitError = null;
      _submitRetried = retry;
    });
    try {
      final a = await widget.api.fixAnswer(_mid!, q.id, resp,
          working: next.showWorking ? _working.text : null);
      if (!mounted) return;
      setState(() {
        _answer = a;
        _submitting = false;
      });
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _submitError = e;
        _submitting = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Fresh question')),
      body: SafeArea(
        child: ReadableColumn(
          maxWidth: 720,
          child: ListView(
            padding: const EdgeInsets.all(16),
            children: _body(context),
          ),
        ),
      ),
    );
  }

  static String _stepName(String action) {
    switch (action) {
      case 'review':
        return 'Delayed review';
      case 'transfer':
        return 'Transfer check: a different kind of question on the same skill';
      default:
        return 'Fresh question';
    }
  }

  List<Widget> _body(BuildContext context) {
    final theme = Theme.of(context);
    if (!_open) {
      return const [
        Text(
          'Fresh questions are open for SAT Math, GRE Quant and GMAT Quant. This section is coming soon.',
          key: Key('fresh-not-open'),
        ),
      ];
    }
    if (_loading) {
      return const [LoadingBlock(label: 'Finding a fresh question')];
    }
    if (_loadError != null) {
      return [
        OneRetryError(
            error: _loadError!,
            retried: _loadRetried,
            onRetry: () => _load(retry: true)),
      ];
    }
    if (_noRecord) {
      return const [
        Text(
          'There is no fresh question for this mistake yet. It can take a moment after a check; '
          'you can come back to it from My mistakes.',
          key: Key('fresh-no-record'),
        ),
      ];
    }
    final next = _next!;
    final m = next.mistake;
    final q = next.item;
    final head = <Widget>[
      if (m.skillName.isNotEmpty)
        Text(m.skillName, style: theme.textTheme.labelMedium),
      Heading(m.name),
      const SizedBox(height: 12),
    ];
    if (q == null) {
      return [
        ...head,
        Text(
          next.unavailable ?? m.nextStepLabel,
          key: const Key('fresh-unavailable'),
        ),
        const SizedBox(height: 16),
        OutlinedButton(
          onPressed: () => Navigator.of(context).maybePop(),
          child: const Text('Back'),
        ),
      ];
    }
    final a = _answer;
    final locked = _submitting || a != null;
    return [
      ...head,
      if ((next.keyIdea ?? '').isNotEmpty && m.nextStepAction == 'twin') ...[
        Text('The key idea', style: theme.textTheme.titleSmall),
        Text(next.keyIdea!),
        const SizedBox(height: 12),
      ],
      Text(_stepName(m.nextStepAction), style: theme.textTheme.bodySmall),
      const SizedBox(height: 4),
      MathText(q.text, style: theme.textTheme.titleMedium),
      const SizedBox(height: 12),
      if (q.hasChoices)
        for (final e in q.choices.entries)
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: ChoiceButton(
              letter: e.key,
              text: e.value,
              multi: q.multi,
              selected: _picked.contains(e.key),
              onTap: locked
                  ? null
                  : () => setState(() {
                        _note = null;
                        if (q.multi) {
                          if (!_picked.remove(e.key)) _picked.add(e.key);
                        } else {
                          _picked
                            ..clear()
                            ..add(e.key);
                        }
                      }),
            ),
          )
      else
        TextField(
          key: const Key('fresh-typed-answer'),
          controller: _typed,
          enabled: !locked,
          maxLength: 40,
          autocorrect: false,
          decoration: InputDecoration(
            labelText: 'Your answer',
            helperText: q.responseHint,
          ),
        ),
      if (next.showWorking) ...[
        const SizedBox(height: 8),
        TextField(
          key: const Key('fresh-working'),
          controller: _working,
          enabled: !locked,
          minLines: 3,
          maxLines: 10,
          maxLength: 4000,
          keyboardType: TextInputType.multiline,
          autocorrect: false,
          enableSuggestions: false,
          decoration: const InputDecoration(
            labelText: 'Show your working',
            helperText: 'One step per line. Prepzy checks each step.',
            alignLabelWithHint: true,
          ),
        ),
      ],
      if (_note != null) Text(_note!, key: const Key('fresh-note')),
      const SizedBox(height: 8),
      if (_submitError != null) ...[
        OneRetryError(
            error: _submitError!,
            retried: _submitRetried,
            onRetry: () => _submit(retry: true)),
        const SizedBox(height: 12),
      ],
      if (a == null)
        FilledButton(
          key: const Key('fresh-submit'),
          onPressed: _submitting ? null : _submit,
          child: Text(_submitting ? 'Checking...' : 'Check answer'),
        )
      else
        _AnswerView(
          answer: a,
          onAgain: () => _load(),
          onDone: () => Navigator.of(context).maybePop(),
        ),
    ];
  }
}

class _AnswerView extends StatelessWidget {
  const _AnswerView(
      {required this.answer, required this.onAgain, required this.onDone});

  final FixAnswer answer;
  final VoidCallback onAgain;
  final VoidCallback onDone;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final a = answer;
    final m = a.mistake;
    final Widget action;
    if (m.state == 'mastered') {
      action = FilledButton(
          onPressed: onDone,
          child: const Text('Mastered. Back to my mistakes'));
    } else if (m.nextStepAction == 'wait' ||
        m.nextStepAction == 'none' ||
        m.nextStepAction.isEmpty) {
      action = FilledButton(
          onPressed: onDone,
          child: Text(m.nextStepLabel.isEmpty
              ? 'Done for now'
              : 'Done for now: ${m.nextStepLabel}'));
    } else {
      action = FilledButton(
          key: const Key('fresh-again'),
          onPressed: onAgain,
          child: Text(m.nextStepLabel));
    }
    return Semantics(
      liveRegion: true,
      container: true,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(a.title,
              key: const Key('fresh-verdict'),
              style: theme.textTheme.titleLarge),
          if ((a.message ?? '').isNotEmpty) Text(a.message!),
          if (!a.correct) ...[
            if ((a.correctAnswer ?? '').isNotEmpty)
              MathText('Answer: ${a.correctAnswer!}.'),
            if ((a.why ?? '').isNotEmpty) MathText(a.why!),
            if ((a.correctedStep ?? '').isNotEmpty)
              MathText('Instead: ${a.correctedStep!}'),
          ],
          if (a.solution.isNotEmpty)
            ExpansionTile(
              tilePadding: EdgeInsets.zero,
              title: const Text('Full solution'),
              children: [
                for (var i = 0; i < a.solution.length; i++)
                  Align(
                      alignment: Alignment.centerLeft,
                      child: MathText('${i + 1}. ${a.solution[i]}')),
              ],
            ),
          const SizedBox(height: 8),
          Text('${m.stateLabel}. ${m.nextStepLabel}',
              style: theme.textTheme.bodySmall),
          const SizedBox(height: 12),
          action,
        ],
      ),
    );
  }
}
