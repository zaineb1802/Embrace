import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../core/config.dart';
import '../core/responsive.dart';
import '../l10n/strings.dart';
import '../services/api_client.dart';
import '../state/providers.dart';

/// Language, accessibility and API base URL (same backend from Windows or Android).
class SettingsScreen extends ConsumerStatefulWidget {
  const SettingsScreen({super.key, this.showServer = true});
  final bool showServer;

  @override
  ConsumerState<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends ConsumerState<SettingsScreen> {
  late final TextEditingController _url = TextEditingController(text: ref.read(settingsProvider).baseUrl);
  String? _status;
  bool _busy = false;

  @override
  void dispose() {
    _url.dispose();
    super.dispose();
  }

  Future<void> _saveAndTest() async {
    final s = S.of(context);
    final url = normaliseBaseUrl(_url.text);
    if (url == null) {
      setState(() => _status = s.t('invalidUrl'));
      return;
    }
    setState(() => _busy = true);
    await ref.read(settingsProvider.notifier).setBaseUrl(url);
    final ok = await EmbraceApi(baseUrl: url, client: ref.read(httpClientProvider)).ping();
    if (!mounted) return;
    setState(() {
      _busy = false;
      _status = ok ? s.t('connected') : s.t('notConnected');
    });
  }

  @override
  Widget build(BuildContext context) {
    final s = S.of(context);
    final st = ref.watch(settingsProvider);
    final n = ref.read(settingsProvider.notifier);
    return Scaffold(
      appBar: AppBar(title: Text(s.t('settings'))),
      body: PageBody(
        maxWidth: 640,
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Text(s.t('language'), style: Theme.of(context).textTheme.titleMedium),
          const SizedBox(height: 8),
          SegmentedButton<String>(
            segments: const [ButtonSegment(value: 'en', label: Text('English')), ButtonSegment(value: 'ar', label: Text('العربية'))],
            selected: {st.language},
            onSelectionChanged: (v) => n.setLanguage(v.first),
          ),
          const SizedBox(height: 16),
          SwitchListTile(value: st.lowStimulation, onChanged: n.setLowStimulation, title: Text(s.t('lowStim'))),
          SwitchListTile(value: st.reducedMotion, onChanged: n.setReducedMotion, title: Text(s.t('reducedMotion'))),
          SwitchListTile(value: st.largeText, onChanged: n.setLargeText, title: Text(s.t('largeText'))),
          if (widget.showServer) ...[
            const Divider(height: 32),
            TextField(
              key: const ValueKey('base-url'),
              controller: _url,
              keyboardType: TextInputType.url,
              decoration: InputDecoration(labelText: s.t('serverUrl'), helperText: s.t('serverUrlHelp'), helperMaxLines: 3),
              onSubmitted: (_) => _saveAndTest(),
            ),
            const SizedBox(height: 12),
            FilledButton.icon(
              onPressed: _busy ? null : _saveAndTest,
              icon: _busy ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2)) : const Icon(Icons.wifi_tethering),
              label: Text('${s.t('save')} · ${s.t('testConnection')}'),
            ),
            if (_status != null) Padding(padding: const EdgeInsets.only(top: 12), child: Text(_status!, key: const ValueKey('url-status'))),
          ],
          const SizedBox(height: 24),
          Text(s.t('disclaimer'), style: Theme.of(context).textTheme.bodySmall),
        ]),
      ),
    );
  }
}

