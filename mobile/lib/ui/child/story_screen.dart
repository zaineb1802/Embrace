import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/responsive.dart';
import '../../l10n/strings.dart';
import '../../models/models.dart';
import '../../state/providers.dart';
import '../widgets/common.dart';

/// Social-story practice: choose scenario + calm plan → pages → practice question.
class StoryScreen extends ConsumerStatefulWidget {
  const StoryScreen({super.key});

  @override
  ConsumerState<StoryScreen> createState() => _StoryScreenState();
}

class _StoryScreenState extends ConsumerState<StoryScreen> {
  String _scenario = storyScenarios.first;
  String? _strategy;
  Story? _story;
  bool _loading = false;
  String? _error;
  int _page = 0;
  int? _picked;

  Future<void> _make() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final story = await ref.read(childApiProvider).story(
            scenario: _scenario,
            strategy: _strategy,
            emotion: ref.read(chatProvider).emotion,
            lang: ref.read(settingsProvider).language,
          );
      setState(() {
        _story = story;
        _page = 0;
        _picked = null;
      });
    } catch (e) {
      setState(() => _error = errorText(S.of(context), e));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = S.of(context);
    final story = _story;
    return Scaffold(
      appBar: AppBar(title: Text(story?.title ?? s.t('story'))),
      body: PageBody(maxWidth: 720, child: story == null ? _setup(s) : _reader(s, story)),
    );
  }

  Widget _setup(S s) {
    final calming = ref.watch(childSelfProvider).value?.calming ?? const ['breathing'];
    _strategy ??= calming.isNotEmpty ? calming.first : 'breathing';
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Text(s.t('storyPick'), style: Theme.of(context).textTheme.titleLarge),
      const SizedBox(height: 8),
      RadioGroup<String>(
        groupValue: _scenario,
        onChanged: (v) => setState(() => _scenario = v ?? _scenario),
        child: Column(children: [for (final sc in storyScenarios) RadioListTile<String>(value: sc, title: Text(s.scenario(sc)))]),
      ),
      const SizedBox(height: 12),
      Text(s.t('strategyLabel'), style: Theme.of(context).textTheme.titleMedium),
      const SizedBox(height: 8),
      Wrap(spacing: 8, runSpacing: 8, children: [
        for (final c in {...calming, 'breathing', 'squeeze', 'headphones'})
          ChoiceChip(label: Text(s.calming(c)), selected: _strategy == c, onSelected: (_) => setState(() => _strategy = c)),
      ]),
      const SizedBox(height: 20),
      FilledButton.icon(
        key: const ValueKey('make-story'),
        onPressed: _loading ? null : _make,
        icon: _loading ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2)) : const Icon(Icons.auto_stories),
        label: Text(s.t('makeStory')),
      ),
      if (_error != null) Padding(padding: const EdgeInsets.only(top: 12), child: Text(_error!)),
    ]);
  }

  Widget _reader(S s, Story story) {
    final onPractice = _page >= story.pages.length;
    if (!onPractice) {
      return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        const Center(child: Mascot(pose: 'read', size: 110)),
        const SizedBox(height: 16),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: Text(story.pages[_page], key: const ValueKey('story-page'), style: Theme.of(context).textTheme.headlineSmall, textAlign: TextAlign.center),
          ),
        ),
        const SizedBox(height: 8),
        Text(s.t('page').fill({'n': _page + 1, 'total': story.pages.length}), textAlign: TextAlign.center),
        const SizedBox(height: 16),
        Row(children: [
          if (_page > 0) Expanded(child: OutlinedButton(onPressed: () => setState(() => _page--), child: Text(s.t('previous')))),
          if (_page > 0) const SizedBox(width: 12),
          Expanded(
            child: FilledButton(
              key: const ValueKey('story-next'),
              onPressed: () => setState(() => _page++),
              child: Text(_page == story.pages.length - 1 ? s.t('practice') : s.t('next')),
            ),
          ),
        ]),
      ]);
    }
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Text(story.question, style: Theme.of(context).textTheme.headlineSmall),
      const SizedBox(height: 12),
      for (var i = 0; i < story.options.length; i++)
        Padding(
          padding: const EdgeInsets.only(bottom: 8),
          child: OutlinedButton(
            style: OutlinedButton.styleFrom(
              backgroundColor: _picked == i ? (story.options[i].good ? const Color(0xFFDDF3EA) : const Color(0xFFFDE7E4)) : null,
              alignment: AlignmentDirectional.centerStart,
              padding: const EdgeInsets.all(16),
            ),
            onPressed: () => setState(() => _picked = i),
            child: Text(story.options[i].text, style: const TextStyle(fontSize: 17)),
          ),
        ),
      if (_picked != null) ...[
        const SizedBox(height: 8),
        Text(story.options[_picked!].feedback, style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 16),
        FilledButton(
          onPressed: () {
            ref.read(childApiProvider).feedback('story', story.options[_picked!].good).catchError((_) {});
            setState(() => _story = null);
          },
          child: Text(s.t('back')),
        ),
      ],
    ]);
  }
}
