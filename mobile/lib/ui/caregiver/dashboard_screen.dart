import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/config.dart';
import '../../core/responsive.dart';
import '../../l10n/strings.dart';
import '../../models/models.dart';
import '../../state/providers.dart';
import '../settings_screen.dart';
import '../widgets/common.dart';
import 'child_data_screen.dart';
import 'child_editor_screen.dart';
import 'notifications_screen.dart';

/// Protected caregiver area. Phones: bottom navigation. Wide windows: navigation rail.
class DashboardScreen extends ConsumerStatefulWidget {
  const DashboardScreen({super.key});

  @override
  ConsumerState<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends ConsumerState<DashboardScreen> {
  int _tab = 0;
  Timer? _poll;
  Set<String> _seenOpen = {};
  bool _initialised = false;

  @override
  void initState() {
    super.initState();
    // In-app alert delivery on both Android and Windows (no push plugin needed).
    _poll = Timer.periodic(kAlertPollInterval, (_) => ref.invalidate(alertsProvider));
  }

  @override
  void dispose() {
    _poll?.cancel();
    super.dispose();
  }

  void _watchForNewAlerts() {
    ref.listen<AsyncValue<List<SafetyAlert>>>(alertsProvider, (prev, next) {
      final open = next.value?.where((a) => a.isOpen).map((a) => a.id).toSet();
      if (open == null) return;
      if (_initialised && open.difference(_seenOpen).isNotEmpty && mounted) {
        final s = S.of(context);
        ScaffoldMessenger.of(context).showMaterialBanner(MaterialBanner(
          backgroundColor: Theme.of(context).colorScheme.errorContainer,
          leading: const Icon(Icons.warning_amber_rounded),
          content: Text(s.t('newAlertBanner')),
          actions: [
            TextButton(
              onPressed: () {
                ScaffoldMessenger.of(context).hideCurrentMaterialBanner();
                setState(() => _tab = 1);
              },
              child: Text(s.t('alerts')),
            ),
          ],
        ));
      }
      _seenOpen = open;
      _initialised = true;
    });
  }

  @override
  Widget build(BuildContext context) {
    _watchForNewAlerts();
    final s = S.of(context);
    final openCount = ref.watch(alertsProvider).value?.where((a) => a.isOpen).length ?? 0;
    final destinations = [
      (Icons.people_alt_outlined, s.t('children')),
      (Icons.notifications_active_outlined, s.t('alerts')),
      (Icons.tune, s.t('notifications')),
    ];
    final pages = [const _ChildrenTab(), const _AlertsTab(), const NotificationsPanel()];
    final wide = layoutSizeOf(context) != LayoutSize.compact;

    Widget badge(int i, IconData icon) => i == 1 && openCount > 0
        ? Badge(label: Text('$openCount'), child: Icon(icon))
        : Icon(icon);

    final body = IndexedStack(index: _tab, children: pages);
    return Scaffold(
      appBar: AppBar(
        title: Text(s.t('dashboard')),
        actions: [
          const LanguageToggle(),
          SettingsAction(builder: (_) => const SettingsScreen()),
          IconButton(
            tooltip: s.t('signOut'),
            icon: const Icon(Icons.logout),
            onPressed: () => ref.read(sessionProvider.notifier).signOutCaregiver(),
          ),
        ],
      ),
      body: wide
          ? Row(children: [
              SafeArea(
                child: NavigationRail(
                  selectedIndex: _tab,
                  labelType: NavigationRailLabelType.all,
                  onDestinationSelected: (i) => setState(() => _tab = i),
                  destinations: [
                    for (var i = 0; i < destinations.length; i++)
                      NavigationRailDestination(icon: badge(i, destinations[i].$1), label: Text(destinations[i].$2)),
                  ],
                ),
              ),
              const VerticalDivider(width: 1),
              Expanded(child: body),
            ])
          : body,
      bottomNavigationBar: wide
          ? null
          : NavigationBar(
              selectedIndex: _tab,
              onDestinationSelected: (i) => setState(() => _tab = i),
              destinations: [
                for (var i = 0; i < destinations.length; i++) NavigationDestination(icon: badge(i, destinations[i].$1), label: destinations[i].$2),
              ],
            ),
    );
  }
}

class _ChildrenTab extends ConsumerWidget {
  const _ChildrenTab();

  Future<void> _startChildMode(BuildContext context, WidgetRef ref, ChildProfile c) async {
    final s = S.of(context);
    if (!await confirmDialog(context, s.t('startChildModeConfirm'), confirmLabel: s.t('startChildMode'))) return;
    try {
      await ref.read(settingsProvider.notifier).setLanguage(c.language);
      await ref.read(sessionProvider.notifier).enterChildMode(c.id);
    } catch (e, st) {
      debugPrint('startChildMode failed: $e\n$st');
      if (context.mounted) showSnack(context, errorText(s, e));
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = S.of(context);
    final children = ref.watch(childrenProvider);
    return RefreshIndicator(
      onRefresh: () async => ref.invalidate(childrenProvider),
      child: PageBody(
        maxWidth: 900,
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          FilledButton.icon(
            key: const ValueKey('add-child'),
            onPressed: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const ChildEditorScreen())),
            icon: const Icon(Icons.person_add_alt),
            label: Text(s.t('addChild')),
          ),
          const SizedBox(height: 16),
          AsyncBody<List<ChildProfile>>(
            value: children,
            onRetry: () => ref.invalidate(childrenProvider),
            data: (list) => list.isEmpty
                ? Padding(padding: const EdgeInsets.all(24), child: Text(s.t('noChildren'), textAlign: TextAlign.center))
                : LayoutBuilder(builder: (context, c) {
                    final cols = c.maxWidth > 760 ? 2 : 1;
                    return Wrap(
                      spacing: 16,
                      runSpacing: 16,
                      children: [
                        for (final child in list)
                          SizedBox(
                            width: (c.maxWidth - (cols - 1) * 16) / cols,
                            child: _ChildCard(child: child, onStart: () => _startChildMode(context, ref, child)),
                          ),
                      ],
                    );
                  }),
          ),
          const SizedBox(height: 24),
          Text(s.t('disclaimer'), style: Theme.of(context).textTheme.bodySmall),
        ]),
      ),
    );
  }
}

