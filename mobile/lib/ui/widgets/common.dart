import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../l10n/strings.dart';
import '../../models/models.dart';
import '../../services/api_client.dart';
import '../../state/providers.dart';

/// Character image from the MVP (assets/mascot). Falls back to an icon if the asset is missing.
class Mascot extends StatelessWidget {
  const Mascot({super.key, this.pose = 'hello', this.size = 96});
  final String pose;
  final double size;

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
        child: Image.asset('assets/mascot/$pose.png', width: size, height: size, fit: BoxFit.contain,
            errorBuilder: (_, _, _) => Icon(Icons.favorite, size: size * 0.6, color: Theme.of(context).colorScheme.primary)),
      );
}

/// Large, high-contrast action tile used on the child home screen.
class BigActionCard extends StatelessWidget {
  const BigActionCard({super.key, required this.icon, required this.title, required this.subtitle, required this.onTap, this.color, this.danger = false});
  final IconData icon;
  final String title;
  final String subtitle;
  final VoidCallback onTap;
  final Color? color;
  final bool danger;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final bg = danger ? scheme.errorContainer : (color ?? scheme.primaryContainer);
    return Semantics(
      button: true,
      label: '$title. $subtitle',
      child: Material(
        color: bg,
        borderRadius: BorderRadius.circular(20),
        child: InkWell(
          borderRadius: BorderRadius.circular(20),
          onTap: onTap,
          child: ConstrainedBox(
            constraints: const BoxConstraints(minHeight: 96),
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Row(children: [
                Icon(icon, size: 40, color: danger ? scheme.onErrorContainer : scheme.onPrimaryContainer),
                const SizedBox(width: 16),
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
                    Text(title, style: Theme.of(context).textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w700)),
                    const SizedBox(height: 4),
                    Text(subtitle, style: Theme.of(context).textTheme.bodyMedium),
                  ]),
                ),
              ]),
            ),
          ),
        ),
      ),
    );
  }
}

class EmotionCard extends StatelessWidget {
  const EmotionCard({super.key, required this.id, required this.onTap, this.lowStimulation = false});
  final String id;
  final VoidCallback onTap;
  final bool lowStimulation;

  @override
  Widget build(BuildContext context) {
    final s = S.of(context);
    final color = lowStimulation ? const Color(0xFFE9E9E9) : Color(emotionColor[id] ?? 0xFFEEEEEE);
    return Semantics(
      button: true,
      label: s.emotion(id),
      child: Material(
        key: ValueKey('emotion-$id'),
        color: color,
        borderRadius: BorderRadius.circular(18),
        child: InkWell(
          borderRadius: BorderRadius.circular(18),
          onTap: onTap,
          child: Padding(
            padding: const EdgeInsets.all(8),
            // Scales down instead of overflowing on narrow phones or with "Bigger text".
            child: Center(
              child: FittedBox(
                fit: BoxFit.scaleDown,
                child: Column(mainAxisSize: MainAxisSize.min, children: [
                  ExcludeSemantics(child: Text(emotionEmoji[id] ?? '🙂', style: const TextStyle(fontSize: 40))),
                  const SizedBox(height: 6),
                  Text(s.emotion(id), textAlign: TextAlign.center,
                      style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w600)),
                ]),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// Renders an AsyncValue with consistent loading / error / retry UI.
class AsyncBody<T> extends StatelessWidget {
  const AsyncBody({super.key, required this.value, required this.data, this.onRetry});
  final AsyncValue<T> value;
  final Widget Function(T) data;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) {
    final s = S.of(context);
    return value.when(
      data: data,
      loading: () => Padding(padding: const EdgeInsets.all(32), child: Center(child: Semantics(label: s.t('loading'), child: const CircularProgressIndicator()))),
      error: (e, _) => Padding(
        padding: const EdgeInsets.all(24),
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          Text(errorText(s, e), textAlign: TextAlign.center),
          if (onRetry != null) ...[const SizedBox(height: 12), OutlinedButton(onPressed: onRetry, child: Text(s.t('retry')))],
        ]),
      ),
    );
  }
}

String errorText(S s, Object e) {
  if (e is ApiException) {
    if (e.isNetwork) return '${s.t('notConnected')} (${s.t('settings')} → ${s.t('serverUrl')})';
    return e.message;
  }
  return s.t('errorGeneric');
}

Future<bool> confirmDialog(BuildContext context, String message, {String? confirmLabel}) async {
  final s = S.of(context);
  final ok = await showDialog<bool>(
    context: context,
    builder: (c) => AlertDialog(
      content: Text(message),
      actions: [
        TextButton(onPressed: () => Navigator.pop(c, false), child: Text(s.t('cancel'))),
        FilledButton(onPressed: () => Navigator.pop(c, true), child: Text(confirmLabel ?? s.t('save'))),
      ],
    ),
  );
  return ok ?? false;
}

void showSnack(BuildContext context, String text) =>
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text), behavior: SnackBarBehavior.floating));

/// App bar action that opens Settings (language, server URL, accessibility).
class SettingsAction extends ConsumerWidget {
  const SettingsAction({super.key, required this.builder});
  final WidgetBuilder builder;

  @override
  Widget build(BuildContext context, WidgetRef ref) => IconButton(
        tooltip: S.of(context).t('settings'),
        icon: const Icon(Icons.settings_outlined),
        onPressed: () => Navigator.of(context).push(MaterialPageRoute(builder: builder)),
      );
}

/// Toggles English / Arabic.
class LanguageToggle extends ConsumerWidget {
  const LanguageToggle({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final lang = ref.watch(settingsProvider).language;
    return TextButton(
      key: const ValueKey('lang-toggle'),
      onPressed: () => ref.read(settingsProvider.notifier).setLanguage(lang == 'ar' ? 'en' : 'ar'),
      child: Text(lang == 'ar' ? 'English' : 'العربية'),
    );
  }
}
