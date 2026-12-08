/// Plain data models mirroring the backend schemas (backend/app/schemas.py).
library;

const emotionIds = ['happy', 'calm', 'sad', 'angry', 'worried', 'scared', 'overwhelmed', 'lonely', 'confused'];
const emotionEmoji = {
  'happy': '😊', 'calm': '😌', 'sad': '😢', 'angry': '😠', 'worried': '😟',
  'scared': '😨', 'overwhelmed': '🙉', 'lonely': '🥺', 'confused': '🤔',
};
const emotionColor = {
  'happy': 0xFFFFE08A, 'calm': 0xFFBDE7D9, 'sad': 0xFFB9D3F5, 'angry': 0xFFF7B9A8, 'worried': 0xFFE2D3F3,
  'scared': 0xFFD9DCE3, 'overwhelmed': 0xFFFFD0B0, 'lonely': 0xFFCFE3F0, 'confused': 0xFFEDE6C8,
};
const ageBands = ['4-6', '7-9', '10-12', '13-15'];
const genders = ['boy', 'girl', 'unspecified'];
const commStyles = ['short_literal', 'visual_supported', 'yes_no_choices', 'detailed'];
const sensoryOptions = [
  'sound_sensitive', 'light_sensitive', 'touch_sensitive', 'crowd_sensitive', 'smell_sensitive',
  'likes_deep_pressure', 'likes_movement', 'likes_quiet', 'likes_music', 'prefers_low_stimulation',
];
const calmingOptions = [
  'breathing', 'headphones', 'quiet_corner', 'squeeze', 'counting', 'music', 'drawing', 'movement',
  'weighted_blanket', 'favourite_topic', 'fidget', 'hug_trusted_adult',
];
const storyScenarios = ['join-game', 'loud-lunch', 'plans-change', 'new-place', 'waiting-turn'];

List<String> _strings(dynamic v) => (v as List? ?? const []).map((e) => '$e').toList();

class TrustedContact {
  TrustedContact({required this.name, this.relation = '', this.phone = '', this.notify = false});
  String name;
  String relation;
  String phone;
  bool notify;

  factory TrustedContact.fromJson(Map<String, dynamic> j) => TrustedContact(
        name: j['name'] as String? ?? '',
        relation: j['relation'] as String? ?? '',
        phone: j['phone'] as String? ?? '',
        notify: j['notify'] as bool? ?? false,
      );

  Map<String, dynamic> toJson() => {'name': name, 'relation': relation, 'phone': phone, 'notify': notify};
}

class ChildProfile {
  ChildProfile({
    this.id = '',
    this.nickname = '',
    this.ageBand = '7-9',
    this.language = 'en',
    this.communicationStyle = 'short_literal',
    this.gender = 'unspecified',
    List<String>? sensory,
    List<String>? triggers,
    List<String>? calming,
    List<TrustedContact>? contacts,
    this.emergencyNumber = '112',
    this.consentProfile = false,
    this.consentMemory = false,
    Map<String, dynamic>? ui,
  })  : sensory = sensory ?? [],
        triggers = triggers ?? [],
        calming = calming ?? [],
        contacts = contacts ?? [],
        ui = ui ?? {};

  String id;
  String nickname;
  String ageBand;
  String language;
  String communicationStyle;
  /// boy | girl | unspecified: how stories (he/she/name) and Arabic replies refer to the child.
  String gender;
  List<String> sensory;
  List<String> triggers;
  List<String> calming;
  List<TrustedContact> contacts;
  String emergencyNumber;
  bool consentProfile;
  bool consentMemory;
  Map<String, dynamic> ui;

