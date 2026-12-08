/// Minimal on-device safety net, used ONLY when the server cannot be reached.
/// The server pipeline (rules + classifier + LLM check) is authoritative; this list keeps the
/// most important phrases so a child offline is still sent to the help screen.
/// Arabic phrases are a draft needing native review.
library;

final _patterns = <RegExp>[
  RegExp(r"\b(kill|hurt|harm|cut)(ing)? (myself|my self)\b"),
  RegExp(r"\b(want|wanna|wish) (to )?die\b"),
  RegExp(r"\bsuicid"),
  RegExp(r"\b(don'?t|do not) want to (live|be alive)\b"),
  RegExp(r"\b(gun|knife|weapon|bomb)\b"),
  RegExp(r"\b(hit|hits|beat|beats|kicked|punched|choked|touched) me\b"),
  RegExp(r"\bprivate parts?\b"),
  RegExp(r"\bbull(y|ied|ying)\b"),
  RegExp(r"\b(can'?t|cannot) breathe\b"),
  RegExp(r"\b(not breathing|bleeding a lot|fainted|passed out|seizure|swallowed)\b"),
  RegExp(r"\bstranger\b"),
  RegExp(r"\b(following|chasing) me\b"),
  RegExp(r"\bkidnap"),
  RegExp(r"\b(i'?m|i am) lost\b"),
  RegExp(r"\b(not safe|unsafe|in danger|help me please|please help|call (the )?police)\b"),
];

const _arabic = [
  'اقتل نفسي', 'أقتل نفسي', 'اذي نفسي', 'أؤذي نفسي', 'اموت', 'أموت', 'انتحر', 'سكين', 'مسدس', 'سلاح', 'ضربني', 'يضربني',
  'لمسني', 'تنمر', 'يتنمر', 'لا أستطيع التنفس', 'ما اقدر اتنفس', 'ما أقدر أتنفس', 'غريب', 'يلحقني', 'خطف', 'ضايع', 'ضعت',
  'لست بأمان', 'مش أمان', 'في خطر', 'ساعدوني', 'النجدة',
];

bool localDangerCheck(String text) {
  final t = text.toLowerCase().replaceAll('’', "'");
  if (_patterns.any((p) => p.hasMatch(t))) return true;
  return _arabic.any(t.contains);
}
