import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../models/practice.dart';
import '../state/app_state.dart';
import '../state/practice_controller.dart';
import '../widgets/common.dart';
import '../widgets/exam_picker.dart';
import '../widgets/figure_card.dart';

/// Practice: one question at a time. The answer goes to the server, which marks it; this screen shows the
/// server's verdict and explanation and never decides correctness itself.
class PracticeScreen extends StatelessWidget {
  const PracticeScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final c = context.watch<PracticeController>();
    final app = context.watch<AppState>();

    switch (c.stage) {
      case PracticeStage.idle:
        return _Start(app: app, controller: c);
      case PracticeStage.loading:
        if (c.question == null) {
          return const LoadingBlock(label: 'Getting your question');
        }
        return _Working(controller: c);
      case PracticeStage.finished:
        return _Finished(app: app, controller: c);
      case PracticeStage.failed:
        if (c.question == null && c.session == null) {
          return ReadableColumn(
            child: ListView(
              padding: const EdgeInsets.all(16),
              children: [
                ErrorPanel(error: c.error!, onRetry: c.retry),
                const SizedBox(height: 12),
                OutlinedButton(
                  onPressed: c.reset,
                  child: const Text('Back'),
                ),
              ],
            ),
          );
        }
        if (c.question == null) {
          return ReadableColumn(
            child: ListView(
              padding: const EdgeInsets.all(16),
              children: [
                ErrorPanel(error: c.error!, onRetry: c.retry),
                const SizedBox(height: 12),
                OutlinedButton(
                  onPressed: c.reset,
                  child: const Text('Back to practice'),
                ),
              ],
            ),
          );
        }
        return _Working(controller: c);
      case PracticeStage.question:
      case PracticeStage.submitting:
      case PracticeStage.answered:
        return _Working(controller: c);
    }
  }
}

class _Start extends StatelessWidget {
  const _Start({required this.app, required this.controller});

  final AppState app;
  final PracticeController controller;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return ReadableColumn(
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          const Heading('Practice'),
          const SizedBox(height: 12),
          const ExamPicker(),
          const SizedBox(height: 16),
          Text(
            'A set of questions picked for you. You get the result and the worked solution after each answer.',
            style: theme.textTheme.bodyMedium,
          ),
          const SizedBox(height: 16),
          FilledButton(
            key: const Key('practice-start'),
            onPressed: app.platform.open.isEmpty
                ? null
                : () => controller.start(app.selectedCartridge),
            child: Text('Start ${app.selectedSection.name}'),
          ),
        ],
      ),
    );
  }
}

class _Working extends StatelessWidget {
  const _Working({required this.controller});

  final PracticeController controller;

  @override
  Widget build(BuildContext context) {
    final c = controller;
    final q = c.question!;
    final result = c.result;
    final busy = c.stage == PracticeStage.submitting ||
        c.stage == PracticeStage.loading;
    final answered = result != null;

    final primary = Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (c.stage == PracticeStage.failed && c.error != null) ...[
          ErrorPanel(error: c.error!, onRetry: c.retry),
          const SizedBox(height: 8),
          // Without this a free-plan student who hits the daily limit (402) has no way out of the set.
          OutlinedButton(
            key: const Key('practice-leave'),
            onPressed: c.reset,
            child: const Text('Stop for now (you can continue this set later)'),
          ),
          const SizedBox(height: 12),
        ],
        _QuestionCard(
          question: q,
          controller: c,
          locked: answered || busy,
        ),
        const SizedBox(height: 16),
        if (!answered)
          FilledButton(
            key: const Key('practice-submit'),
            onPressed: (c.canSubmit && !busy) ? c.submit : null,
            child: Text(c.stage == PracticeStage.submitting
                ? 'Sending...'
                : 'Submit answer'),
          ),
      ],
    );

    final secondary = result != null
        ? _Feedback(controller: c, result: result)
        : Semantics(
            container: true,
            child: Text(
              'Your result and the worked solution appear here after you answer.',
              style: Theme.of(context).textTheme.bodyMedium,
            ),
          );

    return TwoPane(
      primary: primary,
      secondary: secondary,
      secondaryFirstWhenNarrow: answered,
    );
  }
}

class _QuestionCard extends StatelessWidget {
  const _QuestionCard({
    required this.question,
    required this.controller,
    required this.locked,
  });

  final Question question;
  final PracticeController controller;
  final bool locked;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final position = question.position;
    final total = question.total;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (position != null && total != null)
          Semantics(
            header: true,
            child: Text('Question $position of $total',
                style: theme.textTheme.titleMedium),
          ),
        const SizedBox(height: 8),
        if (question.figure != null) ...[
          FigureCard(question.figure!),
          const SizedBox(height: 12),
        ],
        MathText(question.text, style: theme.textTheme.titleMedium),
        const SizedBox(height: 16),
        if (question.hasChoices)
          for (final entry in question.choices.entries) ...[
            ChoiceButton(
              letter: entry.key,
              text: entry.value,
              multi: question.multi,
              selected: controller.selected.contains(entry.key),
              onTap: locked ? null : () => controller.toggleChoice(entry.key),
            ),
            const SizedBox(height: 8),
          ]
        else
          _AnswerField(
            key: ValueKey<String>('answer-${question.id}'),
            controller: controller,
            hint: question.responseHint,
            enabled: !locked,
          ),
        if (question.hasChoices && question.multi)
          Text('Choose all that apply.', style: theme.textTheme.bodySmall),
      ],
    );
  }
}

