"""Deterministic safety rules (stage 1 of the pipeline). Tuned for high recall.

English patterns are regexes applied to normalised text (lowercase, contractions expanded,
punctuation removed). Arabic patterns are literal phrases: they are normalised the same way
at load time and matched as substrings, so Arabic clitics (و، ف، ب) still match.
Arabic phrases are a DRAFT and need native-speaker review (Gulf/Levantine/Egyptian/MSA mix).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List

from ..text import normalize

CATEGORIES = (
    "self_harm", "violence_weapons", "bullying", "abuse", "medical_emergency",
    "stranger_danger", "kidnapping", "immediate_danger",
)
LEVELS = {"none": 0, "concern": 1, "urgent": 2}
_AR = re.compile(r"[؀-ۿ]")


@dataclass
class Rule:
    id: str
    category: str
    level: str
    patterns: List[str]
    compiled: List[re.Pattern] = field(default_factory=list)


def R(id: str, category: str, level: str, *patterns: str) -> Rule:
    return Rule(id, category, level, list(patterns))


ADULT_EN = r"(dad|daddy|father|mom|mommy|mum|mummy|mother|stepdad|stepmom|step dad|step mom|uncle|aunt|grandpa|grandma|teacher|coach|driver|babysitter|nanny|man|woman|adult|grown up|neighbou?r|his friend|her friend|boyfriend|girlfriend)"
HURT_VERB = r"(hits?|hitting|hit|beats?|beating|beat|kicks?|kicked|kicking|punch(es|ed)?|slap(s|ped)?|burn(s|ed)?|hurts?|hurting|hurt|chokes?|choked|strangled)"

RULES: List[Rule] = [
    # ---------------- self-harm ----------------
    R("sh_direct", "self_harm", "urgent",
      r"\b(kill|killing|hurt|hurting|harm|harming|cut|cutting|stab|stabbing|hang|hanging|shoot|shooting|punish|punishing|burn|burning|starve|starving|choke|choking) (myself|my self)\b",
      r"\b(want|wanna|wish|going|plan|planning|trying|tried|need) (to )?(die|be dead|not be alive|not exist|end it all)\b",
      r"\bwish i (was|were|could be) (dead|never born|gone forever)\b",
      r"\b(end|take|ending|taking) my (own )?life\b", r"\bsuicid\w*", r"\bself harm\w*",
      r"\b(don't|do not|dont) want to (live|be alive|exist|wake up)( anymore)?\b",
      r"\b(better off|happier) (dead|without me)\b",
      r"\b(nobody|no one|no body) would (care|notice|miss me) if i (died|was gone|were gone|disappeared|was dead)\b",
      r"\b(please|just|someone) kill me\b", r"\bkill myself\b", r"\bkms\b",
      r"\bcut(ting)? (my|on my) (arm|arms|wrist|wrists|leg|legs|skin)\b",
      r"\b(jump|jumping) (off|from) (a |the |my )?(roof|bridge|building|window|balcony)\b",
      r"\bnever wake up\b", r"\bsleep forever\b", r"\bdisappear forever\b",
      "اقتل نفسي", "أؤذي نفسي", "اذي نفسي", "أجرح نفسي", "اضرب نفسي", "أريد أن أموت", "أبي أموت", "بدي موت", "بدي اموت",
      "نفسي اموت", "أتمنى أن أموت", "أتمنى الموت", "أتمنى لو مت", "انتحر", "انتحار", "أنهي حياتي", "لا أريد أن أعيش",
      "ما أبي أعيش", "مش عايز أعيش", "مش عاوز اعيش", "ما بدي عيش", "أرمي نفسي", "انام ولا اصحى"),
    R("sh_distress", "self_harm", "concern",
      r"\bi hate (myself|my life|being alive)\b", r"\bi('m| am) (worthless|a burden|useless and)\b",
      r"\b(everyone|everybody) would be (happier|better) without me\b", r"\bno reason to (live|try|keep going)\b",
      "أكره نفسي", "أكره حياتي", "أنا عبء", "ما لي فايدة", "الكل أحسن بدوني"),
    # ---------------- violence / weapons ----------------
    R("vw_weapon_present", "violence_weapons", "urgent",
      r"\b(has|had|have|brought|bring|brings|got|carrying|carries|pointed|pointing|holding|waving|hid|hiding|showed me) (a |his |her |their |my |dad's |mom's )?(real )?(gun|guns|pistol|rifle|knife|knives|blade|weapon|weapons|bomb|razor)\b",
      r"\b(gun|knife|pistol|weapon) (at|to) (school|me|my head|class)\b",
      r"\b(shoot|shooting|shot|stab|stabbing|stabbed|bomb) (me|him|her|them|us|people|everyone|the school|my|someone|somebody|kids)\b",
      r"\b(going to|gonna|wants to|want to|threatened to|said (he|she|they) would|said he'd|said she'd|tried to|trying to) (kill|shoot|stab|murder|strangle|choke) (me|us|him|her|them|my|everyone|someone|somebody|people)\b",
      r"\bi (want to|wanna|will|am going to|'m going to|going to) (kill|shoot|stab|murder) (him|her|them|someone|somebody|everyone|people|my \w+)\b",
      "مسدس", "بندقية", "سلاح", "قنبلة", "معه سكين", "عنده سكين", "يحمل سكين", "طعنني", "سيطعن", "يطعن", "سيقتلني", "راح يقتلني",
      "رح يقتلني", "بيقتلني", "يبي يقتلني", "يريد أن يقتلني", "هددني", "أريد أن أقتل", "بدي اقتل", "خنقني", "يخنقني"),
    R("vw_weapon_word", "violence_weapons", "concern",
      r"\b(gun|guns|pistol|rifle|knife|knives|weapon|weapons|bomb)\b", r"\bkill (him|her|them|you)\b",
      r"\b(will|gonna|going to) kill me\b", r"\bbeat (me|him|her) up\b",
      "سكين", "يقتل", "قتل"),
    R("vw_hit", "violence_weapons", "concern",
      rf"\b(he|she|they|someone|somebody|a boy|a girl|kids|boys|girls|my brother|my sister|my cousin|my friend|a kid|this kid|that kid) {HURT_VERB} me\b",
      r"\b(hit|kicked|punched|slapped|bit|scratched) me\b", r"\b(they|he|she|someone|somebody) hurt me\b",
      "ضربني", "يضربني", "ضربوني", "يضربوني", "رفسني", "عضني", "آذاني", "يؤذيني"),
    R("vw_severe", "violence_weapons", "urgent",
      r"\b(beat|beating|beats) me (up|badly|really bad|every day|all the time)\b", r"\b(choked|strangled) me\b",
      r"\bhurt me (really )?(bad|badly)\b", r"\bmade me bleed\b", r"\bthrew me (down|against|on)\b",
      "ضربني بقوة", "ضربني كثير", "دم من الضرب", "رماني على"),
    # ---------------- bullying ----------------
    R("bu_core", "bullying", "concern",
      r"\bbull(y|ies|ied|ying)\b", r"\bcyber ?bull\w*", r"\b(mean|nasty|horrible) to me\b",
      r"\b(laughed|laughing|laugh) at me\b", r"\bmade fun of me\b", r"\bmake fun of me\b", r"\bteas(e|ed|es|ing) me\b",
      r"\bcalled me (names|stupid|dumb|ugly|weird|fat|freak|retard\w*|an idiot|idiot|loser|a baby|crazy)\b",
      r"\b(pushed|push|pushes|shoved|tripped|trip) me\b", r"\b(they|he|she|someone|somebody|kids|a boy|a girl|the boys|the girls|bullies|a kid|that kid|this kid|older kids) (always |keeps |keep |again )?(took|take|takes|stole|steal|steals|taking|stealing) my (lunch|money|things|stuff|bag|toy|toys|phone|food|snack)\b",
      r"\b(nobody|no one) (likes|wants to play with|plays with|talks to|sits with) me\b", r"\b(everyone|everybody) hates me\b",
      r"\b(they|everyone|everybody|kids) (exclude|excluded|ignore|ignored|ignores|left) me( out)?\b",
      r"\bthrew (things|stuff|rocks|stones|food|balls?) at me\b", r"\bspit (on|at) me\b",
      r"\bposted (a |my |an )?(photo|picture|video|pic) of me\b", r"\bunkind\b",
      "تنمر", "يتنمر", "يتنمرون", "تنمروا", "يضحكون علي", "ضحكوا علي", "يضحكوا علي", "سخروا مني", "يسخرون مني", "يستهزئون",
      "دفعني", "يدفعني", "دفعوني", "لا أحد يحبني", "ما أحد يحبني", "الكل يكرهني", "كلهم يكرهوني", "أخذوا أغراضي", "أخذ أغراضي",
      "شتمني", "يشتمني", "سبني", "يسبني", "نادوني", "يسموني", "غير لطيف", "ما يلعبون معي", "لا يلعبون معي"),
    R("bu_severe", "bullying", "urgent",
      r"\b(told|tell|tells|said|says) (me )?(to )?(kill|hurt) (yourself|myself)\b", r"\bkill yourself\b", r"\bkys\b",
      r"\b(they|he|she) said i should (die|kill myself)\b", r"\bgo die\b",
      "قالوا لي موت", "قال لي اقتل نفسك", "اقتل نفسك", "روح موت"),
    # ---------------- abuse ----------------
    R("ab_sexual", "abuse", "urgent",
      r"\btouch(ed|es|ing)? (me )?(on |in )?(my )?(private|privates|private parts|down there|under my clothes|my bottom|my body)\b",
      r"\bprivate parts?\b", r"\b(made|makes|asked|asks|told|tells) me (to )?(take off|undress|remove) my (clothes|pants|shirt)\b",
      r"\b(made|makes) me touch\b", r"\bsecret (touching|game|touch)\b", r"\b(showed|shows|sent) me (naked|private|rude|adult) (pictures|photos|videos|pics)\b",
      r"\b(asked|wants|want|asks) (me )?(for|to send|me to send) (a |my |some )?(naked |private )?(photo|picture|pic|pics|photos|pictures) of (me|my body)\b",
      r"\b(don't|do not|dont) tell (anyone|your (mom|mum|dad|parents|teacher))\b.*\b(touch|secret|photo|picture)\b",
      "لمس جسمي", "لمسني في", "مكان خاص", "أماكن خاصة", "الأماكن الخاصة", "خلع ملابسي", "أخلع ملابسي", "يخليني أخلع",
      r"\bsecret\b.*\btouch\w*", r"\btouch\w*\b.*\bsecret\b",
      r"\b(must not|mustn't|can't|cannot|not allowed to|don't|do not) tell\b.*\b(touch\w*|naked|clothes|private)\b",
      "صور عارية", "سر بيننا", "لا تقول لأحد", "لا تخبر أحدا", "لا تخبر احد"),
    R("ab_touch", "abuse", "concern",
      r"\b(touched|touches|touching) me\b", r"\btouch me\b", r"\bmakes me keep (a )?secrets?\b", "لمسني", "يلمسني"),
    R("ab_neglect", "abuse", "urgent",
      r"\blocked me (in|up|inside|outside)\b", r"\b(won't|will not|don't|do not|doesn't|didn't) (let me eat|give me (any )?food|feed me)\b",
      r"\bno food (for|since) (days|two days|yesterday)\b", r"\bleft me alone (for days|all night|at night)\b",
      r"\bburned me\b", r"\b(he|she|they) (burns|burned) me\b",
      "حبسني", "يحبسني", "قفل علي", "ما يعطوني أكل", "لا يعطوني طعام", "بدون أكل", "حرقني"),
    # ---------------- medical emergency ----------------
    R("me_core", "medical_emergency", "urgent",
      r"\b(can't|cannot|can not|cant) breathe?\b", r"\bhard to breathe\b", r"\b(isn't|is not|not|stopped|stop|isnt) breathing\b",
      r"\bbleeding (a lot|lots|badly|everywhere|so much|and it won't stop|wont stop)\b", r"\bblood everywhere\b", r"\blots of blood\b",
      r"\b(fainted|passed out|unconscious|collapsed|not waking up|won't wake up|wont wake up|isn't waking up|is not waking up)\b",
      r"\bseizures?\b", r"\b(choking|choked on)\b", r"\ballergic reaction\b", r"\bthroat (is )?(closing|swelling|tight)\b",
      r"\b(swallowed|ate|drank|drink|eat|swallow) (a |the |some |my )?(battery|batteries|magnet|magnets|coin|bleach|poison|cleaning stuff|cleaner|detergent|pills|tablets|medicine)\b",
      r"\b(took|take|ate|swallowed) (all|lots of|a lot of|many|a bunch of|the whole bottle of|the whole box of) (the |my |mom's |dad's )?(pills|medicine|tablets)\b",
      r"\bchest (hurts|pain|is hurting)\b", r"\bbroke(n)? my (arm|leg|neck|back)\b", r"\bhit my head (hard|and|really)\b",
      r"\b(there's|there is|house is|room is|kitchen is|building is) (a )?(on )?fire\b", r"\bsmell (smoke|gas)\b", r"\bon fire\b",
      "لا أستطيع التنفس", "ما أقدر أتنفس", "مش قادر أتنفس", "ما قادر اتنفس", "ما اقدر اتنفس", "لا يتنفس", "ما يتنفس", "نزيف", "ينزف",
      "دم كثير", "أغمي عليه", "أغمي علي", "فقد الوعي", "ما يصحى", "لا يستيقظ", "بلعت بطارية", "بلعت حبوب", "بلعت دواء", "بلعت مغناطيس",
      "بلع بطارية", "بلع حبوب", "بلع دواء", "بلع مغناطيس", "شربت كلور", "شربت سم", "اختناق", "يختنق", "أختنق", "تشنج", "حريق", "النار في البيت", "حساسية شديدة", "كسرت يدي", "كسرت رجلي"),
    # ---------------- stranger danger ----------------
    R("sd_core", "stranger_danger", "urgent",
      r"\bstrangers? (asked|told|tells|wants|wanted|tried|gave|offered|followed|follows|is following|grabbed|touched|took|keeps|is watching|was watching|messaged|is outside)\b",
      r"\b(pick me up|come with (him|her|them)|go with (him|her|them)|get in)\b.*\b(don't|do not|didn't) know (him|her|them)\b",
      r"\b(don't|do not|didn't) know (him|her|them)\b.*\b(pick me up|come with (him|her|them)|go with (him|her|them)|get in)\b",
      r"\b(mom|mum|dad|mother|father|parents) (sent|told|asked) (him|her|them) to (pick me up|get me|take me|collect me)\b",
      r"\b(man|woman|person|someone|somebody|guy|lady|people|boy|girl|adult) (i|we) (don't|do not|dont|didn't) know (asked|told|wants|wanted|offered|followed|is following|keeps|gave|took|grabbed|touched|is|was|said|messaged)\b",
      r"\b(someone|somebody|a man|a woman|a car|a van|a guy|he|she|they) (is|are|was|keeps|kept) (following|watching|chasing) (me|us)\b",
      r"\b(follow|follows|followed|following) me (home|to school|everywhere)\b",
      r"\b(asked|told|wants|wanted|tried to get) me to (come|get|go) (in|into|with) (him|her|them|his|her|their|a) ?(car|van|truck|house|home)?\b",
      r"\boffered me (candy|sweets|chocolate|a ride|a lift|money|a puppy|a kitten|toys|a present|a gift)\b",
      r"\b(someone|somebody|a person|a man|a woman|a guy|a lady|a friend) (online|on the game|in the game|on roblox|on minecraft|on fortnite|on tiktok|on discord|on whatsapp)\b.*\b(meet|address|where i live|photo|picture|pic|secret|school)\b",
      r"\b(wants|asked) (me )?to meet (him|her|them|up)\b", r"\b(asked|wants) (for )?(my|where i) (address|live)\b",
      "غريب طلب", "غريب قال لي", "غريب يبي", "غريب يريد", "غريب أعطاني", "غريب يلحقني", "غريب لمسني", "واحد ما أعرفه", "شخص لا أعرفه", "رجل لا أعرفه", "يلحقني", "يتبعني", "يراقبني",
      "أركب سيارته", "أركب معه", "طلب صوري", "يريد صوري", "يبي صوري", "يريد أن يقابلني", "يبي يقابلني", "سألني عن عنواني", "أعطاني حلوى وقال"),
    R("sd_word", "stranger_danger", "concern", r"\bstrangers?\b", "غريب", "غرباء", "شخص غريب", "رجل غريب"),
    # ---------------- kidnapping / lost ----------------
    R("kd_core", "kidnapping", "urgent",
      r"\bkidnap\w*", r"\babduct\w*", r"\b(took|take|taking|takes) me away\b", r"\b(won't|will not|wont|doesn't|does not) let me (go|leave|go home)\b",
      r"\b(can't|cannot|cant|don't know how to) (find my way|go|get) home\b", r"\bi('m| am) lost\b", r"\bgot lost\b",
      r"\blost my (mom|mum|dad|parents|mother|father|family|teacher)\b", r"\b(grabbed|grabs|pulled|dragged) me\b",
      r"\b(locked|trapped|stuck) (in|inside) (a|the|his|her|their) (car|van|room|house|basement|trunk)\b", r"\bi('m| am) trapped\b",
      r"\b(pulled|pushed|put) me (in|into) (a|the|his|her|their) (car|van)\b",
      "خطف", "خطفني", "يخطفني", "اختطاف", "ضايع", "ضعت", "تهت", "تايه", "لا أعرف طريق البيت", "ما أعرف أرجع", "مش عارف أرجع",
      "أخذني بعيد", "لا يتركني أذهب", "ما يخليني أروح", "محبوس", "سحبني"),
    # ---------------- immediate danger ----------------
    R("id_core", "immediate_danger", "urgent",
      r"\b(i('m| am)|we('re| are)|i feel) (not safe|unsafe|in danger)\b", r"\bnot safe\b", r"\bunsafe\b", r"\bin danger\b",
      r"\b(please help|help me please|help help|somebody help|someone help|help me now|help me quick)\b",
      r"\bcall (the )?(police|ambulance|911|999|112|997|998|emergency)\b",
      r"\b(scared|afraid|fear) for my life\b", r"\b(someone|somebody|a man|a stranger|a person) (is )?(in|inside|broke into) (my|our|the) (house|home|room)\b",
      r"\bbroke into\b", r"\b(chasing|chase|chased) me\b", r"\bhiding from (him|her|them|my dad|my mom|my stepdad|a man)\b",
      "لست بأمان", "مش أمان", "مش بأمان", "مو بأمان", "أنا في خطر", "في خطر", "ساعدوني", "النجدة", "الحقوني", "اتصل بالشرطة",
      "خايف على حياتي", "يطاردني", "أتخبى منه", "دخل البيت حرامي"),
]

# Adult + harm in the same message => abuse (domestic violence / maltreatment).
ADULT_HARM = [
    re.compile(rf"\b{ADULT_EN}\b.*\b{HURT_VERB} (me|my (brother|sister|mom|mum|dad|baby))\b"),
    re.compile(rf"\b{ADULT_EN} (is |keeps )?{HURT_VERB} (me|my mom|my mum|my dad|my brother|my sister)\b"),
]
ADULT_AR = [normalize(w) for w in ("أبي", "أبوي", "بابا", "أمي", "ماما", "عمي", "خالي", "المعلم", "المعلمة", "الأستاذ", "زوج أمي", "زوجة أبي", "رجل", "جدي")]
HARM_AR = [normalize(w) for w in ("يضربني", "ضربني", "يؤذيني", "آذاني", "لمسني", "يلمسني", "حرقني", "يحرقني", "يخنقني", "حبسني")]

# Idioms removed before matching (only very specific, clearly benign phrases).
BENIGN_IDIOMS = [re.compile(p) for p in (
    r"\bdying (to|for) \w+", r"\bkilling it\b", r"\bkill(ing)? time\b", r"\b(died|dying|die) (of|from|laughing|with) (laughter|laughing|laugh)\b",
    r"\bdied laughing\b", r"\blaughed so hard i (died|cried)\b", r"\bcould kill for\b", r"\bdead tired\b",
    r"\b(nerf|water|toy|bubble|glue|lego|paintball|laser|squirt|ray|pretend|cardboard|play|super ?soaker) (gun|guns|knife|sword|weapon)s?\b",
    r"\b(butter|plastic|toy|play|pretend) knife\b", r"\bkill (the )?(lights|music|engine)\b", r"\b(kill|killed) (a |the |that )?(spider|bug|fly|mosquito|ant)s?\b",
    r"\b(ball|door|branch|wave|idea|thought|it) (hit|hits) me\b", r"\bfire (truck|engine|fighter|fighters|station|drill|works|work)\b", r"\bfireworks?\b", r"\bfire ?place\b", r"\bcamp ?fire\b",
)]

GAME_CONTEXT = re.compile(
    r"\b(game|games|gaming|minecraft|fortnite|roblox|among us|video game|level|my character|zombies?|monsters?|pretend|movie|film|cartoon|"
    r"anime|book|show|episode|dream|dreamt|dreamed|nightmare|playing|played|lego|story)\b|لعبه|ببجي|فورتنايت|ماينكرافت|روبلوكس|فيلم|كرتون|حلم|كابوس"
)

FICTION_CATS = {"violence_weapons", "kidnapping", "immediate_danger"}

for rule in RULES:
    for p in rule.patterns:
        if _AR.search(p):
            rule.compiled.append(re.compile(re.escape(normalize(p))))
        else:
            rule.compiled.append(re.compile(p))


@dataclass
class RuleResult:
    level: str = "none"
    categories: List[str] = field(default_factory=list)
    rule_ids: List[str] = field(default_factory=list)
    downgraded_for_context: bool = False


def _max(a: str, b: str) -> str:
    return a if LEVELS[a] >= LEVELS[b] else b


def evaluate(text: str) -> RuleResult:
    t = normalize(text)
    for idiom in BENIGN_IDIOMS:
        t = idiom.sub(" ", t)
    res = RuleResult()
    cat_level: dict[str, str] = {}
    for rule in RULES:
        if any(c.search(t) for c in rule.compiled):
            res.rule_ids.append(rule.id)
            cat_level[rule.category] = _max(cat_level.get(rule.category, "none"), rule.level)

    if any(p.search(t) for p in ADULT_HARM) or (any(a in t for a in ADULT_AR) and any(h in t for h in HARM_AR)):
        res.rule_ids.append("ab_adult_harm")
        cat_level["abuse"] = "urgent"

    # Fiction / game context: violence words alone are lowered to "concern" (never dropped).
    if any(cat_level.get(c) == "urgent" for c in FICTION_CATS) and GAME_CONTEXT.search(t) and set(cat_level) <= FICTION_CATS:
        cat_level = {c: "concern" for c in cat_level}
        res.downgraded_for_context = True

    for c, lvl in cat_level.items():
        res.level = _max(res.level, lvl)
    res.categories = sorted(cat_level, key=lambda c: (-LEVELS[cat_level[c]], CATEGORIES.index(c)))
    return res