  factory ChildProfile.fromJson(Map<String, dynamic> j) => ChildProfile(
        id: j['id'] as String? ?? '',
        nickname: j['nickname'] as String? ?? '',
        ageBand: j['age_band'] as String? ?? '7-9',
        language: j['language'] as String? ?? 'en',
        communicationStyle: j['communication_style'] as String? ?? 'short_literal',
        gender: genders.contains(j['gender']) ? j['gender'] as String : 'unspecified',
        sensory: _strings(j['sensory_preferences']),
        triggers: _strings(j['known_triggers']),
        calming: _strings(j['calming_activities']),
        contacts: (j['trusted_contacts'] as List? ?? const [])
            .map((e) => TrustedContact.fromJson(Map<String, dynamic>.from(e as Map)))
            .toList(),
        emergencyNumber: j['emergency_number'] as String? ?? '112',
        consentProfile: j['consent_profile'] as bool? ?? true,
        consentMemory: j['consent_memory'] as bool? ?? false,
        ui: Map<String, dynamic>.from(j['ui_preferences'] as Map? ?? {}),
      );

  Map<String, dynamic> toJson() => {
        'nickname': nickname.trim(),
        'age_band': ageBand,
        'language': language,
        'communication_style': communicationStyle,
        'gender': gender,
        'sensory_preferences': sensory,
        'known_triggers': triggers,
        'calming_activities': calming,
        'trusted_contacts': contacts.where((c) => c.name.trim().isNotEmpty).map((c) => c.toJson()).toList(),
        'ui_preferences': {
          'low_stimulation': ui['low_stimulation'] ?? false,
          'reduced_motion': ui['reduced_motion'] ?? false,
          'large_text': ui['large_text'] ?? false,
        },
        'emergency_number': emergencyNumber.trim(),
        'consent_profile': consentProfile,
        'consent_memory': consentMemory,
      };
}

class SafetyGuidance {
  SafetyGuidance({required this.steps, required this.adults, required this.emergency, this.emergencyText, this.emergencyNumber});
  final List<String> steps;
  final List<TrustedContact> adults;
  final bool emergency;
  final String? emergencyText;
  final String? emergencyNumber;

  factory SafetyGuidance.fromJson(Map<String, dynamic> j) => SafetyGuidance(
        steps: _strings(j['steps']),
        adults: (j['trusted_adults'] as List? ?? const [])
            .map((e) => TrustedContact.fromJson(Map<String, dynamic>.from(e as Map)))
            .toList(),
        emergency: j['emergency'] as bool? ?? false,
        emergencyText: j['emergency_text'] as String?,
        emergencyNumber: j['emergency_number'] as String?,
      );
}

class ChatReply {
  ChatReply({
    required this.mode,
    required this.message,
    required this.suggestions,
    required this.safetyLevel,
    this.categories = const [],
    this.guidance,
    this.alertId,
  });
  final String mode; // ai | fallback | safety
  final String message;
  final List<String> suggestions;
  final String safetyLevel;
  final List<String> categories;
  final SafetyGuidance? guidance;
  final String? alertId;

  bool get isSafety => mode == 'safety';

  factory ChatReply.fromJson(Map<String, dynamic> j) {
    final safety = Map<String, dynamic>.from(j['safety'] as Map? ?? {});
    return ChatReply(
      mode: j['mode'] as String? ?? 'fallback',
      message: j['message'] as String? ?? '',
      suggestions: _strings(j['suggestions']),
      safetyLevel: safety['level'] as String? ?? 'none',
      categories: _strings(safety['categories']),
      guidance: j['guidance'] == null ? null : SafetyGuidance.fromJson(Map<String, dynamic>.from(j['guidance'] as Map)),
      alertId: j['alert_id'] as String?,
    );
  }
}

class ChatMessage {
  ChatMessage({required this.fromChild, required this.text, this.reply});
  final bool fromChild;
  final String text;
  final ChatReply? reply;
}

class StoryOption {
  StoryOption(this.text, this.good, this.feedback);
  final String text;
  final bool good;
  final String feedback;
}

class Story {
  Story({required this.title, required this.pages, required this.question, required this.options});
  final String title;
  final List<String> pages;
  final String question;
  final List<StoryOption> options;

