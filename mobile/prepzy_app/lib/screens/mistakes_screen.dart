import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../api/api_exception.dart';
import '../api/fix_api.dart';
import '../models/mistake.dart';
import '../repository.dart';
import '../state/app_state.dart';
import '../state/mistakes_controller.dart';
import '../theme.dart';
import '../widgets/common.dart';
import '../widgets/exam_picker.dart';
import 'fix_line_screen.dart';
import 'fresh_question_screen.dart';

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
                        child: MistakeDetail(mistake: m, onRefreshed: c.adopt),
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
                  : MistakeDetail(
                      key: ValueKey<String>(c.selected!.id),
                      mistake: c.selected!,
                      onRefreshed: c.adopt),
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

/// One mistake and what to do next, in the server's words. After the student comes back from Fix this line or
/// Fresh question it fetches the mistake again (one request, shared with the list through [onRefreshed]) and shows
/// where it stands now; what is on screen stays until the new data arrives.
class MistakeDetail extends StatefulWidget {
  const MistakeDetail({super.key, required this.mistake, this.api, this.onRefreshed});

  final Mistake mistake;

  /// Where the fresh copy comes from; defaults to the app's [Repository].
  final FixApi? api;

  /// Given the whole list fetched for `cartridge` after a return, so the list behind shows it without asking again.
  final void Function(String cartridge, List<Mistake> mistakes)? onRefreshed;

  @override
  State<MistakeDetail> createState() => _MistakeDetailState();
}

class _MistakeDetailState extends State<MistakeDetail> {
  late Mistake _m = widget.mistake;
  bool _away = false;
  Future<void>? _reloading;
  ApiException? _reloadError;
  bool _reloadRetried = false;

  @override
  void didUpdateWidget(MistakeDetail old) {
    super.didUpdateWidget(old);
    if (!identical(old.mistake, widget.mistake)) _m = widget.mistake;
  }

  FixApi get _api => widget.api ?? context.read<Repository>();

  String _cartridgeOf(AppState app) =>
      _m.cartridge.isNotEmpty ? _m.cartridge : app.selectedCartridge;

  /// At most one reload at a time: a quick second return joins the one already on its way.
  Future<void> _reload({bool retry = false}) {
    final running = _reloading;
    if (running != null) return running;
    final f = _fetch(retry);
    _reloading = f;
    return f;
  }

  Future<void> _fetch(bool retry) async {
    final api = _api;
    final cartridge = _cartridgeOf(context.read<AppState>());
    final id = _m.id;
    final onRefreshed = widget.onRefreshed;
    setState(() {
      _reloadError = null;
      _reloadRetried = retry;
    });
    Mistake? fresh;
    ApiException? failed;
    try {
      final list = await api.mistakes(cartridge);
      for (final m in list) {
        if (m.id == id) fresh = m;
      }
      onRefreshed?.call(cartridge, list);
    } on ApiException catch (e) {
      failed = e;
    }
    _reloading = null;
    if (!mounted) return;
    setState(() {
      if (fresh != null) _m = fresh;
      _reloadError = failed;
    });
  }

  Future<void> _go(Widget screen) async {
    if (_away) return; // a double tap opens one screen
    _away = true;
    await Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => screen));
    _away = false;
    // the server may have moved the mistake along: show where it stands now
    if (mounted) await _reload();
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final mistake = _m;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (_reloading != null)
          const Padding(
            padding: EdgeInsets.only(bottom: 8),
            child: LinearProgressIndicator(
                key: Key('mistake-refreshing'), semanticsLabel: 'Updating this mistake'),
          ),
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
        if (_reloadError != null) ...[
          const SizedBox(height: 12),
          Text(
            'This may not show your latest work yet.',
            key: const Key('mistake-refresh-error'),
            style: theme.textTheme.bodyMedium,
          ),
          const SizedBox(height: 8),
          ErrorPanel(
            error: _reloadError!,
            onRetry: _reloadRetried ? null : () => _reload(retry: true),
          ),
          if (_reloadRetried) ...[
            const SizedBox(height: 8),
            const Text(
              'It still did not work. Nothing is lost: pull down on My mistakes in a little while to see the latest.',
              key: Key('mistake-refresh-spent'),
            ),
          ],
        ],
        ..._fixActions(context),
        const SizedBox(height: 12),
        Text(
          'Practise this skill in the Practice tab. The server updates this list as you answer.',
          style: theme.textTheme.bodySmall,
        ),
      ],
    );
  }

  /// web viewFix: rewrite the proven wrong line first when there is one, otherwise a fresh question when the server's
  /// next step is one to do now. Only for a section that is open; the server decides everything after the tap.
  List<Widget> _fixActions(BuildContext context) {
    final app = context.read<AppState>();
    final m = _m;
    final cartridge = _cartridgeOf(app);
    final open = app.openCartridges;
    if (!open.contains(cartridge) || m.isFixed) return const <Widget>[];
    final api = _api;

    final rp = m.repair;
    if (rp != null) {
      return [
        const SizedBox(height: 16),
        FilledButton(
          key: const Key('mistake-fix-line'),
          onPressed: () => _go(FixLineScreen(
            api: api,
            openExams: open,
            cartridge: cartridge,
            questionId: rp.itemId,
            misconception: m.misconception,
          )),
          child: const Text('Fix this line'),
        ),
      ];
    }
    if (const <String>{'twin', 'review', 'transfer'}.contains(m.nextStepAction)) {
      return [
        const SizedBox(height: 16),
        FilledButton(
          key: const Key('mistake-fresh'),
          onPressed: () => _go(FreshQuestionScreen(
            api: api,
            openExams: open,
            cartridge: cartridge,
            mistakeId: m.id,
            misconception: m.misconception,
          )),
          child: const Text('Try a fresh question'),
        ),
      ];
    }
    return const <Widget>[];
  }
}
