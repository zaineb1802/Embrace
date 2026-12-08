import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/responsive.dart';
import '../../l10n/strings.dart';
import '../../models/models.dart';
import '../../state/providers.dart';
import '../widgets/common.dart';

final _prefsProvider = FutureProvider.autoDispose<(NotificationPrefs, ProviderStatus)>((ref) async {
  final api = ref.watch(caregiverApiProvider);
  return (await api.notificationPrefs(), await api.providerStatus());
});

/// Notification settings. Shows clearly when a provider (SMTP / Twilio) is missing on the server.
class NotificationsPanel extends ConsumerWidget {
  const NotificationsPanel({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) => PageBody(
        maxWidth: 760,
        child: AsyncBody<(NotificationPrefs, ProviderStatus)>(
          value: ref.watch(_prefsProvider),
          onRetry: () => ref.invalidate(_prefsProvider),
          data: (d) => _Form(prefs: d.$1, status: d.$2),
        ),
      );
}

class _Form extends ConsumerStatefulWidget {
  const _Form({required this.prefs, required this.status});
  final NotificationPrefs prefs;
  final ProviderStatus status;

  @override
  ConsumerState<_Form> createState() => _FormState();
}

class _FormState extends ConsumerState<_Form> {
  late final NotificationPrefs p = widget.prefs;
  late final _email = TextEditingController(text: p.emailAddress);
  late final _sms = TextEditingController(text: p.smsNumber);
  late final _hook = TextEditingController(text: p.webhookUrl);
  bool _busy = false;
  String? _result;

  @override
  void dispose() {
    _email.dispose();
    _sms.dispose();
    _hook.dispose();
    super.dispose();
  }

  Future<void> _save({bool test = false}) async {
    final s = S.of(context);
    p
      ..emailAddress = _email.text
      ..smsNumber = _sms.text
      ..webhookUrl = _hook.text;
    setState(() => _busy = true);
    try {
      final api = ref.read(caregiverApiProvider);
      await api.saveNotificationPrefs(p);
      if (test) {
        final d = await api.sendTestNotification();
        _result = d.map((e) => '${e['channel']}: ${e['status']}').join('\n');
      } else {
        _result = s.t('saved');
      }
    } catch (e) {
      _result = errorText(s, e);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Widget _providerChip(bool ready) {
    final s = S.of(context);
    return Chip(
      avatar: Icon(ready ? Icons.check_circle : Icons.error_outline, size: 18),
      label: Text(ready ? s.t('providerReady') : s.t('providerMissing')),
    );
  }

  @override
  Widget build(BuildContext context) {
    final s = S.of(context);
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Text(s.t('minLevel'), style: Theme.of(context).textTheme.titleMedium),
      const SizedBox(height: 8),
      SegmentedButton<String>(
        segments: [
          ButtonSegment(value: 'concern', label: Text(s.t('level_concern'))),
          ButtonSegment(value: 'urgent', label: Text(s.t('level_urgent'))),
        ],
        selected: {p.minLevel},
        onSelectionChanged: (v) => setState(() => p.minLevel = v.first),
      ),
      const SizedBox(height: 12),
      SwitchListTile(value: p.inApp, onChanged: null, title: Text(s.t('inApp'))),
      SwitchListTile(value: p.emailEnabled, onChanged: (v) => setState(() => p.emailEnabled = v), title: Text(s.t('emailAlerts')), secondary: _providerChip(widget.status.email)),
      if (p.emailEnabled) TextField(controller: _email, keyboardType: TextInputType.emailAddress, decoration: InputDecoration(labelText: s.t('email'))),
      SwitchListTile(value: p.smsEnabled, onChanged: (v) => setState(() => p.smsEnabled = v), title: Text(s.t('smsAlerts')), secondary: _providerChip(widget.status.sms)),
      if (p.smsEnabled) TextField(controller: _sms, keyboardType: TextInputType.phone, decoration: InputDecoration(labelText: s.t('smsNumber'))),
      SwitchListTile(value: p.notifyContacts, onChanged: (v) => setState(() => p.notifyContacts = v), title: Text(s.t('notifyContacts'))),
      SwitchListTile(value: p.webhookEnabled, onChanged: (v) => setState(() => p.webhookEnabled = v), title: Text(s.t('webhookAlerts')), subtitle: Text(widget.status.note)),
      if (p.webhookEnabled) TextField(controller: _hook, keyboardType: TextInputType.url, decoration: InputDecoration(labelText: s.t('webhookUrl'))),
      const SizedBox(height: 16),
      Wrap(spacing: 8, runSpacing: 8, children: [
        FilledButton(onPressed: _busy ? null : () => _save(), child: Text(s.t('save'))),
        OutlinedButton(onPressed: _busy ? null : () => _save(test: true), child: Text(s.t('sendTest'))),
      ]),
      if (_result != null) Padding(padding: const EdgeInsets.only(top: 12), child: Text(_result!)),
    ]);
  }
}
