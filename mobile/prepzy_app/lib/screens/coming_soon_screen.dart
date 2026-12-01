import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../state/app_state.dart';
import '../widgets/common.dart';

/// Everything that is not open yet, shown as "coming soon". Nothing here can be started.
class ComingSoonScreen extends StatelessWidget {
  const ComingSoonScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final names = context.watch<AppState>().platform.comingSoonNames;
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(title: const Text('Coming soon')),
      body: SafeArea(
        child: ReadableColumn(
          child: ListView(
            padding: const EdgeInsets.all(16),
            children: [
              Text(
                'Maths for the SAT, GRE and GMAT is open now. These are on the way.',
                style: theme.textTheme.bodyLarge,
              ),
              const SizedBox(height: 16),
              for (final n in names)
                Padding(
                  padding: const EdgeInsets.only(bottom: 8),
                  child: Row(
                    children: [
                      const Icon(Icons.hourglass_empty, size: 20),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Semantics(
                          label: '$n, coming soon',
                          excludeSemantics: true,
                          child: Text('$n  |  Coming soon',
                              style: theme.textTheme.bodyLarge),
                        ),
                      ),
                    ],
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }
}
