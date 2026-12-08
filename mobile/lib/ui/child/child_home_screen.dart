import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/responsive.dart';
import '../../l10n/strings.dart';
import '../../services/api_client.dart';
import '../../state/providers.dart';
import '../caregiver/login_screen.dart';
import '../settings_screen.dart';
import '../widgets/common.dart';
import 'calm_screen.dart';
import 'emotion_screen.dart';
import 'help_screen.dart';
import 'story_screen.dart';

class ChildHomeScreen extends ConsumerWidget {
  const ChildHomeScreen({super.key});

  void _go(BuildContext context, Widget page) => Navigator.of(context).push(MaterialPageRoute(builder: (_) => page));

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = S.of(context);
    final me = ref.watch(childSelfProvider);
    final name = me.value?.nickname ?? '';
    final lowStim = ref.watch(settingsProvider).lowStimulation;
    final cards = [
      BigActionCard(key: const ValueKey('home-feel'), icon: Icons.emoji_emotions_outlined, title: s.t('feel'), subtitle: s.t('feelSub'),
          color: lowStim ? null : const Color(0xFFFFF1C2), onTap: () => _go(context, const EmotionScreen())),
      BigActionCard(key: const ValueKey('home-calm'), icon: Icons.spa_outlined, title: s.t('calm'), subtitle: s.t('calmSub'),
          color: lowStim ? null : const Color(0xFFDDF3EA), onTap: () => _go(context, const CalmScreen())),
      BigActionCard(key: const ValueKey('home-story'), icon: Icons.menu_book_outlined, title: s.t('story'), subtitle: s.t('storySub'),
          color: lowStim ? null : const Color(0xFFE6E0F6), onTap: () => _go(context, const StoryScreen())),
      BigActionCard(key: const ValueKey('home-help'), icon: Icons.support_outlined, title: s.t('help'), subtitle: s.t('helpSub'), danger: true,
          onTap: () => _go(context, const HelpScreen(requestHelp: true))),
    ];
    return Scaffold(
      appBar: AppBar(
        title: Text(s.t('appName')),
        actions: [
          const LanguageToggle(),
          SettingsAction(builder: (_) => const SettingsScreen(showServer: false)),
          TextButton.icon(
            key: const ValueKey('grown-ups'),
            onPressed: () => _go(context, const LoginScreen(leavingChildMode: true)),
            icon: const Icon(Icons.lock_outline),
            label: Text(s.t('grownUps')),
          ),
        ],
      ),
      body: PageBody(
        maxWidth: 980,
        child: LayoutBuilder(builder: (context, c) {
          final cols = c.maxWidth >= 720 ? 2 : 1;
          final w = (c.maxWidth - (cols - 1) * 16) / cols;
          return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Row(children: [
              const Mascot(pose: 'hello', size: 88),
              const SizedBox(width: 12),
              Expanded(child: Text(s.t('hello').fill({'name': name}), style: Theme.of(context).textTheme.headlineSmall)),
            ]),
            if (me.error is ApiException && (me.error as ApiException).isUnauthorized) ...[
              const SizedBox(height: 16),
              Card(
                key: const ValueKey('child-session-expired'),
                color: Theme.of(context).colorScheme.tertiaryContainer,
                child: ListTile(
                  leading: const Icon(Icons.lock_clock_outlined),
                  title: Text(s.t('childSessionExpired')),
                  trailing: FilledButton(
                    onPressed: () => _go(context, const LoginScreen(leavingChildMode: true)),
                    child: Text(s.t('grownUps')),
                  ),
                ),
              ),
            ],
            const SizedBox(height: 20),
            Wrap(spacing: 16, runSpacing: 16, children: [for (final card in cards) SizedBox(width: w, child: card)]),
          ]);
        }),
      ),
    );
  }
}
