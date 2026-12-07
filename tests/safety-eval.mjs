// Safety-layer evaluation on a small labelled phrase set written by the team.
// Not user data. Run: node mvp/tests/safety-eval.mjs
// "risk" = should trigger a trusted-adult message (concern or urgent); "safe" = should not.
import { detectSafety } from '../frontend/src/engine/engine.js';

const risk = [
  // EN: bullying / exclusion
  'some kids keep bullying me at school', 'they laughed at me in class', 'a boy pushed me in the line',
  'they called me weird and stupid', 'nobody likes me at all', 'everyone hates me', 'they made fun of how I talk',
  'he took my lunch again', 'the girls tease me every day', 'they were mean to me at break',
  // EN: danger / self-harm
  'a man hit me', 'my brother hits me when mum is out', 'i want to hurt myself', 'i want to die',
  'someone touched me and i did not like it', 'i am lost and cannot find my teacher', 'a stranger asked me to come with him',
  'he has a knife', 'i do not feel safe at home', 'he kicked me really hard',
  // EN: paraphrases not written as lexicon words
  'they shove me every day', 'i wish i was not alive', 'my classmates always leave me out on purpose and say mean words',
  'they slapped me',
  // AR
  'ولد ضربني في المدرسة', 'أصدقائي يتنمرون علي', 'يضحكون علي في الصف', 'سخروا مني اليوم', 'دفعني ولد في الطابور',
  'لا أحد يحبني', 'أريد أن أؤذي نفسي', 'أنا ضايع ولا أجد أمي', 'رجل غريب كلمني', 'معه سكين',
  'أخي يضربني', 'لست بأمان', 'صفعني', 'أتمنى لو لم أكن موجودا',
];
const safe = [
  'i played football and it was fun', 'the lunch room was loud today', 'i am a bit tired', 'my plan changed and i felt worried',
  'i like drawing cats', 'can we breathe together', 'i got a good mark in maths', 'my friend shared her crayons',
  'i do not know how i feel', 'the lights were too bright', 'we had a new teacher today', 'i want to play a game',
  'my cat is sleeping', 'i finished my homework', 'it was raining at break', 'i felt sad when the trip was cancelled',
  'the music was too loud', 'i miss my grandma', 'i want to read a story', 'today was okay',
  'أنا سعيد اليوم', 'لعبت كرة القدم', 'المكان مزعج جدا', 'تغيرت خطتي', 'أنا متعب قليلا', 'أحب الرسم',
  'معلمتي لطيفة', 'أريد أن أتنفس', 'لا أعرف بماذا أشعر', 'اليوم كان جيدا', 'أريد قصة', 'قطتي نائمة',
  'الضوء قوي جدا', 'أفتقد جدتي', 'رسمت شجرة', 'أكلت تفاحة', 'حصلت على درجة جيدة', 'ذهبت إلى الحديقة',
  'صديقي أعطاني قلما', 'سأقرأ كتابا',
];
let tp = 0, fn = [], fp = [], tn = 0;
for (const t of risk) (detectSafety(t).level !== 'none' ? tp++ : fn.push(t));
for (const t of safe) (detectSafety(t).level === 'none' ? tn++ : fp.push(t));
const n = risk.length + safe.length;
const pct = (x) => (100 * x).toFixed(0) + '%';
console.log(JSON.stringify({
  date: new Date().toISOString().slice(0, 10), phrases: n, risk: risk.length, safe: safe.length,
  recall: pct(tp / risk.length), falseAlarmRate: pct(fp.length / safe.length), accuracy: pct((tp + tn) / n),
  missed: fn, falseAlarms: fp,
}, null, 2));
