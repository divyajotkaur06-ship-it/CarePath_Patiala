"""Deterministic emergency red-flag rules. Evaluated BEFORE any specialty routing.

Purpose: decide that routine appointment booking should NOT be the primary action.
These rules do not diagnose anything. They are intentionally conservative: when in
doubt a phrase is treated as a red flag (over-triggering is the accepted failure
mode). Every rule is covered by tests in tests/test_guidance.py.

A rule fires when ANY pattern in `any_of` matches (not negated), or when EVERY group
in `all_of` has at least one matching pattern (co-occurrence rules).
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class RedFlagRule:
    code: str
    label: str
    any_of: tuple[str, ...] = ()
    all_of: tuple[tuple[str, ...], ...] = field(default_factory=tuple)


_POSS = r"(?:my |the |his |her |their |our )?"

RED_FLAG_RULES: tuple[RedFlagRule, ...] = (
    RedFlagRule(
        "SEVERE_BREATHING_DIFFICULTY",
        "Severe difficulty breathing",
        any_of=(
            r"\b(?:cannot|unable to|not able to|struggling to|hard to|difficult to|finding it hard to) (?:breathe|breath|catch " + _POSS + r"breath)\b",
            r"\b(?:difficulty|trouble|problem|problems|struggling) (?:in )?breathing\b",
            r"\b(?:breathing|breath) (?:is |very )*(?:difficult|laboured|labored|very fast|stopped)\b",
            r"\bnot breathing\b",
            r"\bgasping\b",
            r"\bchoking\b",
            r"\bsevere (?:shortness of breath|breathlessness|breathing difficulty|wheezing|asthma attack)\b",
            r"\b(?:breathless|short of breath|out of breath) (?:at rest|while resting|when resting|even at rest|lying down)\b",
            r"\b(?:lips|face|tongue) (?:are |is )?(?:turning )?blue\b",
            r"\bblue (?:lips|face)\b",
        ),
    ),
    RedFlagRule(
        "CHEST_PAIN",
        "Chest pain, pressure or tightness",
        any_of=(
            r"\bchest (?:pain|pains|pressure|tightness|heaviness|discomfort|is hurting|hurts|feels tight|feels heavy)\b",
            r"\b(?:pain|pressure|tightness|heaviness|squeezing) (?:in|on|across) " + _POSS + r"chest\b",
            r"\bheart attack\b",
            r"\bpain (?:spreading|radiating|going|moving|shooting) (?:to|into|down|up) " + _POSS + r"(?:left )?(?:arm|jaw|neck|shoulder)\b",
        ),
    ),
    RedFlagRule(
        "LOSS_OF_CONSCIOUSNESS",
        "Loss of consciousness or unresponsiveness",
        any_of=(
            r"\bunconscious\b",
            r"\b(?:passed|passing|blacked|blacking) out\b",
            r"\bfainted\b",
            r"\bfainting (?:spells?|episodes?|attacks?)?\b",
            r"\b(?:loss|lost|losing) (?:of )?consciousness\b",
            r"\bunresponsive\b",
            r"\bnot responding\b",
            r"\b(?:will not|cannot|not) wak(?:e|ing) up\b",
            r"\bcollapsed\b",
        ),
    ),
    RedFlagRule(
        "MAJOR_BLEEDING",
        "Heavy or uncontrolled bleeding",
        any_of=(
            r"\b(?:heavy|severe|uncontrolled|uncontrollable|profuse|excessive|massive|a lot of|lots of|continuous) bleeding\b",
            r"\bbleeding (?:heavily|a lot|profusely|badly|non ?stop|continuously|will not stop|does not stop|not stopping)\b",
            r"\bcannot stop (?:the )?bleeding\b",
            r"\b(?:vomiting|throwing up|coughing up|coughing|spitting) (?:up )?blood\b",
            r"\bblood (?:in|with) " + _POSS + r"(?:vomit|cough|sputum|phlegm)\b",
        ),
    ),
    RedFlagRule(
        "SEIZURE",
        "Seizure or convulsions",
        any_of=(
            r"\bseizures?\b",
            r"\bconvuls(?:ion|ions|ing|ed)\b",
            r"\b(?:having|had|getting|got|has) (?:a )?fits?\b",
            r"\bfits\b",
            r"\bfitting\b",
            r"\bepileptic (?:attack|fit|episode)\b",
        ),
    ),
    RedFlagRule(
        "STROKE_WARNING_SIGNS",
        "Possible stroke warning signs",
        any_of=(
            # A past stroke ("had a stroke 2 years ago") is history, so require current framing.
            r"\b(?:having|is having|am having) a stroke\b",
            r"\bstroke (?:symptoms|signs)\b",
            r"\bface (?:is )?(?:drooping|droopy|dropping|numb|twisted)\b",
            r"\b(?:drooping|droopy) (?:face|mouth|eyelid)\b",
            r"\bslurred speech\b",
            r"\bslurring\b",
            r"\b(?:cannot|unable to|not able to|difficulty|trouble) (?:speak|speaking|talk|talking)\b",
            r"\b(?:weakness|numbness|paralysis|numb|weak) (?:on|in|of) (?:one|the left|the right|left|right) side\b",
            r"\b(?:weak|weakness|numb|numbness|droop|drooping|paralys|paralyz)\w*\b.{0,30}\bone side\b",
            r"\bone side of " + _POSS + r"(?:body|face)\b.{0,30}\b(?:weak|numb|droop|paraly)",
            r"\bsudden(?:ly)? (?:weakness|numbness|paralysis|confusion|confused|blindness|vision loss|loss of vision|blurred vision|double vision|difficulty speaking|trouble speaking)\b",
            r"\bsudden(?:ly)? (?:lost|lose|losing) (?:my |his |her )?(?:vision|sight|balance)\b",
            r"\b(?:worst|sudden|severe sudden|sudden severe|thunderclap) headache\b",
            r"\bworst headache of " + _POSS + r"life\b",
        ),
    ),
    RedFlagRule(
        "SEVERE_ALLERGIC_REACTION",
        "Severe allergic reaction",
        any_of=(
            r"\banaphyla(?:xis|ctic)\b",
            r"\bsevere allergic reaction\b",
            r"\b(?:throat|tongue|lips?|face|mouth) (?:is |are )?(?:swelling|swollen|closing|closing up)\b",
            r"\bswelling (?:of|in) " + _POSS + r"(?:throat|tongue|lips|face|mouth)\b",
            r"\bswollen (?:throat|tongue|lips|face)\b",
        ),
        all_of=(
            (r"\ballerg(?:y|ic|ies)\b", r"\bhives\b", r"\brash\b", r"\bbee sting\b", r"\binsect sting\b"),
            # Airway involvement, not merely the word "throat" (allergy + sore throat is routine).
            (r"\b(?:difficulty|trouble|cannot|unable to|hard to|not able to) (?:breath|breathe|breathing|swallow|swallowing)\b",
             r"\bthroat (?:is )?(?:closing|tight|tightness|swelling|swollen)\b", r"\bwheez"),
        ),
    ),
    RedFlagRule(
        "MAJOR_TRAUMA",
        "Serious injury or accident",
        any_of=(
            r"\b(?:road|traffic|car|bike|motorcycle|motorbike|scooter|bus|truck) (?:accident|crash|collision)\b",
            r"\bhit by (?:a )?(?:car|bus|truck|vehicle|bike|motorcycle|scooter|train)\b",
            r"\b(?:fell|fallen|falling) (?:down )?(?:from|off) (?:a |the |our |my |his |her )?(?:height|roof|building|terrace|tree|ladder|balcony|stairs|staircase|bike|motorcycle|scooter)\b",
            r"\bhead injury\b",
            r"\b(?:hit|injured|banged) " + _POSS + r"head\b",
            r"\bdeep (?:cut|wound|gash)\b",
            # Note: "stabbing pain" is a pain descriptor, not an injury, so it is not matched.
            r"\bstab(?:bed)? (?:wound|injury)\b",
            r"\b(?:was |been |got )stabbed\b",
            r"\b(?:gunshot|gun shot|bullet wound|shot with a gun)\b",
            r"\bbone (?:is )?(?:sticking|poking|coming) out\b",
            r"\b(?:severe|large|major|big) burns?\b",
            r"\belectric(?:al)? shock\b",
            r"\belectrocuted\b",
            r"\b(?:chemical|acid) (?:in|into|splashed in) " + _POSS + r"eyes?\b",
        ),
    ),
    RedFlagRule(
        "SELF_HARM_RISK",
        "Thoughts of self-harm or suicide",
        any_of=(
            r"\bsuicid(?:e|al)\b",
            r"\b(?:kill|hurt|harm|cut) (?:myself|himself|herself|themselves)\b",
            r"\bwant(?:s)? to die\b",
            r"\bend (?:my|his|her|their) life\b",
            r"\bself[ -]?harm\b",
            r"\boverdose\b",
            r"\b(?:took|taken|swallowed) (?:too many|a lot of|lots of|many) (?:pills|tablets|sleeping pills|medicines)\b",
        ),
    ),
    RedFlagRule(
        "POISONING_OR_BITE",
        "Poisoning, venomous bite or sting",
        any_of=(
            r"(?<!food )\bpoison(?:ed|ing|ous)?\b",
            r"\b(?:swallowed|drank|drunk|ingested|consumed) (?:a |some )?(?:chemical|chemicals|bleach|acid|pesticide|insecticide|kerosene|phenyl|phenol|battery|button battery|rat poison|detergent)\b",
            r"\bsnake ?bite\b",
            r"\bbitten by (?:a )?snake\b",
            r"\bscorpion (?:bite|sting)\b",
            r"\bstung by (?:a )?scorpion\b",
        ),
    ),
    RedFlagRule(
        "PREGNANCY_WARNING_SIGNS",
        "Pregnancy with warning signs",
        all_of=(
            (r"\bpregnan(?:t|cy)\b", r"\bexpecting a baby\b", r"\btrimester\b"),
            (r"\bbleeding\b", r"\bsevere (?:abdominal|stomach|belly|tummy) pain\b", r"\bwater (?:has )?(?:broke|broken)\b",
             r"\bbaby (?:is )?not moving\b", r"\b(?:reduced|less|decreased|no) (?:fetal|foetal|baby) movements?\b",
             r"\bfits?\b", r"\bseizure", r"\bsevere headache\b", r"\bblurred vision\b", r"\bleaking fluid\b"),
        ),
    ),
    RedFlagRule(
        "SEVERE_ABDOMINAL_PAIN",
        "Severe abdominal pain",
        any_of=(
            r"\b(?:severe|unbearable|excruciating|intense|worst|extreme|terrible) (?:abdominal|stomach|belly|tummy|abdomen) (?:pain|ache|cramps)\b",
            r"\b(?:abdominal|stomach|belly|tummy) pain (?:is )?(?:severe|unbearable|excruciating|extreme)\b",
        ),
    ),
    RedFlagRule(
        "FEVER_WITH_WARNING_SIGNS",
        "Fever with warning signs",
        all_of=(
            (r"\bfever\b", r"\bhigh temperature\b"),
            (r"\bstiff neck\b", r"\bneck (?:is )?stiff(?:ness)?\b", r"\bconfus(?:ed|ion)\b", r"\bdrowsy\b",
             r"\bvery sleepy\b", r"\brash (?:that )?(?:does not|will not|not) fade\b", r"\bpurple (?:spots|rash)\b"),
        ),
    ),
    # "baby" + fever alone is only a caution (age unknown); newborn/infant + fever is a red flag.
    RedFlagRule(
        "UNWELL_YOUNG_INFANT",
        "Newborn or young infant with fever or feeding problems",
        all_of=(
            (r"\bnew ?born\b", r"\binfant\b", r"\b(?:\d{1,2}|one|two|three|four|five|six) (?:day|days|week|weeks) old\b",
             r"\b(?:one|two|1|2) months? old\b"),
            (r"\bfever\b", r"\bhigh temperature\b", r"\bnot (?:feeding|drinking|taking feeds|breastfeeding)\b",
             r"\brefus(?:ing|es) (?:feeds|to feed|milk)\b"),
        ),
    ),
    RedFlagRule(
        "UNWELL_CHILD_WARNING_SIGNS",
        "Baby or child with warning signs",
        all_of=(
            (r"\bnew ?born\b", r"\binfant\b", r"\bbaby\b", r"\bchild\b", r"\btoddler\b", r"\bkid\b"),
            (r"\blimp\b", r"\bfloppy\b", r"\bturning blue\b", r"\bblue lips\b", r"\bnot waking\b",
             r"\bhard to wake\b", r"\bvery sleepy\b", r"\bbreathing (?:fast|rapidly|quickly)\b", r"\bfast breathing\b",
             r"\bnot (?:feeding|drinking|taking feeds|breastfeeding)\b", r"\brefus(?:ing|es) (?:feeds|to feed|milk|to drink)\b"),
        ),
    ),
    RedFlagRule(
        "HEAT_STROKE",
        "Possible heat stroke",
        any_of=(r"\bheat ?stroke\b", r"\bsun ?stroke\b"),
    ),
)

# Non-blocking caution notes: routing continues but a visible safety note is shown.
CAUTION_RULES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("BREATHLESSNESS",
     "If breathlessness is severe, getting worse, or happens at rest, seek emergency care (call 112).",
     (r"\bshort(?:ness)? of breath\b", r"\bbreathless(?:ness)?\b", r"\bwheez(?:e|ing)\b", r"\bout of breath\b",
      r"\bbreathing (?:problem|problems|issue|issues)\b")),
    ("DIZZINESS_FAINTNESS",
     "If you faint, or dizziness comes with chest pain, weakness or trouble speaking, seek emergency care.",
     (r"\bdizz(?:y|iness)\b", r"\bfeel(?:ing)? faint\b", r"\blight ?headed\b", r"\bvertigo\b")),
    ("BLOOD_IN_URINE_OR_STOOL",
     "Blood in urine or stool should be assessed promptly. If bleeding is heavy or you feel faint, seek emergency care.",
     (r"\bblood in " + _POSS + r"(?:urine|stool|stools|motion|poo)\b", r"\bblack (?:tarry )?stools?\b",
      r"\bbloody (?:urine|stools?)\b", r"\brectal bleeding\b")),
    ("URINE_RETENTION",
     "Being unable to pass urine at all can be urgent. If this is happening now, seek same-day medical care.",
     (r"\bcannot (?:pass|passing) urine\b", r"\bunable to (?:pass urine|urinate)\b", r"\bnot able to (?:pass urine|urinate)\b")),
    ("CHILD_FEVER",
     "For a baby under 3 months with a fever, or any child who is drowsy, floppy or breathing fast, seek urgent care.",
     (r"\b(?:baby|infant|child|toddler)\b.{0,40}\bfever\b", r"\bfever\b.{0,40}\b(?:baby|infant|child|toddler)\b")),
    ("SEVERE_PAIN",
     "If pain is severe, sudden or rapidly worsening, seek urgent medical care rather than waiting for an appointment.",
     (r"\b(?:severe|unbearable|excruciating|intense|extreme) pain\b",)),
    ("HIGH_FEVER",
     "A very high or persistent fever should be assessed promptly, especially with confusion, rash or stiff neck.",
     (r"\bhigh fever\b", r"\bfever (?:for|since) (?:\d+|three|four|five|six|seven|several|many) (?:days|weeks)\b",
      r"\b10[3-6](?:\.\d)? ?(?:f|degrees)?\b")),
)

EMERGENCY_ADVICE = (
    "Your description includes signs that may need urgent medical attention. Please do not wait for a routine "
    "appointment. Call 112 (India emergency number) or 108 (ambulance), or go to the nearest hospital emergency "
    "department now. If someone is with you, ask them to help."
)

EMERGENCY_NUMBERS = (
    {"number": "112", "label": "National emergency number (India)"},
    {"number": "108", "label": "Ambulance / medical emergency"},
)

SELF_HARM_SUPPORT = {"number": "14416", "label": "Tele-MANAS national mental health helpline (24x7)"}
