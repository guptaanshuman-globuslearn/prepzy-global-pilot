import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../repository.dart';
import '../state/app_state.dart';
import '../state/check_controller.dart';
import '../state/mistakes_controller.dart';
import '../state/practice_controller.dart';
import '../util/drafts.dart';
import 'check_screen.dart';
import 'mistakes_screen.dart';
import 'practice_screen.dart';
import 'settings_screen.dart';
import 'today_screen.dart';

/// The signed-in app: Today, Practice, Check my working, My mistakes, Settings. A bottom bar on phones, a side
/// rail on wide screens (LayoutBuilder).
class HomeShell extends StatefulWidget {
  const HomeShell({super.key});

  @override
  State<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends State<HomeShell> {
  int _index = 0;

  static const List<String> _titles = <String>[
    'Today',
    'Practice',
    'Check my working',
    'My mistakes',
    'Settings',
  ];

  static const List<NavigationDestination> _destinations =
      <NavigationDestination>[
    NavigationDestination(icon: Icon(Icons.today_outlined), label: 'Today'),
    NavigationDestination(icon: Icon(Icons.edit_note), label: 'Practice'),
    NavigationDestination(icon: Icon(Icons.rule), label: 'Check'),
    NavigationDestination(
        icon: Icon(Icons.build_outlined), label: 'Mistakes'),
    NavigationDestination(
        icon: Icon(Icons.settings_outlined), label: 'Settings'),
  ];

  void _go(int index) {
    final app = context.read<AppState>();
    setState(() => _index = index);
    if (index == 2) {
      context.read<CheckController>().ensureBank(app.selectedCartridge);
    } else if (index == 3) {
      context.read<MistakesController>().load(app.selectedCartridge);
    }
  }

  @override
  Widget build(BuildContext context) {
    final pages = <Widget>[
      TodayScreen(onGoTo: _go),
      const PracticeScreen(),
      const CheckScreen(),
      const MistakesScreen(),
      const SettingsScreen(),
    ];

    return LayoutBuilder(builder: (context, constraints) {
      final wide = constraints.maxWidth >= 720;
      final body = IndexedStack(index: _index, children: pages);
      if (wide) {
        return Scaffold(
          body: SafeArea(
            child: Row(
              children: [
                NavigationRail(
                  selectedIndex: _index,
                  onDestinationSelected: _go,
                  labelType: NavigationRailLabelType.all,
                  destinations: [
                    for (final d in _destinations)
                      NavigationRailDestination(
                        icon: d.icon,
                        label: Text(d.label),
                      ),
                  ],
                ),
                const VerticalDivider(width: 1),
                Expanded(child: body),
              ],
            ),
          ),
        );
      }
      return Scaffold(
        appBar: AppBar(title: Text(_titles[_index])),
        body: SafeArea(child: body),
        bottomNavigationBar: NavigationBar(
          selectedIndex: _index,
          onDestinationSelected: _go,
          destinations: _destinations,
        ),
      );
    });
  }
}

/// Creates the per-session controllers once the student is signed in and hands them to the shell.
class SignedInScope extends StatelessWidget {
  const SignedInScope({super.key});

  @override
  Widget build(BuildContext context) {
    final app = context.read<AppState>();
    final repo = context.read<Repository>();
    final drafts = context.read<DraftStore>();
    String account() => app.accountId;
    return MultiProvider(
      providers: [
        ChangeNotifierProvider<PracticeController>(
          create: (_) => PracticeController(
              repo: repo, drafts: drafts, accountId: account),
        ),
        ChangeNotifierProvider<CheckController>(
          create: (_) =>
              CheckController(repo: repo, drafts: drafts, accountId: account),
        ),
        ChangeNotifierProvider<MistakesController>(
          create: (_) => MistakesController(repo),
        ),
      ],
      child: const HomeShell(),
    );
  }
}
