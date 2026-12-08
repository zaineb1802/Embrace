import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/responsive.dart';
import '../../l10n/strings.dart';
import '../../state/providers.dart';
import '../widgets/common.dart';

/// Calm / breathing mode: 4s in, 2s hold, 4s out. With reduced motion the circle does not
/// animate; the phase text and a progress bar carry the rhythm instead.
class CalmScreen extends ConsumerStatefulWidget {
  const CalmScreen({super.key, this.emotion});
  final String? emotion;

  @override
  ConsumerState<CalmScreen> createState() => _CalmScreenState();
}

class _CalmScreenState extends ConsumerState<CalmScreen> {
  static const _phases = [('breatheIn', 4), ('hold', 2), ('breatheOut', 4)];
  Timer? _timer;
  int _phase = 0;
  int _tick = 0;
  int _cycles = 0;
  bool _running = false;
  bool? _helped;

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  void _toggle() {
    if (_running) {
      _timer?.cancel();
      setState(() => _running = false);
      return;
    }
    setState(() => _running = true);
    _timer = Timer.periodic(const Duration(seconds: 1), (_) {
      setState(() {
        _tick++;
        if (_tick >= _phases[_phase].$2) {
          _tick = 0;
          _phase = (_phase + 1) % _phases.length;
          if (_phase == 0) _cycles++;
        }
      });
    });
  }

  Future<void> _feedback(bool helped) async {
    setState(() => _helped = helped);
    await _send('calm:breathing', helped);
  }

  Future<void> _send(String activity, bool helped) async {
    try {
      await ref.read(childApiProvider).feedback(activity, helped, emotion: widget.emotion);
    } catch (_) {/* offline: nothing stored */}
  }

  // (string key, icon, activity name sent as feedback; backend allows [a-z_:-] only)
  static const _quietIdeas = [
    ('quiet1', Icons.search, 'calm:blue_things'),
    ('quiet2', Icons.back_hand_outlined, 'calm:squeeze_hands'),
    ('quiet3', Icons.music_note_outlined, 'calm:hum'),
    ('quiet4', Icons.directions_walk, 'calm:feet_floor'),
  ];
  final Set<String> _done = {};

  Future<void> _openIdea(String q, IconData icon, String activity) async {
    final helped = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => _QuietIdeaSheet(titleKey: q, icon: icon),
    );
    if (helped == null || !mounted) return;
    setState(() => _done.add(q));
    await _send(activity, helped);
  }

  @override
  Widget build(BuildContext context) {
    final s = S.of(context);
    final reduce = MediaQuery.of(context).disableAnimations;
    final (key, secs) = _phases[_phase];
    final expanded = _running && (key == 'breatheIn' || key == 'hold');
    final scheme = Theme.of(context).colorScheme;
    return Scaffold(
      appBar: AppBar(title: Text(s.t('calm'))),
      body: PageBody(
        maxWidth: 640,
        child: Column(children: [
          SizedBox(
            height: 260,
            child: Center(
              child: AnimatedContainer(
                duration: reduce ? Duration.zero : Duration(seconds: secs),
                curve: Curves.easeInOut,
                width: reduce ? 200 : (expanded ? 230 : 140),
                height: reduce ? 200 : (expanded ? 230 : 140),
                decoration: BoxDecoration(shape: BoxShape.circle, color: scheme.secondaryContainer),
                child: Center(
                  child: Text(_running ? s.t(key) : s.t('start'),
                      key: const ValueKey('breath-phase'), textAlign: TextAlign.center, style: Theme.of(context).textTheme.headlineSmall),
                ),
              ),
            ),
          ),
          if (reduce && _running) LinearProgressIndicator(value: (_tick + 1) / secs),
          const SizedBox(height: 16),
          FilledButton.icon(
            key: const ValueKey('breath-toggle'),
            onPressed: _toggle,
            icon: Icon(_running ? Icons.pause : Icons.play_arrow),
            label: Text(_running ? s.t('pause') : s.t('start')),
          ),
          if (_cycles > 0 || (_running == false && _tick > 0)) ...[
            const SizedBox(height: 24),
            if (_helped == null) ...[
              Text(s.t('didItHelp'), style: Theme.of(context).textTheme.titleMedium),
              const SizedBox(height: 8),
              Wrap(spacing: 12, children: [
                FilledButton.tonal(onPressed: () => _feedback(true), child: Text(s.t('yes'))),
                OutlinedButton(onPressed: () => _feedback(false), child: Text(s.t('no'))),
              ]),
            ] else
              Text(s.t('thanks')),
          ],
          const SizedBox(height: 28),
          Align(alignment: AlignmentDirectional.centerStart, child: Text(s.t('quietTitle'), style: Theme.of(context).textTheme.titleLarge)),
          Align(alignment: AlignmentDirectional.centerStart, child: Text(s.t('quietTapHint'))),
          const SizedBox(height: 8),
          for (final (q, icon, activity) in _quietIdeas)
            Card(
              child: ListTile(
                key: ValueKey('quiet-$q'),
                leading: Icon(icon),
                title: Text(s.t(q)),
                trailing: _done.contains(q)
                    ? Icon(Icons.check_circle, color: scheme.primary, semanticLabel: s.t('iDidIt'))
                    : const Icon(Icons.chevron_right),
                onTap: () => _openIdea(q, icon, activity),
              ),
            ),
          const SizedBox(height: 16),
          const Mascot(pose: 'calm', size: 100),
        ]),
      ),
    );
  }
}

