import 'package:flutter/material.dart';

import '../api/api_exception.dart';
import '../api/fix_api.dart';
import '../models/fix.dart';
import '../models/mistake.dart';
import '../theme.dart';
import '../widgets/common.dart';
import 'fresh_question_screen.dart';

/// Finds the mistake record a checked question opened (web: beatMistake / viewFix). Prefers the record whose
/// repair line comes from this very question, then the same named mistake. Null when none is on the list yet.
Mistake? pickMistake(List<Mistake> list,
    {String? questionId, String? misconception, bool needRepair = false}) {
  if (questionId != null) {
    for (final m in list) {
      if (m.repair != null && m.repair!.itemId == questionId) return m;
    }
  }
  if (misconception != null && misconception.isNotEmpty) {
    for (final m in list) {
      if (m.misconception != misconception) continue;
      if (needRepair && m.repair == null) continue;
      return m;
    }
  }
  return null;
}

/// An error box that offers exactly one retry. After a second failure it says so calmly; what was typed is kept.
class OneRetryError extends StatelessWidget {
  const OneRetryError({
    super.key,
    required this.error,
    required this.retried,
    required this.onRetry,
  });

  final ApiException error;
  final bool retried;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        ErrorPanel(error: error, onRetry: retried ? null : onRetry),
        if (retried) ...[
          const SizedBox(height: 8),
          const Text(
            'It still did not work. Nothing is lost: what you typed is kept here. Try again in a little while.',
            key: Key('fix-retry-spent'),
          ),
        ],
      ],
    );
  }
}

/// "Fix this line": after a check proved a line wrong, the student rewrites the working from that line. The server
/// runs the same checker and its reply is all this screen shows. A repair never counts towards mastery.
class FixLineScreen extends StatefulWidget {
  const FixLineScreen({
    super.key,
    required this.api,
    required this.openExams,
    required this.cartridge,
    required this.questionId,
    this.misconception,
  });

  final FixApi api;

  /// The sections open right now, from the server's platform info (AppState.openCartridges): coming-soon and
  /// switched-off exams are not in it.
  final Set<String> openExams;
  final String cartridge;
  final String questionId;
  final String? misconception;

  @override
  State<FixLineScreen> createState() => _FixLineScreenState();
}

class _FixLineScreenState extends State<FixLineScreen> {
  final _text = TextEditingController();

  bool _loading = true;
  ApiException? _loadError;
  bool _loadRetried = false;
  Mistake? _mistake;

  bool _submitting = false;
  ApiException? _submitError;
  bool _submitRetried = false;
  String? _note;
  RepairOutcome? _outcome;

  bool get _open => widget.openExams.contains(widget.cartridge);

  @override
  void initState() {
    super.initState();
    if (_open) {
      _load();
    } else {
      _loading = false;
    }
  }

  @override
  void dispose() {
    _text.dispose();
    super.dispose();
  }

