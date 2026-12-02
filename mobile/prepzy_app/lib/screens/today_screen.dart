import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../api/api_exception.dart';
import '../models/me.dart';
import '../repository.dart';
import '../state/app_state.dart';
import '../state/practice_controller.dart';
import '../theme.dart';
import '../widgets/common.dart';
import '../widgets/exam_picker.dart';
import 'coming_soon_screen.dart';

/// Today: choose an open exam and take one clear next step.
class TodayScreen extends StatelessWidget {
  const TodayScreen({super.key, required this.onGoTo});

  /// Switch the home tab: 1 practice, 2 check my working, 3 my mistakes.
  final void Function(int index) onGoTo;

  @override
  Widget build(BuildContext context) {
    final app = context.watch<AppState>();
    final me = app.me;
    final theme = Theme.of(context);
    final section = app.selectedSection;
    final name = (me?.name ?? '').trim();

    return RefreshIndicator(
      onRefresh: () async {
        await app.refreshPlatform();
        await app.refreshMe();
      },
      child: ReadableColumn(
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.all(16),
          children: [
            Heading(name.isEmpty ? 'Today' : 'Hi, $name'),
            const SizedBox(height: 16),
            if (me != null) GuardianBanner(me: me),
            Text('Your exam', style: theme.textTheme.titleMedium),
            const SizedBox(height: 8),
            const ExamPicker(),
            const SizedBox(height: 20),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(section.name, style: theme.textTheme.titleLarge),
                    const SizedBox(height: 4),
                    Text(
                      'Start or continue a practice set. Every question is marked by the server, '
                      'and a wrong answer is added to My mistakes so you can fix it.',
                      style: theme.textTheme.bodyMedium,
                    ),
                    const SizedBox(height: 16),
                    FilledButton.icon(
                      key: const Key('today-practise'),
                      onPressed: app.platform.open.isEmpty
                          ? null
                          : () {
                              context
                                  .read<PracticeController>()
                                  .start(app.selectedCartridge);
                              onGoTo(1);
                            },
                      icon: const Icon(Icons.play_arrow),
                      label: Text('Practise ${section.name}'),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 12),
            OutlinedButton.icon(
              onPressed: () => onGoTo(2),
              icon: const Icon(Icons.rule),
              label: const Text('Check my working'),
            ),
            const SizedBox(height: 8),
            OutlinedButton.icon(
              onPressed: () => onGoTo(3),
              icon: const Icon(Icons.build_outlined),
              label: const Text('My mistakes'),
            ),
            const SizedBox(height: 16),
            if (me != null) _PlanLine(entitlement: me.entitlement),
            const SizedBox(height: 8),
            TextButton.icon(
              onPressed: () => Navigator.of(context).push(
                MaterialPageRoute<void>(
                    builder: (_) => const ComingSoonScreen()),
              ),
              icon: const Icon(Icons.hourglass_empty),
              label: const Text('What is coming soon'),
            ),
          ],
        ),
      ),
    );
  }
}

class _PlanLine extends StatelessWidget {
  const _PlanLine({required this.entitlement});

  final Entitlement entitlement;

  @override
  Widget build(BuildContext context) {
    final style = Theme.of(context).textTheme.bodyMedium;
    if (!entitlement.isFree) {
      final until = (entitlement.activeUntil ?? '');
      return Text(
        until.length >= 10
            ? 'Your prep pass is active until ${until.substring(0, 10)}.'
            : 'Your prep pass is active.',
        style: style,
      );
    }
    final left = entitlement.practiceLeft;
    if (left == null) {
      return Text('You are on the free plan.', style: style);
    }
    if (left == 0) {
      return Text(
        'You have used today\'s free practice questions. They come back at midnight UTC. '
        'Higher daily limits come with a prep pass, which is bought on the Prepzy website.',
        style: style,
      );
    }
    return Text(
      'Free plan: $left practice question${left == 1 ? '' : 's'} left today.',
      style: style,
    );
  }
}

/// Under 18 and not yet approved: say plainly what stays off, and let the student send the approval email.
class GuardianBanner extends StatefulWidget {
  const GuardianBanner({super.key, required this.me});

  final Me me;

  @override
  State<GuardianBanner> createState() => _GuardianBannerState();
}

class _GuardianBannerState extends State<GuardianBanner> {
  bool _busy = false;
  String? _message;

  Future<void> _ask() async {
    if (_busy) return;
    final repo = context.read<Repository>();
    setState(() {
      _busy = true;
      _message = null;
    });
    try {
      final hint = await repo.requestGuardianApproval();
      if (mounted) {
        setState(() => _message =
            'We emailed ${hint.isEmpty ? 'your parent or guardian' : hint}. The link works for 7 days.');
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _message = e.message);
    }
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) {
    final me = widget.me;
    final unknownAge = me.guardianState == 'unknown_age';
    if (!me.guardianPending && !unknownAge) return const SizedBox.shrink();
    return Card(
      color: Theme.of(context).colorScheme.tertiaryContainer,
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              unknownAge
                  ? 'Features that use AI stay off until we know your age. You can add it on the Prepzy website. Practice works now.'
                  : 'Features that use AI stay off until your parent or guardian approves. Practice works now.',
              style: const TextStyle(color: Brand.ink),
            ),
            if (!unknownAge && me.guardianState != 'under_13') ...[
              const SizedBox(height: 12),
              OutlinedButton(
                key: const Key('guardian-ask'),
                // The card is always the light highlight colour, so the button keeps dark ink in dark mode too (the
                // dark theme's light-blue primary on yellow is unreadable).
                style: OutlinedButton.styleFrom(
                  foregroundColor: Brand.ink,
                  disabledForegroundColor: Brand.ink.withValues(alpha: 0.6),
                  side: const BorderSide(color: Brand.ink),
                ),
                onPressed: _busy ? null : _ask,
                child: Text(_busy
                    ? 'Sending...'
                    : 'Email my parent or guardian for approval'),
              ),
            ],
            if (_message != null)
              Padding(
                padding: const EdgeInsets.only(top: 8),
                child: Semantics(
                  liveRegion: true,
                  child: Text(_message!,
                      style: const TextStyle(color: Brand.ink)),
                ),
              ),
          ],
        ),
      ),
    );
  }
}