/// One quiet idea as short numbered steps. "I did it" then asks whether it helped;
/// the sheet returns true/false (helped) or null (closed without finishing).
class _QuietIdeaSheet extends StatefulWidget {
  const _QuietIdeaSheet({required this.titleKey, required this.icon});
  final String titleKey;
  final IconData icon;

  @override
  State<_QuietIdeaSheet> createState() => _QuietIdeaSheetState();
}

class _QuietIdeaSheetState extends State<_QuietIdeaSheet> {
  bool _finished = false;

  @override
  Widget build(BuildContext context) {
    final s = S.of(context);
    final text = Theme.of(context).textTheme;
    final steps = s.t('${widget.titleKey}Steps').split('\n');
    return SafeArea(
      child: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(24, 0, 24, 24),
        child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Icon(widget.icon, size: 48, color: Theme.of(context).colorScheme.primary),
          const SizedBox(height: 8),
          Text(s.t(widget.titleKey), style: text.headlineSmall, textAlign: TextAlign.center),
          const SizedBox(height: 16),
          for (var i = 0; i < steps.length; i++)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 6),
              child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                CircleAvatar(radius: 14, child: Text('${i + 1}')),
                const SizedBox(width: 12),
                Expanded(child: Text(steps[i], style: text.titleMedium)),
              ]),
            ),
          const SizedBox(height: 20),
          if (!_finished) ...[
            FilledButton.icon(
              key: const ValueKey('quiet-done'),
              onPressed: () => setState(() => _finished = true),
              icon: const Icon(Icons.check),
              label: Text(s.t('iDidIt')),
            ),
            TextButton(onPressed: () => Navigator.of(context).pop(), child: Text(s.t('close'))),
          ] else ...[
            Text(s.t('didItHelp'), style: text.titleMedium, textAlign: TextAlign.center),
            const SizedBox(height: 8),
            Wrap(alignment: WrapAlignment.center, spacing: 12, children: [
              FilledButton.tonal(key: const ValueKey('quiet-helped'), onPressed: () => Navigator.of(context).pop(true), child: Text(s.t('yes'))),
              OutlinedButton(onPressed: () => Navigator.of(context).pop(false), child: Text(s.t('no'))),
            ]),
          ],
        ]),
      ),
    );
  }
}
