import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../models/mistake.dart';
import '../state/app_state.dart';
import '../state/mistakes_controller.dart';
import '../theme.dart';
import '../widgets/common.dart';
import '../widgets/exam_picker.dart';

/// My mistakes: the patterns the server found in your answers and where each one stands. Read only.
class MistakesScreen extends StatelessWidget {
  const MistakesScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final c = context.watch<MistakesController>();
    final app = context.watch<AppState>();
    final theme = Theme.of(context);

    final header = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Heading('My mistakes'),
        const SizedBox(height: 8),
        ExamPicker(onChanged: (cart) => c.load(cart)),
        const SizedBox(height: 12),
      ],
    );

    Widget list;
    if (c.loading && !c.loaded) {
      list = const LoadingBlock(label: 'Loading your mistakes');
    } else if (c.error != null) {
      list = ErrorPanel(
        error: c.error!,
        onRetry: () => c.load(app.selectedCartridge),
      );
    } else if (c.items.isEmpty) {
      list = Text(
        'No mistakes found yet for ${app.selectedSection.name}. Practise a few questions and any pattern the server spots will show up here.',
        style: theme.textTheme.bodyMedium,
      );
    } else {
      list = const SizedBox.shrink();
    }

    return LayoutBuilder(builder: (context, constraints) {
      final wide = constraints.maxWidth >= 840;
      final tiles = <Widget>[
        for (final m in c.items)
          _MistakeTile(
            mistake: m,
            selected: wide && c.selected?.id == m.id,
            onTap: () {
              if (wide) {
                c.select(m);
              } else {
                Navigator.of(context).push(
                  MaterialPageRoute<void>(
                    builder: (_) => Scaffold(
                      appBar: AppBar(title: const Text('Mistake')),
                      body: SingleChildScrollView(
                        padding: const EdgeInsets.all(16),
                        child: MistakeDetail(mistake: m),
                      ),
                    ),
                  ),
                );
              }
            },
          ),
      ];

      final listPane = RefreshIndicator(
        onRefresh: () => c.load(app.selectedCartridge),
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.all(16),
          children: [header, list, ...tiles],
        ),
      );

      if (!wide) return listPane;
      return Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(flex: 5, child: listPane),
          const VerticalDivider(width: 1),
          Expanded(
            flex: 4,
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(16),
              child: c.selected == null
                  ? Text('Choose a mistake to see where it stands.',
                      style: theme.textTheme.bodyMedium)
                  : MistakeDetail(mistake: c.selected!),
            ),
          ),
        ],
      );
    });
  }
}

class _MistakeTile extends StatelessWidget {
  const _MistakeTile({
    required this.mistake,
    required this.selected,
    required this.onTap,
  });

  final Mistake mistake;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      color: selected ? Brand.highlight : null,
      child: InkWell(
        borderRadius: BorderRadius.circular(16),
        onTap: onTap,
        child: ConstrainedBox(
          constraints: const BoxConstraints(minHeight: kMinTarget),
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Semantics(
              button: true,
              excludeSemantics: true,
              label: '${mistake.name}. ${mistake.stateLabel}. '
                  '${mistake.skillName.isEmpty ? '' : '${mistake.skillName}. '}'
                  '${mistake.nextStepLabel}',
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(mistake.name,
                      style: theme.textTheme.titleSmall?.copyWith(
                          color: selected ? Brand.ink : null)),
                  const SizedBox(height: 2),
                  Text(
                    '${mistake.stateLabel}'
                    '${mistake.skillName.isEmpty ? '' : '  |  ${mistake.skillName}'}',
                    style: theme.textTheme.bodySmall
                        ?.copyWith(color: selected ? Brand.ink : null),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// One mistake and what to do next, in the server's words.
class MistakeDetail extends StatelessWidget {
  const MistakeDetail({super.key, required this.mistake});

  final Mistake mistake;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(
          header: true,
          child: Text(mistake.name, style: theme.textTheme.titleLarge),
        ),
        const SizedBox(height: 8),
        Text('Where it stands: ${mistake.stateLabel}',
            style: theme.textTheme.bodyLarge),
        if (mistake.skillName.isNotEmpty)
          Text('Skill: ${mistake.skillName}', style: theme.textTheme.bodyMedium),
        if (mistake.occurrences > 0)
          Text('Seen ${mistake.occurrences} time${mistake.occurrences == 1 ? '' : 's'}.',
              style: theme.textTheme.bodyMedium),
        if (mistake.nextStepLabel.isNotEmpty) ...[
          const SizedBox(height: 12),
          Text('Next step', style: theme.textTheme.titleSmall),
          Text(mistake.nextStepLabel),
        ],
        if (mistake.underReview && (mistake.evidenceNote ?? '').isNotEmpty) ...[
          const SizedBox(height: 12),
          Text(mistake.evidenceNote!),
        ],
        const SizedBox(height: 12),
        Text(
          'Practise this skill in the Practice tab. The server updates this list as you answer.',
          style: theme.textTheme.bodySmall,
        ),
      ],
    );
  }
}
