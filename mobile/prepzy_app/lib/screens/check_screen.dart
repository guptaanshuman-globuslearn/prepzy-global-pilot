import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../models/check.dart';
import '../repository.dart';
import '../state/app_state.dart';
import '../state/check_controller.dart';
import '../theme.dart';
import '../util/math_text.dart';
import '../widgets/common.dart';
import '../widgets/exam_picker.dart';
import '../widgets/handwriting_placeholder.dart';
import 'fix_line_screen.dart';
import 'fresh_question_screen.dart';

/// Check my working: typed lines only. The server decides the verdict and the line; this screen shows it.
class CheckScreen extends StatelessWidget {
  const CheckScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final c = context.watch<CheckController>();
    if (c.chosen == null) return _PickQuestion(controller: c);
    return _Workspace(controller: c);
  }
}

class _PickQuestion extends StatefulWidget {
  const _PickQuestion({required this.controller});

  final CheckController controller;

  @override
  State<_PickQuestion> createState() => _PickQuestionState();
}

class _PickQuestionState extends State<_PickQuestion> {
  final _search = TextEditingController();

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  void _run() {
    final cart = context.read<AppState>().selectedCartridge;
    widget.controller.loadBank(cart, query: _search.text);
  }

  @override
  Widget build(BuildContext context) {
    final c = widget.controller;
    final theme = Theme.of(context);
    return ReadableColumn(
      maxWidth: 720,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          const Heading('Check my working'),
          const SizedBox(height: 8),
          Text(
            'Choose a question, type your steps one per line, and Prepzy shows the first step that goes wrong.',
            style: theme.textTheme.bodyMedium,
          ),
          const SizedBox(height: 12),
          ExamPicker(
            onChanged: (cart) {
              _search.clear();
              widget.controller.loadBank(cart);
            },
          ),
          const SizedBox(height: 12),
          Row(
            children: [
              Expanded(
                child: TextField(
                  controller: _search,
                  textInputAction: TextInputAction.search,
                  onSubmitted: (_) => _run(),
                  decoration: const InputDecoration(
                    labelText: 'Search questions (optional)',
                  ),
                ),
              ),
              const SizedBox(width: 8),
              IconButton.filled(
                tooltip: 'Search',
                constraints:
                    const BoxConstraints(minWidth: kMinTarget, minHeight: kMinTarget),
                onPressed: _run,
                icon: const Icon(Icons.search),
              ),
            ],
          ),
          const SizedBox(height: 12),
          const HandwritingPlaceholder(),
          const SizedBox(height: 12),
          if (c.loadingBank) const LoadingBlock(label: 'Loading questions'),
          if (c.bankError != null)
            ErrorPanel(error: c.bankError!, onRetry: _run),
          if (!c.loadingBank && c.bankLoaded && c.bank.isEmpty && c.bankError == null)
            const Text('No questions found. Try a different search.'),
          for (final q in c.bank)
            Card(
              margin: const EdgeInsets.only(bottom: 8),
              child: InkWell(
                borderRadius: BorderRadius.circular(16),
                onTap: () => c.choose(q),
                child: ConstrainedBox(
                  constraints: const BoxConstraints(minHeight: kMinTarget),
                  child: Padding(
                    padding: const EdgeInsets.all(14),
                    child: Semantics(
                      button: true,
                      onTap: () => c.choose(q),
                      label: 'Choose this question: ${typesetPlain(q.text)}',
                      excludeSemantics: true,
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          if (q.contentArea.isNotEmpty)
                            Text(q.contentArea, style: theme.textTheme.labelMedium),
                          MathText(q.text),
                        ],
                      ),
                    ),
                  ),
                ),
              ),
            ),
        ],
      ),
    );
  }
}

class _Workspace extends StatefulWidget {
  const _Workspace({required this.controller});

  final CheckController controller;

  @override
  State<_Workspace> createState() => _WorkspaceState();
}

class _WorkspaceState extends State<_Workspace> {
  late final TextEditingController _text;

  @override
  void initState() {
    super.initState();
    // A different question always comes through the list, which rebuilds this state with that question's draft.
    _text = TextEditingController(text: widget.controller.working);
  }

  @override
  void dispose() {
    _text.dispose();
    super.dispose();
  }

  /// The fix loop is offered only for a bank question on an open exam (SAT Math, GRE Quant, GMAT Quant).
  bool _fixLoopOpen(CheckResult r, String? cartridge) {
    final cart = r.cartridge ?? cartridge;
    return cart != null &&
        context.read<AppState>().openCartridges.contains(cart) &&
        (r.questionId ?? '').isNotEmpty;
  }

  void _openFixLine(CheckResult r, String cartridge) {
    final api = context.read<Repository>();
    Navigator.of(context).push(MaterialPageRoute<void>(
      builder: (_) => FixLineScreen(
        api: api,
        openExams: context.read<AppState>().openCartridges,
        cartridge: r.cartridge ?? cartridge,
        questionId: r.questionId!,
        misconception: r.misconception,
      ),
    ));
  }