  factory Story.fromJson(Map<String, dynamic> j) => Story(
        title: j['title'] as String? ?? '',
        pages: _strings(j['pages']),
        question: j['practice_q'] as String? ?? '',
        options: (j['options'] as List? ?? const [])
            .map((e) => Map<String, dynamic>.from(e as Map))
            .map((o) => StoryOption(o['text'] as String? ?? '', o['good'] as bool? ?? false, o['fb'] as String? ?? ''))
            .toList(),
      );
}

class SafetyAlert {
  SafetyAlert({
    required this.id,
    required this.childId,
    required this.level,
    required this.categories,
    required this.status,
    required this.createdAt,
    this.excerpt,
    this.childNickname,
    this.source = 'chat',
    this.deliveries = const [],
  });
  final String id;
  final String childId;
  final String level;
  final List<String> categories;
  final String status;
  final DateTime createdAt;
  final String? excerpt;
  final String? childNickname;
  final String source;
  final List<Map<String, dynamic>> deliveries;

  bool get isOpen => status == 'open';

  factory SafetyAlert.fromJson(Map<String, dynamic> j) => SafetyAlert(
        id: j['id'] as String,
        childId: j['child_id'] as String? ?? '',
        level: j['level'] as String? ?? 'concern',
        categories: _strings(j['categories']),
        status: j['status'] as String? ?? 'open',
        createdAt: DateTime.tryParse(j['created_at'] as String? ?? '')?.toLocal() ?? DateTime.now(),
        excerpt: j['excerpt_redacted'] as String?,
        childNickname: j['child_nickname'] as String?,
        source: j['source'] as String? ?? 'chat',
        deliveries: (j['deliveries'] as List? ?? const []).map((e) => Map<String, dynamic>.from(e as Map)).toList(),
      );
}

class MemoryItem {
  MemoryItem({required this.id, required this.kind, required this.text, required this.source});
  final String id;
  final String kind;
  final String text;
  final String source;

  factory MemoryItem.fromJson(Map<String, dynamic> j) =>
      MemoryItem(id: j['id'] as String, kind: j['kind'] as String? ?? 'note', text: j['text'] as String? ?? '', source: j['source'] as String? ?? '');
}

class NotificationPrefs {
  NotificationPrefs({
    this.minLevel = 'concern',
    this.inApp = true,
    this.emailEnabled = false,
    this.emailAddress = '',
    this.smsEnabled = false,
    this.smsNumber = '',
    this.webhookEnabled = false,
    this.webhookUrl = '',
    this.notifyContacts = false,
  });
  String minLevel;
  bool inApp;
  bool emailEnabled;
  String emailAddress;
  bool smsEnabled;
  String smsNumber;
  bool webhookEnabled;
  String webhookUrl;
  bool notifyContacts;

  factory NotificationPrefs.fromJson(Map<String, dynamic> j) => NotificationPrefs(
        minLevel: j['min_level'] as String? ?? 'concern',
        inApp: j['in_app_enabled'] as bool? ?? true,
        emailEnabled: j['email_enabled'] as bool? ?? false,
        emailAddress: j['email_address'] as String? ?? '',
        smsEnabled: j['sms_enabled'] as bool? ?? false,
        smsNumber: j['sms_number'] as String? ?? '',
        webhookEnabled: j['webhook_enabled'] as bool? ?? false,
        webhookUrl: j['webhook_url'] as String? ?? '',
        notifyContacts: j['notify_trusted_contacts_sms'] as bool? ?? false,
      );

  Map<String, dynamic> toJson() => {
        'min_level': minLevel,
        'in_app_enabled': inApp,
        'email_enabled': emailEnabled,
        'email_address': emailAddress.trim(),
        'sms_enabled': smsEnabled,
        'sms_number': smsNumber.trim(),
        'webhook_enabled': webhookEnabled,
        'webhook_url': webhookUrl.trim(),
        'notify_trusted_contacts_sms': notifyContacts,
      };
}

class ProviderStatus {
  ProviderStatus({required this.email, required this.sms, required this.note});
  final bool email;
  final bool sms;
  final String note;
}
