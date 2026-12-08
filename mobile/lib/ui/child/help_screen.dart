import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/responsive.dart';
import '../../core/theme.dart';
import '../../l10n/strings.dart';
import '../../models/models.dart';
import '../../state/providers.dart';
import '../widgets/common.dart';

/// Safety screen: simple supportive message, trusted-adult guidance, emergency number when
/// appropriate. Opened by a safety reply, or by "I need help" (which alerts the caregiver).
class HelpScreen extends ConsumerStatefulWidget {
  const HelpScreen({super.key, this.reply, this.requestHelp = false});
  final ChatReply? reply;
  final bool requestHelp;

  @override
  ConsumerState<HelpScreen> createState() => _HelpScreenState();
}

class _HelpScreenState extends ConsumerState<HelpScreen> {
  ChatReply? _reply;
  bool _alertSent = false;

  @override
  void initState() {
    super.initState();
    _reply = widget.reply;
    _alertSent = widget.reply?.alertId != null;
    if (widget.requestHelp) _requestHelp();
  }

  Future<void> _requestHelp() async {
    try {
      final r = await ref.read(childApiProvider).help(lang: ref.read(settingsProvider).language);
      if (mounted) {
        setState(() {
          _reply = r;
          _alertSent = r.alertId != null;
        });
      }
    } catch (_) {
      if (mounted) setState(() => _alertSent = false);
    }
  }

  Future<void> _call(String number) async {
    final uri = Uri(scheme: 'tel', path: number.replaceAll(RegExp(r'[^0-9+]'), ''));
    try {
      final ok = await launchUrl(uri);
      if (!ok && mounted) showSnack(context, number);
    } catch (_) {
      // Windows without a phone app: the number stays visible on screen.
      if (mounted) showSnack(context, number);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = S.of(context);
    final me = ref.watch(childSelfProvider).value;
    final reply = _reply;
    final guidance = reply?.guidance;
    final adults = guidance?.adults ?? me?.contacts ?? const <TrustedContact>[];
    final emergencyNumber = guidance?.emergencyNumber ?? me?.emergencyNumber ?? '112';
    final showEmergency = guidance?.emergency ?? (reply?.safetyLevel == 'urgent');
    return Scaffold(
      backgroundColor: EmbraceColors.dangerSoft,
      appBar: AppBar(title: Text(s.t('helpTitle')), backgroundColor: EmbraceColors.dangerSoft),
      body: PageBody(
        maxWidth: 640,
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          const Center(child: Mascot(pose: 'gentle', size: 100)),
          const SizedBox(height: 12),
          Semantics(
            liveRegion: true,
            child: Text(reply?.message ?? s.t('helpBody'), key: const ValueKey('help-message'),
                style: Theme.of(context).textTheme.headlineSmall, textAlign: TextAlign.center),
          ),
          const SizedBox(height: 16),
          for (final step in guidance?.steps ?? const <String>[])
            ListTile(leading: const Icon(Icons.check_circle_outline), title: Text(step, style: const TextStyle(fontSize: 18))),
          if (showEmergency) ...[
            const SizedBox(height: 8),
            if (guidance?.emergencyText != null) Text(guidance!.emergencyText!, textAlign: TextAlign.center, style: const TextStyle(fontSize: 18)),
            const SizedBox(height: 8),
            FilledButton.icon(
              key: const ValueKey('emergency-call'),
              style: FilledButton.styleFrom(backgroundColor: EmbraceColors.danger, minimumSize: const Size.fromHeight(60)),
              onPressed: () => _call(emergencyNumber),
              icon: const Icon(Icons.call),
              label: Text(s.t('emergencyCall').fill({'number': emergencyNumber})),
            ),
          ],
          const SizedBox(height: 20),
          if (adults.isNotEmpty) Text(s.t('yourAdults'), style: Theme.of(context).textTheme.titleLarge),
          for (final a in adults)
            Card(
              child: ListTile(
                leading: const Icon(Icons.person_outline),
                title: Text(a.name, style: const TextStyle(fontSize: 18)),
                subtitle: Text([a.relation, a.phone].where((e) => e.isNotEmpty).join(' · ')),
                trailing: a.phone.isEmpty
                    ? null
                    : IconButton.filledTonal(tooltip: s.t('call'), onPressed: () => _call(a.phone), icon: const Icon(Icons.call)),
              ),
            ),
          const SizedBox(height: 16),
          Text(_alertSent ? s.t('alertSent') : s.t('alertNotSent'), key: const ValueKey('alert-status'), textAlign: TextAlign.center),
          const SizedBox(height: 16),
          OutlinedButton(onPressed: () => Navigator.of(context).popUntil((r) => r.isFirst), child: Text(s.t('safeNow'))),
        ]),
      ),
    );
  }
}