  void _openFresh(CheckResult r, String cartridge) {
    final api = context.read<Repository>();
    Navigator.of(context).push(MaterialPageRoute<void>(
      builder: (_) => FreshQuestionScreen(
        api: api,
        openExams: context.read<AppState>().openCartridges,
        cartridge: r.cartridge ?? cartridge,
        misconception: r.misconception,
      ),
    ));
  }

  @override
  Widget build(BuildContext context) {
    final c = widget.controller;
    final q = c.chosen!;
    final theme = Theme.of(context);
    final result = c.result;

    final primary = Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const Heading('Check my working'),
        const SizedBox(height: 8),
        TextButton.icon(
          onPressed: c.submitting ? null : c.backToList,
          icon: const Icon(Icons.arrow_back),
          label: const Text('Choose a different question'),
        ),
        const SizedBox(height: 8),
        MathText(q.text, style: theme.textTheme.titleMedium),
        const SizedBox(height: 8),
        for (final e in q.choices.entries)
          Padding(
            padding: const EdgeInsets.only(bottom: 4),
            child: MathText('${e.key}. ${e.value}'),
          ),
        const SizedBox(height: 16),
        TextField(
          key: const Key('check-working-field'),
          controller: _text,
          enabled: !c.submitting,
          minLines: 6,
          maxLines: 14,
          maxLength: 12000,
          keyboardType: TextInputType.multiline,
          textInputAction: TextInputAction.newline,
          autocorrect: false,
          enableSuggestions: false,
          onChanged: c.setWorking,
          decoration: const InputDecoration(
            labelText: 'Your working',
            alignLabelWithHint: true,
            helperText: 'One step per line. Finish with a line like "Answer: B".',
            helperMaxLines: 2,
          ),
        ),
        SavedOnDeviceNote(saved: c.draftSaved),
        const SizedBox(height: 12),
        const HandwritingPlaceholder(),
        const SizedBox(height: 12),
        if (c.error != null) ...[
          ErrorPanel(error: c.error!, onRetry: c.submit),
          const SizedBox(height: 12),
        ],
        FilledButton(
          key: const Key('check-submit'),
          onPressed: c.canSubmit ? c.submit : null,
          child: Text(c.submitting ? 'Checking...' : 'Check my working'),
        ),
      ],
    );

    final secondary = result == null
        ? Text(
            'The result appears here: whether your working is right and, if not, which line to look at.',
            style: theme.textTheme.bodyMedium,
          )
        : CheckResultView(
            result: result,
            onEdit: c.editWorking,
            onFixLine: _fixLoopOpen(result, c.cartridge)
                ? () => _openFixLine(result, c.cartridge!)
                : null,
            onFreshQuestion: _fixLoopOpen(result, c.cartridge)
                ? () => _openFresh(result, c.cartridge!)
                : null,
          );

    return TwoPane(
      primary: primary,
      secondary: secondary,
      secondaryFirstWhenNarrow: result != null,
    );
  }
}

/// Shows the server's verdict, the highlighted line and the explanation. Nothing here is computed on the phone.
class CheckResultView extends StatelessWidget {
  const CheckResultView({
    super.key,
    required this.result,
    this.onEdit,
    this.onFixLine,
    this.onFreshQuestion,
  });

  final CheckResult result;
  final VoidCallback? onEdit;

  /// Shown only when the server proved a line wrong (web: "Fix your step").
  final VoidCallback? onFixLine;

  /// Shown only for an incorrect check with a named mistake (web: "Beat this mistake").
  final VoidCallback? onFreshQuestion;

  static String statusLabel(String status) {
    switch (status) {
      case 'ok':
        return 'Checked';
      case 'wrong':
        return 'Wrong step';
      case 'look_again':
      case 'off_track':
        return 'Take another look';
      case 'after_error':
        return 'After the mistake';
      case 'answer':
        return 'Your answer';
      default:
        return 'Not checked';
    }
  }

  static String basisHeading(String basis) {
    switch (basis) {
      case 'proof':
        return 'This step is wrong';
      case 'known_trap':
        return 'This is where your working left the right path';
      default:
        return 'Take another look at this step';
    }
  }

