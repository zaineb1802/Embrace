import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/responsive.dart';
import '../../l10n/strings.dart';
import '../../models/models.dart';
import '../../state/providers.dart';
import '../widgets/common.dart';

/// Child onboarding / profile editor (caregiver only): basics, senses & triggers, calming
/// activities, trusted adults, consent. Vertical stepper so it works on phones and wide windows.
class ChildEditorScreen extends ConsumerStatefulWidget {
  const ChildEditorScreen({super.key, this.existing});
  final ChildProfile? existing;

  @override
  ConsumerState<ChildEditorScreen> createState() => _ChildEditorScreenState();
}

class _ChildEditorScreenState extends ConsumerState<ChildEditorScreen> {
  late final ChildProfile _p;
  late final TextEditingController _nick;
  late final TextEditingController _triggers;
  late final TextEditingController _emergency;
  final List<(TextEditingController, TextEditingController, TextEditingController)> _contactCtrls = [];
  int _step = 0;
  bool _saving = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    final e = widget.existing;
    _p = e == null
        ? ChildProfile(language: ref.read(settingsProvider).language)
        : ChildProfile.fromJson({
            'id': e.id, 'nickname': e.nickname, 'age_band': e.ageBand, 'language': e.language, 'communication_style': e.communicationStyle,
            'gender': e.gender,
            'sensory_preferences': [...e.sensory], 'known_triggers': [...e.triggers], 'calming_activities': [...e.calming],
            'trusted_contacts': e.contacts.map((c) => c.toJson()).toList(), 'emergency_number': e.emergencyNumber,
            'consent_profile': e.consentProfile, 'consent_memory': e.consentMemory, 'ui_preferences': {...e.ui},
          });
    _nick = TextEditingController(text: _p.nickname);
    _triggers = TextEditingController(text: _p.triggers.join('\n'));
    _emergency = TextEditingController(text: _p.emergencyNumber);
    if (_p.contacts.isEmpty) _p.contacts.add(TrustedContact(name: ''));
    for (final c in _p.contacts) {
      _contactCtrls.add((TextEditingController(text: c.name), TextEditingController(text: c.relation), TextEditingController(text: c.phone)));
    }
  }

  @override
  void dispose() {
    _nick.dispose();
    _triggers.dispose();
    _emergency.dispose();
    for (final c in _contactCtrls) {
      c.$1.dispose();
      c.$2.dispose();
      c.$3.dispose();
    }
    super.dispose();
  }

  void _collect() {
    _p.nickname = _nick.text.trim();
    _p.triggers = _triggers.text.split('\n').map((e) => e.trim()).where((e) => e.isNotEmpty).take(20).toList();
    _p.emergencyNumber = _emergency.text.trim().isEmpty ? '112' : _emergency.text.trim();
    for (var i = 0; i < _contactCtrls.length; i++) {
      _p.contacts[i]
        ..name = _contactCtrls[i].$1.text.trim()
        ..relation = _contactCtrls[i].$2.text.trim()
        ..phone = _contactCtrls[i].$3.text.trim();
    }
  }

  Future<void> _save() async {
    final s = S.of(context);
    _collect();
    if (_p.nickname.isEmpty) {
      setState(() {
        _step = 0;
        _error = '${s.t('nickname')}: ${s.t('required')}';
      });
      return;
    }
    if (!_p.consentProfile) {
      setState(() {
        _step = 4;
        _error = s.t('consentRequired');
      });
      return;
    }
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await ref.read(caregiverApiProvider).saveChild(_p);
      ref.invalidate(childrenProvider);
      if (mounted) Navigator.of(context).pop();
    } catch (e) {
      if (mounted) setState(() => _error = errorText(s, e));
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  Widget _chips(List<String> options, List<String> selected, String Function(String) label) => Wrap(
        spacing: 8,
        runSpacing: 8,
        children: [
          for (final o in options)
            FilterChip(
              label: Text(label(o)),
              selected: selected.contains(o),
              onSelected: (v) => setState(() => v ? selected.add(o) : selected.remove(o)),
            ),
        ],
      );

  @override
  Widget build(BuildContext context) {
    final s = S.of(context);
    final steps = <Step>[
      Step(
        title: Text(s.t('stepBasics')),
        isActive: _step >= 0,
        content: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          TextField(key: const ValueKey('child-nickname'), controller: _nick, maxLength: 40, decoration: InputDecoration(labelText: s.t('nickname'))),
          const SizedBox(height: 8),
          Text(s.t('ageBand')),
          Wrap(spacing: 8, children: [
            for (final a in ageBands) ChoiceChip(label: Text(a), selected: _p.ageBand == a, onSelected: (_) => setState(() => _p.ageBand = a)),
          ]),
          const SizedBox(height: 12),
          Text(s.t('genderLabel')),
          Wrap(spacing: 8, runSpacing: 8, children: [
            for (final g in genders)
              ChoiceChip(
                key: ValueKey('gender-$g'),
                label: Text(s.t('gender_$g')),
                selected: _p.gender == g,
                onSelected: (_) => setState(() => _p.gender = g),
              ),
          ]),
          Text(s.t('genderHint'), style: Theme.of(context).textTheme.bodySmall),
          const SizedBox(height: 12),
          Text(s.t('language')),
          Wrap(spacing: 8, children: [
            ChoiceChip(label: const Text('English'), selected: _p.language == 'en', onSelected: (_) => setState(() => _p.language = 'en')),
            ChoiceChip(label: const Text('العربية'), selected: _p.language == 'ar', onSelected: (_) => setState(() => _p.language = 'ar')),
          ]),
          const SizedBox(height: 12),
          Text(s.t('commStyle')),
          Wrap(spacing: 8, runSpacing: 8, children: [
            for (final c in commStyles)
              ChoiceChip(label: Text(s.t('cs_$c')), selected: _p.communicationStyle == c, onSelected: (_) => setState(() => _p.communicationStyle = c)),
          ]),
          const SizedBox(height: 8),
          SwitchListTile(
            key: const ValueKey('voice-input'),
            contentPadding: EdgeInsets.zero,
            title: Text(s.t('voiceInput')),
            subtitle: Text(s.t('voiceInputHint')),
            value: _p.ui['voice_input'] != false,
            onChanged: (v) => setState(() => _p.ui['voice_input'] = v),
          ),
        ]),
      ),
      Step(
        title: Text(s.t('stepSensory')),
        isActive: _step >= 1,
        content: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Text(s.t('sensoryPrefs')),
          const SizedBox(height: 8),
          _chips(sensoryOptions, _p.sensory, s.sensory),
          const SizedBox(height: 16),
          TextField(controller: _triggers, minLines: 2, maxLines: 6, decoration: InputDecoration(labelText: s.t('triggers'))),
        ]),
      ),
      Step(title: Text(s.t('stepCalming')), isActive: _step >= 2, content: _chips(calmingOptions, _p.calming, s.calming)),
      Step(
        title: Text(s.t('stepContacts')),
        isActive: _step >= 3,
        content: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          for (var i = 0; i < _contactCtrls.length; i++)
            Padding(
              padding: const EdgeInsets.only(bottom: 12),
              child: Card(
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Column(children: [
                    TextField(controller: _contactCtrls[i].$1, maxLength: 40, decoration: InputDecoration(labelText: s.t('contactName'))),
                    TextField(controller: _contactCtrls[i].$2, maxLength: 30, decoration: InputDecoration(labelText: s.t('contactRelation'))),
                    TextField(controller: _contactCtrls[i].$3, keyboardType: TextInputType.phone, maxLength: 20, decoration: InputDecoration(labelText: s.t('contactPhone'))),
                    CheckboxListTile(
                      value: _p.contacts[i].notify,
                      onChanged: (v) => setState(() => _p.contacts[i].notify = v ?? false),
                      title: Text(s.t('contactNotify')),
                      controlAffinity: ListTileControlAffinity.leading,
                      contentPadding: EdgeInsets.zero,
                    ),
                  ]),
                ),
              ),
            ),
          if (_contactCtrls.length < 6)
            OutlinedButton.icon(
              onPressed: () => setState(() {
                _p.contacts.add(TrustedContact(name: ''));
                _contactCtrls.add((TextEditingController(), TextEditingController(), TextEditingController()));
              }),
              icon: const Icon(Icons.add),
              label: Text(s.t('addContact')),
            ),
          const SizedBox(height: 12),
          TextField(controller: _emergency, keyboardType: TextInputType.phone, maxLength: 16, decoration: InputDecoration(labelText: s.t('emergencyNumber'))),
        ]),
      ),
      Step(
        title: Text(s.t('stepConsent')),
        isActive: _step >= 4,
        content: Column(children: [
          CheckboxListTile(
            key: const ValueKey('consent-profile'),
            value: _p.consentProfile,
            onChanged: (v) => setState(() => _p.consentProfile = v ?? false),
            title: Text(s.t('consentProfile')),
            controlAffinity: ListTileControlAffinity.leading,
          ),
          CheckboxListTile(
            key: const ValueKey('consent-memory'),
            value: _p.consentMemory,
            onChanged: (v) => setState(() => _p.consentMemory = v ?? false),
            title: Text(s.t('consentMemory')),
            controlAffinity: ListTileControlAffinity.leading,
          ),
        ]),
      ),
    ];

    return Scaffold(
      appBar: AppBar(title: Text(s.t('profileTitle'))),
      body: SafeArea(
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 760),
            child: Column(children: [
              Expanded(
                child: Stepper(
                  currentStep: _step,
                  onStepTapped: (i) => setState(() => _step = i),
                  onStepContinue: _step < steps.length - 1 ? () => setState(() => _step++) : _save,
                  onStepCancel: _step > 0 ? () => setState(() => _step--) : null,
                  controlsBuilder: (context, d) => Padding(
                    padding: const EdgeInsets.only(top: 12),
                    child: Wrap(spacing: 8, children: [
                      FilledButton(
                        key: ValueKey('step-continue-${d.stepIndex}'),
                        onPressed: _saving ? null : d.onStepContinue,
                        child: Text(d.stepIndex == steps.length - 1 ? s.t('saveProfile') : s.t('next')),
                      ),
                      if (d.onStepCancel != null) TextButton(onPressed: d.onStepCancel, child: Text(s.t('previous'))),
                    ]),
                  ),
                  steps: steps,
                ),
              ),
              if (_error != null)
                Padding(
                  padding: EdgeInsets.symmetric(horizontal: layoutSizeOf(context) == LayoutSize.compact ? 16 : 32, vertical: 8),
                  child: Text(_error!, key: const ValueKey('editor-error'), style: TextStyle(color: Theme.of(context).colorScheme.error)),
                ),
            ]),
          ),
        ),
      ),
    );
  }
}
