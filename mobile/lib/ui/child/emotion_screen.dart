import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/responsive.dart';
import '../../l10n/strings.dart';
import '../../models/models.dart';
import '../../state/providers.dart';
import '../widgets/common.dart';
import 'chat_screen.dart';

/// Emotion selection: large picture cards; columns adapt to phone / window width.
class EmotionScreen extends ConsumerWidget {
  const EmotionScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = S.of(context);
    final lowStim = ref.watch(settingsProvider).lowStimulation;
    return Scaffold(
      appBar: AppBar(title: Text(s.t('pickFeeling'))),
      body: PageBody(
        maxWidth: 980,
        child: LayoutBuilder(builder: (context, c) {
          final cols = cardColumnsFor(c.maxWidth);
          return GridView.count(
            key: ValueKey('emotion-grid-$cols'),
            crossAxisCount: cols,
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            mainAxisSpacing: 12,
            crossAxisSpacing: 12,
            childAspectRatio: 0.95,
            children: [
              for (final id in emotionIds)
                EmotionCard(
                  id: id,
                  lowStimulation: lowStim,
                  onTap: () {
                    ref.read(chatProvider.notifier).startWithEmotion(id);
                    ref.read(childApiProvider).checkin(id).catchError((_) {});
                    Navigator.of(context).pushReplacement(MaterialPageRoute(builder: (_) => const ChatScreen(autoStart: true)));
                  },
                ),
            ],
          );
        }),
      ),
    );
  }
}