  static String verdictTitle(CheckResult r) {
    switch (r.verdict) {
      case 'correct':
        return 'Your working is correct';
      case 'incorrect':
        return 'Your working has a mistake';
      case 'no_answer':
        return 'No final answer found';
      case 'confirm_reading':
        return 'Please check your lines';
      case 'needs_review':
        return 'I can\'t pin down the line';
      default:
        return 'Result';
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final r = result;
    final wrong = r.firstWrongStep;
    final explanation = r.explanation;

    return Semantics(
      liveRegion: true,
      container: true,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            verdictTitle(r),
            key: const Key('check-verdict'),
            style: theme.textTheme.titleLarge,
          ),
          if (r.headline.isNotEmpty) ...[
            const SizedBox(height: 4),
            MathText(r.headline),
          ],
          if (r.abstained) ...[
            const SizedBox(height: 12),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(12),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Prepzy cannot say for sure which step, if any, goes wrong, so it is not guessing.',
                      style: theme.textTheme.bodyMedium,
                    ),
                    const SizedBox(height: 8),
                    Text('What you can do next', style: theme.textTheme.titleSmall),
                    const SizedBox(height: 4),
                    const Text('- Write each step on its own line, as an equation.'),
                    const Text('- Put your final answer on the last line, like "Answer: B".'),
                    const Text('- Try the same question again, or practise this skill in Practice.'),
                  ],
                ),
              ),
            ),
          ],
          if (r.verdict == 'no_answer') ...[
            const SizedBox(height: 8),
            const Text('Add a last line with your answer, for example "Answer: B", then check again.'),
          ],
          if (r.lines.isNotEmpty) ...[
            const SizedBox(height: 16),
            Text('Your lines', style: theme.textTheme.titleSmall),
            const SizedBox(height: 4),
            for (final line in r.lines)
              _LineRow(
                line: line,
                highlighted: line.status == 'wrong' ||
                    (wrong != null && line.index == wrong.lineNumber - 1),
              ),
          ],
          if (wrong != null) ...[
            const SizedBox(height: 16),
            Text(
              '${basisHeading(wrong.basis)} (line ${wrong.lineNumber})',
              style: theme.textTheme.titleSmall,
            ),
            if (wrong.reason.isNotEmpty) MathText(wrong.reason),
            if ((wrong.evidence ?? '').isNotEmpty) ...[
              const SizedBox(height: 4),
              MathText(wrong.evidence!),
            ],
            if ((wrong.hint ?? '').isNotEmpty) ...[
              const SizedBox(height: 4),
              MathText('Hint: ${wrong.hint!}'),
            ],
          ],
          if (explanation != null && !explanation.isEmpty) ...[
            const SizedBox(height: 16),
            if ((explanation.whatWentWrong ?? '').isNotEmpty)
              MathText(explanation.whatWentWrong!),
            if ((explanation.correctedStep ?? '').isNotEmpty)
              MathText('Corrected step: ${explanation.correctedStep!}'),
            if ((explanation.correctAnswer ?? '').isNotEmpty)
              MathText('Correct answer: ${explanation.correctAnswer!}'),
            if (explanation.fullSolution.isNotEmpty) ...[
              const SizedBox(height: 8),
              Text('Worked solution', style: theme.textTheme.titleSmall),
              for (var i = 0; i < explanation.fullSolution.length; i++)
                MathText('${i + 1}. ${explanation.fullSolution[i]}'),
            ],
            if ((explanation.fasterMethod ?? '').isNotEmpty) ...[
              const SizedBox(height: 8),
              MathText('Faster way: ${explanation.fasterMethod!}'),
            ],
          ],
          for (final n in r.notes) ...[
            const SizedBox(height: 8),
            MathText(n),
          ],
          for (final n in r.coaching) ...[
            const SizedBox(height: 8),
            MathText(n),
          ],
          if (r.aiPaused != null) ...[
            const SizedBox(height: 8),
            const Text('Some extra help is paused right now. Your working was still checked.'),
          ],
          if (onFixLine != null && r.hasProvenWrongLine) ...[
            const SizedBox(height: 16),
            FilledButton(
              key: const Key('check-fix-line'),
              onPressed: onFixLine,
              child: const Text('Fix this line'),
            ),
          ],
          if (onFreshQuestion != null &&
              r.verdict == 'incorrect' &&
              (r.misconception ?? '').isNotEmpty) ...[
            const SizedBox(height: 8),
            OutlinedButton(
              key: const Key('check-fresh-question'),
              onPressed: onFreshQuestion,
              child: const Text('Beat this mistake: a fresh question'),
            ),
          ],
          if (onEdit != null) ...[
            const SizedBox(height: 16),
            OutlinedButton(
              onPressed: onEdit,
              child: const Text('Edit my working'),
            ),
          ],
        ],
      ),
    );
  }
}

class _LineRow extends StatelessWidget {
  const _LineRow({required this.line, required this.highlighted});

  final CheckedLine line;
  final bool highlighted;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final label = CheckResultView.statusLabel(line.status);
    final number = line.index + 1;
    final text = mathText(line.text);
    return Semantics(
      container: true,
      label: 'Line $number: $text. $label${highlighted ? '. This is the line to look at' : ''}',
      excludeSemantics: true,
      child: Container(
        margin: const EdgeInsets.only(bottom: 6),
        padding: const EdgeInsets.all(10),
        decoration: BoxDecoration(
          color: highlighted ? Brand.highlight : null,
          borderRadius: BorderRadius.circular(8),
          border: Border.all(
            color: highlighted ? Brand.ink : theme.colorScheme.outlineVariant,
            width: highlighted ? 2 : 1,
          ),
        ),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            SizedBox(
              width: 28,
              child: Text('$number.',
                  style: TextStyle(
                      color: highlighted ? Brand.ink : theme.colorScheme.onSurface,
                      fontWeight: FontWeight.w700)),
            ),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(text,
                      style: TextStyle(
                          color: highlighted ? Brand.ink : theme.colorScheme.onSurface)),
                  Text(label,
                      style: theme.textTheme.bodySmall?.copyWith(
                          color: highlighted ? Brand.ink : null,
                          fontWeight: FontWeight.w600)),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
