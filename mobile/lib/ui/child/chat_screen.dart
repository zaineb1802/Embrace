import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/responsive.dart';
import '../../l10n/strings.dart';
import '../../models/models.dart';
import '../../services/speech_input.dart';
import '../../state/providers.dart';
import 'calm_screen.dart';
import 'help_screen.dart';
import 'story_screen.dart';

/// Personalised chat with Buddy. Safety replies jump straight to the help screen.
class ChatScreen extends ConsumerStatefulWidget {
  const ChatScreen({super.key, this.autoStart = false});
  final bool autoStart;

  @override
  ConsumerState<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends ConsumerState<ChatScreen> {
  final _input = TextEditingController();
  final _scroll = ScrollController();
  final _focus = FocusNode();
  bool _listening = false;

  @override
  void initState() {
    super.initState();
    if (widget.autoStart) WidgetsBinding.instance.addPostFrameCallback((_) => _send(''));
  }

  @override
  void dispose() {
    if (_listening) ref.read(speechInputProvider).stop();
    _input.dispose();
    _scroll.dispose();
    _focus.dispose();
    super.dispose();
  }

  /// Speech fills the text box; the child checks it and presses Send (same safety path as typing).
  Future<void> _toggleListening() async {
    final s = S.of(context);
    final speech = ref.read(speechInputProvider);
    if (_listening) {
      await speech.stop();
      if (mounted) setState(() => _listening = false);
      return;
    }
    final before = _input.text.trim();
    setState(() => _listening = true);
    final result = await speech.start(
      lang: ref.read(settingsProvider).language,
      onResult: (text, _) {
        if (!mounted) return;
        final joined = before.isEmpty ? text : '$before $text';
        _input.value = TextEditingValue(text: joined, selection: TextSelection.collapsed(offset: joined.length));
      },
      onDone: () {
        if (mounted) setState(() => _listening = false);
      },
    );
    if (!mounted || result == SpeechStart.listening) return;
    setState(() => _listening = false);
    ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(s.t(result == SpeechStart.languageMissing ? 'voiceLangMissing' : 'voiceUnavailable'))));
  }

  Future<void> _send(String text) async {
    final s = S.of(context);
    if (ref.read(chatProvider).sending) return;
    if (_listening) {
      await ref.read(speechInputProvider).stop();
      if (mounted) setState(() => _listening = false);
    }
    _input.clear();
    final reply = await ref.read(chatProvider.notifier).send(text, lang: ref.read(settingsProvider).language, offlineText: s.t('offlineReply'), expiredText: s.t('childSessionExpired'));
    if (!mounted) return;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scroll.hasClients) _scroll.animateTo(_scroll.position.maxScrollExtent, duration: const Duration(milliseconds: 200), curve: Curves.easeOut);
    });
    if (reply.isSafety) {
      Navigator.of(context).push(MaterialPageRoute(builder: (_) => HelpScreen(reply: reply)));
    } else {
      _focus.requestFocus();
    }
  }

  void _suggestion(String id) {
    switch (id) {
      case 'calm':
        Navigator.of(context).push(MaterialPageRoute(builder: (_) => CalmScreen(emotion: ref.read(chatProvider).emotion)));
      case 'story':
        Navigator.of(context).push(MaterialPageRoute(builder: (_) => const StoryScreen()));
      case 'help':
        Navigator.of(context).push(MaterialPageRoute(builder: (_) => const HelpScreen(requestHelp: true)));
      default:
        _focus.requestFocus();
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = S.of(context);
    final chat = ref.watch(chatProvider);
    final last = chat.messages.where((m) => !m.fromChild).lastOrNull?.reply;
    // Caregiver can turn the microphone off per child (profile → voice input).
    final voiceAllowed = ref.watch(childSelfProvider).value?.ui['voice_input'] != false;
    return Scaffold(
      appBar: AppBar(title: Text(s.t('chatTitle'))),
      body: SafeArea(
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 760),
            child: Column(children: [
              if (chat.emotion != null)
                Padding(
                  padding: const EdgeInsets.all(8),
                  child: Chip(avatar: Text(emotionEmoji[chat.emotion] ?? ''), label: Text(s.emotion(chat.emotion!))),
                ),
              Expanded(
                child: ListView.builder(
                  controller: _scroll,
                  padding: EdgeInsets.symmetric(horizontal: layoutSizeOf(context) == LayoutSize.compact ? 12 : 24, vertical: 8),
                  itemCount: chat.messages.length + (chat.sending ? 1 : 0),
                  itemBuilder: (context, i) {
                    if (i == chat.messages.length) {
                      return _Bubble(text: s.t('buddyThinking'), fromChild: false, muted: true);
                    }
                    final m = chat.messages[i];
                    return _Bubble(text: m.text, fromChild: m.fromChild, safety: m.reply?.isSafety ?? false);
                  },
                ),
              ),
              if (last != null && !chat.sending)
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 12),
                  child: Wrap(spacing: 8, runSpacing: 8, alignment: WrapAlignment.center, children: [
                    for (final id in last.suggestions)
                      ActionChip(key: ValueKey('sug-$id'), label: Text(s.suggestion(id)), onPressed: () => _suggestion(id)),
                  ]),
                ),
              Padding(
                padding: const EdgeInsets.all(12),
                child: Row(children: [
                  Expanded(
                    child: TextField(
                      key: const ValueKey('chat-input'),
                      controller: _input,
                      focusNode: _focus,
                      maxLength: 500,
                      minLines: 1,
                      maxLines: 4,
                      textInputAction: TextInputAction.send,
                      decoration: InputDecoration(hintText: _listening ? s.t('listening') : s.t('typeHere'), counterText: ''),
                      onSubmitted: _send, // Enter sends on Windows; IME "send" on Android
                    ),
                  ),
                  if (voiceAllowed) ...[
                    const SizedBox(width: 8),
                    IconButton.filledTonal(
                      key: const ValueKey('chat-mic'),
                      tooltip: _listening ? s.t('stopListening') : s.t('speak'),
                      iconSize: 28,
                      isSelected: _listening,
                      onPressed: chat.sending ? null : _toggleListening,
                      icon: const Icon(Icons.mic_none),
                      selectedIcon: const Icon(Icons.stop_circle_outlined),
                    ),
                  ],
                  const SizedBox(width: 8),
                  IconButton.filled(
                    key: const ValueKey('chat-send'),
                    tooltip: s.t('send'),
                    iconSize: 28,
                    onPressed: chat.sending ? null : () => _send(_input.text),
                    icon: const Icon(Icons.send), // mirrors automatically in RTL
                  ),
                ]),
              ),
            ]),
          ),
        ),
      ),
    );
  }
}

class _Bubble extends StatelessWidget {
  const _Bubble({required this.text, required this.fromChild, this.muted = false, this.safety = false});
  final String text;
  final bool fromChild;
  final bool muted;
  final bool safety;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final color = safety ? scheme.errorContainer : (fromChild ? scheme.primaryContainer : scheme.surfaceContainerHighest);
    // AlignmentDirectional flips automatically in RTL (Arabic).
    return Align(
      alignment: fromChild ? AlignmentDirectional.centerEnd : AlignmentDirectional.centerStart,
      child: ConstrainedBox(
        constraints: BoxConstraints(maxWidth: MediaQuery.sizeOf(context).width * 0.8 > 560 ? 560 : MediaQuery.sizeOf(context).width * 0.8),
        child: Container(
          margin: const EdgeInsets.symmetric(vertical: 6),
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
          decoration: BoxDecoration(color: color, borderRadius: BorderRadius.circular(16)),
          child: Text(text, style: TextStyle(fontSize: 17, fontStyle: muted ? FontStyle.italic : FontStyle.normal)),
        ),
      ),
    );
  }
}