  Future<void> _load({bool retry = false}) async {
    setState(() {
      _loading = true;
      _loadError = null;
      if (retry) _loadRetried = true;
    });
    try {
      final list = await widget.api.mistakes(widget.cartridge);
      if (!mounted) return;
      setState(() {
        _mistake = pickMistake(list,
            questionId: widget.questionId, misconception: widget.misconception);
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

  Future<void> _submit({bool retry = false}) async {
    final m = _mistake;
    if (m == null || _submitting) return;
    final working = _text.text.trim();
    if (working.isEmpty) {
      setState(() => _note = 'Write the corrected step first.');
      return;
    }
    setState(() {
      _note = null;
      _submitting = true;
      _submitError = null;
      _submitRetried = retry;
      _outcome = null;
    });
    try {
      final out = await widget.api.repairLine(m.id, working);
      if (!mounted) return;
      setState(() {
        _outcome = out;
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

  void _freshQuestion() {
    final m = _mistake;
    if (m == null) return;
    Navigator.of(context).pushReplacement(MaterialPageRoute<void>(
      builder: (_) => FreshQuestionScreen(
        api: widget.api,
        openExams: widget.openExams,
        cartridge: widget.cartridge,
        mistakeId: m.id,
      ),
    ));
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Fix this line')),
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

  List<Widget> _body(BuildContext context) {
    final theme = Theme.of(context);
    if (!_open) {
      return const [
        Text(
          'Fixing a line is open for SAT Math, GRE Quant and GMAT Quant. This section is coming soon.',
          key: Key('fix-not-open'),
        ),
      ];
    }
    if (_loading) return const [LoadingBlock(label: 'Finding your line')];
    if (_loadError != null) {
      return [
        OneRetryError(
            error: _loadError!,
            retried: _loadRetried,
            onRetry: () => _load(retry: true)),
      ];
    }
    final m = _mistake;
    if (m == null) {
      return [
        Text('Nothing to fix here yet', style: theme.textTheme.titleMedium),
        const SizedBox(height: 8),
        const Text(
          'This mistake is not on your list yet. It can take a moment after a check. '
          'You can come back to it from My mistakes.',
          key: Key('fix-no-record'),
        ),
      ];
    }
    final rp = m.repair;
    final head = <Widget>[
      if (m.skillName.isNotEmpty)
        Text(m.skillName, style: theme.textTheme.labelMedium),
      Heading(m.name),
      const SizedBox(height: 12),
    ];
    if (rp == null) {
      return [
        ...head,
        const Text(
          'There is no step to rewrite for this mistake right now. Try a fresh question instead.',
          key: Key('fix-nothing-to-repair'),
        ),
        const SizedBox(height: 16),
        FilledButton(
          key: const Key('fix-fresh'),
          onPressed: _freshQuestion,
          child: const Text('Try a fresh question'),
        ),
      ];
    }
    final out = _outcome;
    return [
      ...head,
      Text('Fix your step', style: theme.textTheme.titleSmall),
      if (rp.prompt.isNotEmpty) ...[
        const SizedBox(height: 4),
        Text(rp.prompt),
      ],
      if (rp.before.isNotEmpty) ...[
        const SizedBox(height: 12),
        Text('Your working so far (kept as it is):',
            style: theme.textTheme.bodySmall),
        for (final l in rp.before) MathText(l),
      ],
      const SizedBox(height: 12),
      Text('Where it first goes wrong, line ${rp.line}:',
          style: theme.textTheme.bodySmall),
      const SizedBox(height: 4),
      Semantics(
        label: 'Line ${rp.line}, the first wrong line',
        child: Container(
          key: const Key('fix-wrong-line'),
          padding: const EdgeInsets.all(10),
          decoration: BoxDecoration(
            color: Brand.highlight,
            borderRadius: BorderRadius.circular(8),
            border: Border.all(color: Brand.ink, width: 2),
          ),
          child: MathText(rp.text, style: const TextStyle(color: Brand.ink)),
        ),
      ),
      const SizedBox(height: 16),
      TextField(
        key: const Key('fix-working-field'),
        controller: _text,
        enabled: !_submitting,
        minLines: 3,
        maxLines: 10,
        maxLength: 4000,
        keyboardType: TextInputType.multiline,
        autocorrect: false,
        enableSuggestions: false,
        onChanged: (_) {
          if (_note != null) setState(() => _note = null);
        },
        decoration: InputDecoration(
          labelText: 'Your working from line ${rp.line} on',
          alignLabelWithHint: true,
          helperText: 'One step per line.',
        ),
      ),
      if (_note != null) Text(_note!, key: const Key('fix-note')),
      const SizedBox(height: 8),
      if (_submitError != null) ...[
        OneRetryError(
            error: _submitError!,
            retried: _submitRetried,
            onRetry: () => _submit(retry: true)),
        const SizedBox(height: 12),
      ],
      FilledButton(
        key: const Key('fix-submit'),
        // once the server says the line is fixed there is nothing left to repair (a resubmit would be refused)
        onPressed: (_submitting || (out?.repaired ?? false)) ? null : _submit,
        child: Text(_submitting ? 'Checking...' : 'Check my fix'),
      ),
      const SizedBox(height: 8),
      OutlinedButton(
        key: const Key('fix-skip'),
        onPressed: _submitting ? null : _freshQuestion,
        child: const Text('Skip to a fresh question'),
      ),
      if (out != null) ...[
        const SizedBox(height: 16),
        _RepairVerdict(outcome: out, onFresh: _freshQuestion),
      ],
    ];
  }
}

class _RepairVerdict extends StatelessWidget {
  const _RepairVerdict({required this.outcome, required this.onFresh});

  final RepairOutcome outcome;
  final VoidCallback onFresh;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final title = outcome.repaired
        ? 'Fixed.'
        : outcome.stillWrong
            ? 'Not yet.'
            : 'Not checked.';
    return Semantics(
      liveRegion: true,
      container: true,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(title,
              key: const Key('fix-verdict'), style: theme.textTheme.titleLarge),
          if (outcome.message.isNotEmpty) MathText(outcome.message),
          if (outcome.repaired) ...[
            const SizedBox(height: 4),
            const Text(
                'Good repair. Now a fresh question on your own shows whether it sticks.'),
            const SizedBox(height: 12),
            FilledButton(
              key: const Key('fix-next'),
              onPressed: onFresh,
              child: const Text('Try a fresh question'),
            ),
          ],
        ],
      ),
    );
  }
}
