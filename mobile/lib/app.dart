import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'core/theme.dart';
import 'state/providers.dart';
import 'ui/caregiver/dashboard_screen.dart';
import 'ui/child/child_home_screen.dart';
import 'ui/start_screen.dart';

class EmbraceApp extends ConsumerWidget {
  const EmbraceApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final settings = ref.watch(settingsProvider);
    final session = ref.watch(sessionProvider);
    final Widget home = session.isChildMode
        ? const ChildHomeScreen()
        : session.isCaregiver
            ? const DashboardScreen()
            : const StartScreen();
    return MaterialApp(
      title: 'Embrace',
      debugShowCheckedModeBanner: false,
      theme: buildTheme(lowStimulation: settings.lowStimulation, largeText: settings.largeText),
      locale: Locale(settings.language),
      supportedLocales: const [Locale('en'), Locale('ar')],
      // material_ui ships Material + Cupertino + Widgets localizations (incl. RTL for Arabic).
      localizationsDelegates: GlobalMaterialLocalizations.delegates,
      // Escape = back on Windows (keyboard users); harmless on Android.
      shortcuts: {...WidgetsApp.defaultShortcuts, const SingleActivator(LogicalKeyboardKey.escape): const DismissIntent()},
      builder: (context, child) {
        final mq = MediaQuery.of(context);
        final scale = settings.largeText ? 1.25 : 1.0;
        return MediaQuery(
          data: mq.copyWith(
            textScaler: TextScaler.linear((mq.textScaler.scale(1.0) * scale).clamp(1.0, 2.0)),
            disableAnimations: settings.reducedMotion || mq.disableAnimations,
          ),
          child: Actions(
            actions: {DismissIntent: _PopAction()},
            child: child ?? const SizedBox.shrink(),
          ),
        );
      },
      home: KeyedSubtree(key: ValueKey('${session.isChildMode}-${session.isCaregiver}'), child: home),
    );
  }
}

class _PopAction extends Action<DismissIntent> {
  @override
  Object? invoke(DismissIntent intent) {
    final nav = WidgetsBinding.instance.focusManager.primaryFocus?.context;
    if (nav != null) Navigator.maybeOf(nav)?.maybePop();
    return null;
  }
}
