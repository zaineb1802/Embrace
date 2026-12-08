import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../core/responsive.dart';
import '../l10n/strings.dart';
import 'caregiver/login_screen.dart';
import 'settings_screen.dart';
import 'widgets/common.dart';

/// First screen when nobody is signed in on this device.
class StartScreen extends ConsumerWidget {
  const StartScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = S.of(context);
    return Scaffold(
      appBar: AppBar(
        title: Text(s.t('appName')),
        actions: [const LanguageToggle(), SettingsAction(builder: (_) => const SettingsScreen())],
      ),
      body: PageBody(
        maxWidth: 560,
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          const SizedBox(height: 8),
          const Center(child: Mascot(pose: 'hello', size: 140)),
          const SizedBox(height: 12),
          Text(s.t('tagline'), textAlign: TextAlign.center, style: Theme.of(context).textTheme.headlineSmall),
          const SizedBox(height: 28),
          BigActionCard(
            key: const ValueKey('start-caregiver'),
            icon: Icons.admin_panel_settings_outlined,
            title: s.t('imCaregiver'),
            subtitle: s.t('caregiverLogin'),
            onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const LoginScreen())),
          ),
          const SizedBox(height: 16),
          BigActionCard(
            key: const ValueKey('start-child'),
            icon: Icons.child_care,
            title: s.t('imChild'),
            subtitle: s.t('childNotPaired'),
            color: Theme.of(context).colorScheme.secondaryContainer,
            onTap: () => showSnack(context, s.t('childNotPaired')),
          ),
          const SizedBox(height: 28),
          Text(s.t('disclaimer'), textAlign: TextAlign.center, style: Theme.of(context).textTheme.bodySmall),
        ]),
      ),
    );
  }
}