class _AnswerField extends StatefulWidget {
  const _AnswerField({
    super.key,
    required this.controller,
    required this.enabled,
    this.hint,
  });

  final PracticeController controller;
  final bool enabled;
  final String? hint;

  @override
  State<_AnswerField> createState() => _AnswerFieldState();
}

class _AnswerFieldState extends State<_AnswerField> {
  late final TextEditingController _text;

  @override
  void initState() {
    super.initState();
    _text = TextEditingController(text: widget.controller.typed);
  }

  @override
  void dispose() {
    _text.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        TextField(
          key: const Key('practice-answer-field'),
          controller: _text,
          enabled: widget.enabled,
          maxLength: 40,
          keyboardType: TextInputType.text,
          autocorrect: false,
          enableSuggestions: false,
          onChanged: widget.controller.setTyped,
          decoration: InputDecoration(
            labelText: 'Your answer',
            helperText: widget.hint ?? 'A number or a fraction, for example 3/4.',
          ),
        ),
        SavedOnDeviceNote(saved: widget.controller.draftSaved),
      ],
    );
  }
}

class _Feedback extends StatelessWidget {
  const _Feedback({required this.controller, required this.result});

  final PracticeController controller;
  final AnswerResult result;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final dark = theme.brightness == Brightness.dark;
    final good = result.correct;
    final colour = good
        ? (dark ? const Color(0xFF8AD7A4) : const Color(0xFF1F6B3A))
        : theme.colorScheme.error;
    final c = controller;
    final last = result.finished;

    return Semantics(
      liveRegion: true,
      container: true,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Icon(good ? Icons.check_circle : Icons.cancel, color: colour),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  good ? 'Correct' : 'Not correct',
                  key: const Key('practice-verdict'),
                  style: theme.textTheme.titleLarge?.copyWith(color: colour),
                ),
              ),
            ],
          ),
          const SizedBox(height: 8),
          Text('Your answer: ${result.response}',
              style: theme.textTheme.bodyLarge),
          if (!good && result.correctAnswer.isNotEmpty)
            MathText('The correct answer is ${result.correctAnswer}.'),
          if ((result.why ?? '').isNotEmpty) ...[
            const SizedBox(height: 8),
            MathText(result.why!),
          ],
          if ((result.correctedStep ?? '').isNotEmpty) ...[
            const SizedBox(height: 8),
            MathText('Fix: ${result.correctedStep!}'),
          ],
          if (result.solution.isNotEmpty) ...[
            const SizedBox(height: 12),
            Text('Worked solution', style: theme.textTheme.titleSmall),
            const SizedBox(height: 4),
            for (var i = 0; i < result.solution.length; i++)
              Padding(
                padding: const EdgeInsets.only(bottom: 4),
                child: MathText('${i + 1}. ${result.solution[i]}'),
              ),
          ],
          if ((result.fasterMethod ?? '').isNotEmpty) ...[
            const SizedBox(height: 8),
            MathText('Faster way: ${result.fasterMethod!}'),
          ],
          if ((result.paceNote ?? '').isNotEmpty) ...[
            const SizedBox(height: 8),
            Text(result.paceNote!),
          ],
          if (result.learning != null) ...[
            const SizedBox(height: 12),
            Card(
              color: theme.colorScheme.tertiaryContainer,
              child: Padding(
                padding: const EdgeInsets.all(12),
                child: Text(
                  'Added to My mistakes: ${result.learning!.name}'
                  '${result.learning!.nextStepLabel.isEmpty ? '' : '. Next: ${result.learning!.nextStepLabel}'}',
                  style: const TextStyle(color: Color(0xFF1F1E1B)),
                ),
              ),
            ),
          ],
          const SizedBox(height: 16),
          FilledButton(
            key: const Key('practice-next'),
            onPressed: c.stage == PracticeStage.loading ? null : c.next,
            child: Text(last ? 'See my summary' : 'Next question'),
          ),
        ],
      ),
    );
  }
}

class _Finished extends StatelessWidget {
  const _Finished({required this.app, required this.controller});

  final AppState app;
  final PracticeController controller;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final s = controller.summary;
    return ReadableColumn(
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          const Heading('Set finished'),
          const SizedBox(height: 12),
          if (s != null)
            Text(
              'You answered ${s.answered} and got ${s.correct} right.',
              style: theme.textTheme.titleMedium,
            ),
          if (s != null && s.mistakeNames.isNotEmpty) ...[
            const SizedBox(height: 12),
            Text('To work on', style: theme.textTheme.titleSmall),
            for (final n in s.mistakeNames.toSet())
              Padding(
                padding: const EdgeInsets.only(top: 4),
                child: Text('- $n'),
              ),
          ],
          const SizedBox(height: 16),
          FilledButton(
            onPressed: () => controller.start(app.selectedCartridge),
            child: const Text('Start another set'),
          ),
          const SizedBox(height: 8),
          OutlinedButton(
            onPressed: controller.reset,
            child: const Text('Back to practice'),
          ),
        ],
      ),
    );
  }
}
