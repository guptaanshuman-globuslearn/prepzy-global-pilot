import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../state/app_state.dart';

/// Choose among the OPEN exam sections only (SAT Math, GRE Quant, GMAT Quant). Everything else is "coming soon" and
/// is not offered here.
class ExamPicker extends StatelessWidget {
  const ExamPicker({super.key, this.onChanged});

  final void Function(String cartridge)? onChanged;

  @override
  Widget build(BuildContext context) {
    final app = context.watch<AppState>();
    final open = app.platform.open;
    if (open.isEmpty) {
      return const Text('No exam is open right now. Please check back soon.');
    }
    return Semantics(
      container: true,
      label: 'Choose your exam',
      child: Wrap(
        spacing: 8,
        runSpacing: 8,
        children: [
          for (final e in open)
            ChoiceChip(
              key: Key('exam-${e.cartridge}'),
              label: Text(e.name),
              selected: app.selectedCartridge == e.cartridge,
              materialTapTargetSize: MaterialTapTargetSize.padded,
              onSelected: (_) async {
                await context.read<AppState>().selectExam(e.cartridge);
                onChanged?.call(e.cartridge);
              },
            ),
        ],
      ),
    );
  }
}
