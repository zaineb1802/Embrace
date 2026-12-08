import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/responsive.dart';
import '../../l10n/strings.dart';
import '../../models/models.dart';
import '../../state/providers.dart';
import '../widgets/common.dart';

/// Review / delete what is stored about a child; toggle memory consent.
class ChildDataScreen extends ConsumerStatefulWidget {
  const ChildDataScreen({super.key, required this.child});
  final ChildProfile child;

  @override
  ConsumerState<ChildDataScreen> createState() => _ChildDataScreenState();
}

class _ChildDataScreenState extends ConsumerState<ChildDataScreen> {
  late bool _consent = widget.child.consentMemory;
  final _note = TextEditingController();

  @override
  void dispose() {
    _note.dispose();
    super.dispose();
  }

  Future<void> _run(Future<void> Function() action) async {
    try {
      await action();
    } catch (e) {
      if (mounted) showSnack(context, errorText(S.of(context), e));
    }
    ref.invalidate(memoryProvider(widget.child.id));
    ref.invalidate(childrenProvider);
  }

  @override
  Widget build(BuildContext context) {
    final s = S.of(context);
    final api = ref.read(caregiverApiProvider);
    final id = widget.child.id;
    return Scaffold(
      appBar: AppBar(title: Text('${s.t('data')} · ${widget.child.nickname}')),
      body: PageBody(
        maxWidth: 760,
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          SwitchListTile(
            value: _consent,
            title: Text(s.t('memoryConsentToggle')),
            subtitle: Text(s.t('consentMemory')),
            onChanged: (v) async {
              if (!v && !await confirmDialog(context, s.t('deleteAllConfirm'), confirmLabel: s.t('delete'))) return;
              await _run(() async {
                await api.setMemoryConsent(id, v);
                setState(() => _consent = v);
              });
            },
          ),
          const Divider(height: 32),
          Text(s.t('memoryItems'), style: Theme.of(context).textTheme.titleLarge),
          const SizedBox(height: 8),
          if (!_consent)
            Text(s.t('memoryOff'))
          else ...[
            AsyncBody<List<MemoryItem>>(
              value: ref.watch(memoryProvider(id)),
              onRetry: () => ref.invalidate(memoryProvider(id)),
              data: (items) => items.isEmpty
                  ? Text(s.t('noMemory'))
                  : Column(children: [
                      for (final m in items)
                        ListTile(
                          leading: const Icon(Icons.lightbulb_outline),
                          title: Text(m.text),
                          subtitle: Text('${m.kind} · ${m.source}'),
                          trailing: IconButton(
                            tooltip: s.t('delete'),
                            icon: const Icon(Icons.delete_outline),
                            onPressed: () => _run(() => api.deleteMemory(id, m.id)),
                          ),
                        ),
                    ]),
            ),
            const SizedBox(height: 12),
            Row(children: [
              Expanded(child: TextField(controller: _note, maxLength: 200, decoration: InputDecoration(labelText: s.t('addNote')))),
              const SizedBox(width: 8),
              IconButton.filled(
                tooltip: s.t('save'),
                onPressed: () {
                  final text = _note.text.trim();
                  if (text.length < 2) return;
                  _note.clear();
                  _run(() => api.addMemory(id, 'note', text));
                },
                icon: const Icon(Icons.add),
              ),
            ]),
          ],
          const Divider(height: 32),
          OutlinedButton.icon(
            style: OutlinedButton.styleFrom(foregroundColor: Theme.of(context).colorScheme.error),
            onPressed: () async {
              if (await confirmDialog(context, s.t('deleteAllConfirm'), confirmLabel: s.t('delete'))) {
                await _run(() => api.deleteChildData(id));
                ref.invalidate(alertsProvider);
                if (context.mounted) showSnack(context, s.t('saved'));
              }
            },
            icon: const Icon(Icons.delete_sweep_outlined),
            label: Text(s.t('deleteAll')),
          ),
          const SizedBox(height: 12),
          FilledButton.icon(
            style: FilledButton.styleFrom(backgroundColor: Theme.of(context).colorScheme.error),
            onPressed: () async {
              if (await confirmDialog(context, s.t('deleteProfileConfirm'), confirmLabel: s.t('delete'))) {
                await _run(() => api.deleteChild(id));
                if (context.mounted) Navigator.of(context).pop();
              }
            },
            icon: const Icon(Icons.delete_forever_outlined),
            label: Text(s.t('deleteProfile')),
          ),
        ]),
      ),
    );
  }
}