class _ChildCard extends ConsumerWidget {
  const _ChildCard({required this.child, required this.onStart});
  final ChildProfile child;
  final VoidCallback onStart;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = S.of(context);
    final feelings = child.consentMemory ? ref.watch(feelingsProvider(child.id)).value : null;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            CircleAvatar(child: Text(child.nickname.isEmpty ? '?' : child.nickname.characters.first)),
            const SizedBox(width: 12),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(child.nickname, style: Theme.of(context).textTheme.titleLarge),
                Text('${s.t('ageBand')}: ${child.ageBand} · ${child.language == 'ar' ? 'العربية' : 'English'}'),
              ]),
            ),
          ]),
          if (feelings != null && feelings.isNotEmpty) ...[
            const SizedBox(height: 8),
            Text('${s.t('recentFeelings')}: ${feelings.take(6).map((e) => emotionEmoji[e] ?? '').join(' ')}'),
          ],
          const SizedBox(height: 12),
          Wrap(spacing: 8, runSpacing: 8, children: [
            FilledButton.icon(onPressed: onStart, icon: const Icon(Icons.play_arrow), label: Text(s.t('startChildMode'))),
            OutlinedButton.icon(
              onPressed: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => ChildEditorScreen(existing: child))),
              icon: const Icon(Icons.edit_outlined),
              label: Text(s.t('editProfile')),
            ),
            OutlinedButton.icon(
              onPressed: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => ChildDataScreen(child: child))),
              icon: const Icon(Icons.storage_outlined),
              label: Text(s.t('data')),
            ),
          ]),
        ]),
      ),
    );
  }
}

class _AlertsTab extends ConsumerWidget {
  const _AlertsTab();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = S.of(context);
    return RefreshIndicator(
      onRefresh: () async => ref.invalidate(alertsProvider),
      child: PageBody(
        maxWidth: 900,
        child: AsyncBody<List<SafetyAlert>>(
          value: ref.watch(alertsProvider),
          onRetry: () => ref.invalidate(alertsProvider),
          data: (alerts) => alerts.isEmpty
              ? Padding(padding: const EdgeInsets.all(24), child: Text(s.t('noAlerts'), textAlign: TextAlign.center))
              : Column(children: [for (final a in alerts) Padding(padding: const EdgeInsets.only(bottom: 12), child: AlertTile(alert: a))]),
        ),
      ),
    );
  }
}

class AlertTile extends ConsumerWidget {
  const AlertTile({super.key, required this.alert});
  final SafetyAlert alert;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = S.of(context);
    final scheme = Theme.of(context).colorScheme;
    final urgent = alert.level == 'urgent';
    final loc = MaterialLocalizations.of(context);
    final time = '${loc.formatShortDate(alert.createdAt)} ${loc.formatTimeOfDay(TimeOfDay.fromDateTime(alert.createdAt))}';
    return Card(
      color: alert.isOpen ? (urgent ? scheme.errorContainer : scheme.tertiaryContainer) : null,
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            Icon(urgent ? Icons.warning_rounded : Icons.info_outline),
            const SizedBox(width: 8),
            Expanded(
              child: Text('${alert.childNickname ?? ''} · ${alert.level.toUpperCase()}', style: Theme.of(context).textTheme.titleMedium),
            ),
            Text(time, style: Theme.of(context).textTheme.bodySmall),
          ]),
          const SizedBox(height: 6),
          Text(alert.categories.map(s.category).join(', ')),
          if (alert.excerpt != null && alert.excerpt!.isNotEmpty) ...[
            const SizedBox(height: 6),
            Text('“${alert.excerpt}”', style: const TextStyle(fontStyle: FontStyle.italic)),
          ],
          const SizedBox(height: 6),
          Text('${s.t('deliveries')}: ${alert.deliveries.map((d) => '${d['channel']}=${d['status']}').join(', ')}',
              style: Theme.of(context).textTheme.bodySmall),
          if (alert.isOpen)
            Align(
              alignment: AlignmentDirectional.centerEnd,
              child: TextButton.icon(
                onPressed: () async {
                  await ref.read(caregiverApiProvider).ackAlert(alert.id);
                  ref.invalidate(alertsProvider);
                },
                icon: const Icon(Icons.check),
                label: Text(s.t('acknowledge')),
              ),
            ),
        ]),
      ),
    );
  }
}
