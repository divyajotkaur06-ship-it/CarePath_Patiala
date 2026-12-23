"""Symptom concept dictionary: non-diagnostic symptom descriptions -> specialty weights.

Reviewed configuration, aligned with the specialties that actually exist in the
imported directory (see app/taxonomy/specialties.py). Weights are simple integers:
3 = strong, specific signal; 2 = moderate; 1 = weak/secondary. They are NOT
probabilities and are never shown to patients as percentages.

Concepts describe what the person said ("joint pain"), never a disease conclusion.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Concept:
    code: str
    label: str
    body_system: str
    patterns: tuple[str, ...]
    weights: dict[str, int]


_J = r"(?:knee|knees|hip|hips|shoulder|shoulders|elbow|elbows|ankle|ankles|wrist|wrists|joint|joints|heel|heels)"
_POSS = r"(?:my |the |both |his |her |their )?"

CONCEPTS: tuple[Concept, ...] = (
    # --- Bones, joints & muscles -------------------------------------------------
    Concept("joint_pain", "Joint pain, stiffness or swelling", "Bones, joints & muscles", (
        rf"\b{_J} (?:pain|pains|ache|aches|aching|hurts?|hurting|swelling|swollen|stiffness|stiff|problem|injury)\b",
        rf"\b(?:pain|ache|swelling|stiffness) (?:in|of|around) {_POSS}{_J}\b",
        rf"\b{_J} (?:is |are )?(?:painful|sore)\b",
        r"\barthritis\b",
    ), {"orthopaedics": 3, "rheumatology": 1}),
    Concept("back_neck_pain", "Back or neck pain", "Bones, joints & muscles", (
        r"\b(?:back|neck|spine|lower back|upper back|waist)\s?(?:pain|ache|aches|hurts|stiffness|problem)\b",
        r"\b(?:pain|ache|stiffness) in " + _POSS + r"(?:back|neck|spine|lower back)\b",
        r"\bbackache\b", r"\bsciatica\b", r"\bslipped disc\b", r"\bcervical\b",
    ), {"orthopaedics": 3, "physiotherapy": 1, "neurology": 1}),
    Concept("musculoskeletal_injury", "Sprain, strain or bone injury", "Bones, joints & muscles", (
        r"\bfracture\b", r"\bbroken (?:bone|arm|leg|wrist|finger|toe)\b", r"\bsprain(?:ed)?\b",
        r"\btwisted " + _POSS + r"(?:ankle|knee|wrist)\b", r"\bligament\b", r"\bdislocat\w*\b", r"\bsports injury\b",
        r"\bfell and (?:hurt|injured)\b",
    ), {"orthopaedics": 3}),
    Concept("muscle_pain", "Muscle pain or cramps", "Bones, joints & muscles", (
        r"\bmuscle (?:pain|ache|aches|cramps?|strain|pull|spasm)\b", r"\bcramps? in " + _POSS + r"(?:legs?|calf|calves)\b",
    ), {"orthopaedics": 2, "general-medicine": 1, "physiotherapy": 1}),
    Concept("inflammatory_joint", "Stiffness in several joints", "Bones, joints & muscles", (
        r"\bmorning stiffness\b", r"\b(?:many|multiple|several|all|small) (?:of " + _POSS + r")?joints\b", r"\brheumatoid\b",
        r"\bgout\b", r"\buric acid\b",
    ), {"rheumatology": 3, "orthopaedics": 1}),
    Concept("rehab_request", "Physiotherapy / rehabilitation", "Bones, joints & muscles", (
        r"\bphysiotherapy\b", r"\bphysio\b", r"\brehabilitation\b", r"\brehab\b", r"\bexercise therapy\b",
    ), {"physiotherapy": 3}),

    # --- Skin ------------------------------------------------------------------
    Concept("skin_problem", "Skin, hair or nail concern", "Skin, hair & nails", (
        r"\b(?:rash|rashes|itch|itching|itchy|hives|eczema|acne|pimples?|psoriasis|ringworm|warts?|moles?|blisters?)\b",
        r"\bskin (?:allergy|infection|problem|problems|patch|patches|lesion|peeling|dryness|rash|spots|disease|itching)\b",
        r"\b(?:dry skin|dandruff|hair fall|hair loss|hair falling|dark spots|pigmentation|white patches|fungal infection|nail infection)\b",
    ), {"dermatology": 3}),
    Concept("cosmetic_reconstructive", "Scar, cleft or reconstructive concern", "Skin, hair & nails", (
        r"\b(?:cosmetic surgery|plastic surgery|scar revision|burn scars?|cleft lip|cleft palate|reconstructive)\b",
    ), {"plastic-surgery": 3}),
    Concept("wound_boil", "Minor wound, boil or abscess", "Skin, hair & nails", (
        r"\b(?:boil|boils|abscess|infected wound|wound (?:not healing|infection)|minor (?:cut|burn|wound)|small (?:cut|burn|wound))\b",
    ), {"general-surgery": 2, "dermatology": 1}),

    # --- Eyes ------------------------------------------------------------------
    Concept("eye_vision", "Eye or vision concern", "Eyes & vision", (
        r"\b(?:eye|eyes|vision|eyesight)\b.{0,25}\b(?:pain|red|redness|itch|itching|itchy|watering|watery|blurry|blurred|blurring|weak|problem|problems|infection|swelling|swollen|discharge|dry|dryness|irritation|burning|strain)\b",
        r"\b(?:blurred|blurry|double|poor|weak|low|decreased|reduced|cloudy) (?:vision|eyesight|sight)\b",
        r"\b(?:red|itchy|watery|dry|swollen|sore|pink) eyes?\b",
        r"\b(?:cataract|glaucoma|squint|spectacles|floaters|conjunctivitis|stye)\b",
        r"\bcannot see (?:clearly|properly|well)\b", r"\b(?:need|new) glasses\b",
    ), {"ophthalmology": 3}),

    # --- Ear, nose & throat ------------------------------------------------------
    Concept("ear_problem", "Ear or hearing concern", "Ear, nose & throat", (
        r"\b(?:ear|ears)\b.{0,20}\b(?:pain|ache|discharge|blocked|block|ringing|infection|itch|itching|wax|fluid)\b",
        r"\bearache\b", r"\b(?:hearing loss|hard of hearing|cannot hear|reduced hearing|tinnitus)\b",
        r"\bringing in " + _POSS + r"ears?\b",
    ), {"ent": 3}),
    Concept("nose_sinus", "Nose or sinus concern", "Ear, nose & throat", (
        r"\b(?:blocked nose|stuffy nose|nose block|nosebleeds?|nose bleed(?:ing)?|sinus|sinusitis|nasal (?:congestion|blockage|polyps?)|deviated septum|snoring)\b",
    ), {"ent": 3}),
    Concept("throat_voice", "Throat or voice concern", "Ear, nose & throat", (
        r"\b(?:sore throat|throat (?:pain|infection|irritation)|pain (?:in|while|when) swallowing|tonsils?|tonsillitis|hoarse|hoarseness|voice (?:change|loss)|lost " + _POSS + r"voice)\b",
    ), {"ent": 3, "general-medicine": 1}),
    Concept("cold_symptoms", "Cold-like symptoms", "General / whole body", (
        r"\b(?:runny nose|sneezing|common cold|a cold|flu|influenza|viral)\b",
    ), {"general-medicine": 3, "ent": 1}),

    # --- Lungs & breathing ---------------------------------------------------------
    Concept("cough", "Cough", "Lungs & breathing", (
        r"\bcough(?:ing|s)?\b",
    ), {"general-medicine": 2, "pulmonology": 2}),
    Concept("persistent_cough", "Long-lasting cough or phlegm", "Lungs & breathing", (
        r"\b(?:persistent|chronic|long|constant|continuous) cough\b",
        r"\bcough(?:ing)? (?:for|since) (?:\d+|two|three|four|several|many|a few) (?:weeks|months)\b",
        r"\b(?:tb|tuberculosis)\b", r"\bcoughing up (?:phlegm|mucus|sputum)\b", r"\bphlegm\b", r"\bchest congestion\b",
    ), {"pulmonology": 3}),
    Concept("breathlessness", "Breathlessness or wheezing", "Lungs & breathing", (
        r"\bshort(?:ness)? of breath\b", r"\bbreathless(?:ness)?\b", r"\bwheez(?:e|ing)\b", r"\basthma\b", r"\binhaler\b",
        r"\bout of breath\b", r"\bbreathing (?:problem|problems|issue|issues)\b",
    ), {"pulmonology": 3, "cardiology": 1}),

    # --- Heart & circulation (non-emergency) --------------------------------------
    Concept("palpitations", "Palpitations / awareness of heartbeat", "Heart & circulation", (
        r"\bpalpitations?\b", r"\bheart (?:racing|pounding|fluttering|beating fast|skipping)\b",
        r"\b(?:irregular|fast|rapid) heart ?beat\b", r"\bracing heart\b",
    ), {"cardiology": 3}),
    Concept("blood_pressure", "Blood pressure concern", "Heart & circulation", (
        r"\b(?:high|low) (?:blood pressure|bp)\b", r"\bhypertension\b", r"\bbp (?:is )?(?:high|low)\b",
    ), {"cardiology": 2, "general-medicine": 2}),
    Concept("heart_followup", "Heart check-up or known heart condition", "Heart & circulation", (
        r"\bheart (?:problem|disease|condition|check ?up|patient|valve)\b", r"\bcholesterol\b", r"\becg\b", r"\bstent\b",
    ), {"cardiology": 3}),
    Concept("leg_swelling", "Swelling of legs or feet", "Heart & circulation", (
        r"\b(?:swollen|swelling (?:in|of)) " + _POSS + r"(?:legs?|feet|foot|ankles?)\b",
        r"\b(?:legs?|feet|ankles?) (?:are |is )?(?:swollen|swelling)\b", r"\bvaricose veins?\b",
    ), {"general-medicine": 2, "cardiology": 1, "nephrology": 1}),

    # --- Digestive -------------------------------------------------------------
    Concept("abdominal_pain", "Stomach / abdominal pain", "Digestive system", (
        r"\b(?:stomach|abdominal|abdomen|belly|tummy)\s?(?:pain|ache|cramps?|hurts|upset)\b",
        r"\b(?:pain|cramps?) in " + _POSS + r"(?:stomach|abdomen|belly|tummy)\b", r"\bstomachache\b",
    ), {"gastroenterology": 3, "general-medicine": 1, "general-surgery": 1}),
    Concept("indigestion", "Acidity, gas or indigestion", "Digestive system", (
        r"\b(?:acidity|acid reflux|reflux|heartburn|indigestion|gas|gastric|bloating|bloated|gastritis|flatulence|burping)\b",
    ), {"gastroenterology": 3}),
    Concept("bowel_vomiting", "Diarrhoea, constipation, nausea or vomiting", "Digestive system", (
        r"\b(?:diarrh(?:o)?ea|loose motions?|loose stools?|constipat(?:ion|ed)|vomiting|vomit|nausea|nauseous|throwing up|food poisoning)\b",
    ), {"gastroenterology": 2, "general-medicine": 2}),
    Concept("liver", "Jaundice or liver concern", "Digestive system", (
        r"\b(?:jaundice|yellow (?:eyes|skin)|liver|hepatitis|fatty liver)\b",
    ), {"gastroenterology": 3}),
    Concept("anorectal", "Piles, fissure or anal pain", "Digestive system", (
        r"\b(?:piles|haemorrhoids|hemorrhoids|fissure|fistula|anal (?:pain|bleeding|itching)|pain (?:while|when) passing stools?)\b",
    ), {"general-surgery": 3, "gastroenterology": 1}),
    Concept("hernia_lump", "Hernia or groin/abdominal lump", "Digestive system", (
        r"\bhernia\b", r"\b(?:lump|swelling|bulge) in " + _POSS + r"(?:groin|abdomen|belly|navel)\b",
    ), {"general-surgery": 3}),
    Concept("gi_bleeding_minor", "Blood in stool", "Digestive system", (
        r"\bblood in " + _POSS + r"(?:stool|stools|poo|motion)\b", r"\bblack (?:tarry )?stools?\b", r"\bbloody stools?\b",
        r"\brectal bleeding\b",
    ), {"gastroenterology": 3, "general-surgery": 1}),

    # --- Urinary & kidney ---------------------------------------------------------
    Concept("urinary", "Urinary symptoms", "Urinary & kidney", (
        r"\bburning (?:urine|urination|sensation (?:while|when) urinating|while urinating|when urinating|during urination|while peeing)\b",
        r"\bpainful urination\b", r"\bpain (?:while|when|during) (?:urinating|passing urine|peeing)\b",
        r"\bfrequent urination\b", r"\burinating (?:frequently|often|a lot)\b", r"\b(?:uti|urine infection|urinary (?:tract )?infection)\b",
        r"\bdifficulty (?:passing urine|urinating)\b", r"\bweak (?:urine )?stream\b", r"\burine (?:leak|leakage|leaking|retention)\b",
        r"\bcannot pass urine\b", r"\bprostate\b",
    ), {"urology": 3, "general-medicine": 1}),
    Concept("kidney_stone", "Kidney stone or flank pain", "Urinary & kidney", (
        r"\b(?:kidney|renal) stones?\b", r"\bstones? in " + _POSS + r"kidneys?\b", r"\bflank pain\b",
        r"\bpain in " + _POSS + r"(?:side|flank)\b",
    ), {"urology": 3, "nephrology": 1}),
    Concept("blood_in_urine", "Blood in urine", "Urinary & kidney", (
        r"\bblood in " + _POSS + r"urine\b", r"\b(?:red|bloody) urine\b", r"\bha?ematuria\b",
    ), {"urology": 3}),
    Concept("kidney_function", "Kidney function or dialysis concern", "Urinary & kidney", (
        r"\bkidney (?:problem|problems|disease|failure|function)\b", r"\bcreatinine\b", r"\bdialysis\b", r"\bprotein in " + _POSS + r"urine\b",
    ), {"nephrology": 3, "urology": 1}),

    # --- Brain & nerves (non-emergency) ---------------------------------------------
    Concept("headache", "Headache", "Brain & nerves", (
        r"\bheadaches?\b", r"\bhead (?:pain|ache|hurts|is hurting)\b",
    ), {"neurology": 2, "general-medicine": 2}),
    Concept("migraine", "Recurring or migraine-type headaches", "Brain & nerves", (
        r"\bmigraines?\b", r"\b(?:frequent|recurring|repeated|daily|chronic) headaches?\b",
    ), {"neurology": 3}),
    Concept("dizziness", "Dizziness or balance problems", "Brain & nerves", (
        r"\bdizz(?:y|iness)\b", r"\bvertigo\b", r"\bspinning sensation\b", r"\blight ?headed\b", r"\bfeel(?:ing)? faint\b",
        r"\b(?:off balance|loss of balance|losing balance)\b",
    ), {"general-medicine": 2, "neurology": 2, "ent": 1}),
    Concept("numbness_tingling", "Numbness or tingling", "Brain & nerves", (
        r"\bnumbness\b", r"\btingling\b", r"\bpins and needles\b", r"\bnumb\b", r"\bburning feet\b",
    ), {"neurology": 3}),
    Concept("stroke_followup", "Follow-up after a previous stroke", "Brain & nerves", (
        r"\b(?:had|history of|previous|old|past) (?:a )?stroke\b", r"\bstroke (?:follow ?-?up|recovery|rehab|rehabilitation)\b",
        r"\bafter (?:a|my|his|her) stroke\b",
    ), {"neurology": 3, "physiotherapy": 1}),
    Concept("tremor_memory", "Tremor or memory concern", "Brain & nerves", (
        r"\btremors?\b", r"\b(?:shaking|trembling) hands\b", r"\bhands (?:shaking|trembling)\b",
        r"\bmemory (?:loss|problems?)\b", r"\bforgetful(?:ness)?\b", r"\bforgetting things\b", r"\bepilepsy\b", r"\bparkinson",
    ), {"neurology": 3}),

    # --- Teeth & mouth ---------------------------------------------------------------
    Concept("dental", "Tooth or gum concern", "Teeth & mouth", (
        r"\b(?:tooth|teeth|toothache|molar|wisdom tooth|gums?|cavity|cavities|dental|braces|dentures?|root canal|tooth filling)\b",
        r"\bbleeding gums\b", r"\bgum (?:bleeding|swelling|pain)\b",
    ), {"dentistry": 3}),
    Concept("mouth", "Mouth ulcer or jaw pain", "Teeth & mouth", (
        r"\bmouth ulcers?\b", r"\bjaw pain\b", r"\bbad breath\b", r"\bpain in " + _POSS + r"jaw\b",
    ), {"dentistry": 2, "general-medicine": 1}),

    # --- Women's health --------------------------------------------------------------
    Concept("menstrual", "Period or gynaecological concern", "Women's health", (
        r"\b(?:periods?|menstrua(?:l|tion)|menses)\b.{0,25}\b(?:pain|painful|irregular|heavy|missed|late|delayed|problem|problems|cramps?)\b",
        r"\b(?:irregular|heavy|painful|missed|late|delayed) (?:periods?|menstruation|cycles?)\b",
        r"\b(?:pcos|pcod|white discharge|vaginal (?:discharge|itching|infection)|menopause|hot flushes|hot flashes|period cramps)\b",
    ), {"obstetrics-gynaecology": 3}),
    Concept("pregnancy", "Pregnancy care", "Women's health", (
        r"\bpregnan(?:t|cy)\b", r"\b(?:antenatal|prenatal) (?:care|check ?up|visit)\b", r"\bexpecting a baby\b", r"\btrimester\b",
    ), {"obstetrics-gynaecology": 3}),
    Concept("fertility", "Difficulty conceiving", "Women's health", (
        r"\binfertility\b", r"\btrying to conceive\b", r"\b(?:cannot|unable to|not able to) (?:conceive|get pregnant)\b",
        r"\bivf\b", r"\bfertility\b",
    ), {"fertility-ivf": 3, "obstetrics-gynaecology": 2}),
    Concept("breast", "Breast lump or pain", "Women's health", (
        r"\bbreast (?:lump|pain|swelling|discharge)\b", r"\blump in " + _POSS + r"breast\b",
    ), {"general-surgery": 3, "obstetrics-gynaecology": 1, "oncology": 1}),

    # --- Mental health (non-crisis; crisis is a red flag) ----------------------------
    Concept("mental_health", "Mood, anxiety, sleep or stress concern", "Mental health", (
        r"\b(?:anxiety|anxious|panic attacks?|depress(?:ed|ion)|low mood|feeling (?:sad|low|hopeless)|stress(?:ed)?|insomnia|mood swings|ocd)\b",
        r"\b(?:cannot sleep|trouble sleeping|difficulty sleeping|sleep problems?|not sleeping)\b",
        r"\b(?:hallucinat\w*|hearing voices|addiction|alcohol (?:problem|addiction|dependence)|drug addiction)\b",
    ), {"psychiatry-mental-health": 3}),

    # --- General / whole body ------------------------------------------------------------
    Concept("fever", "Fever or chills", "General / whole body", (
        r"\bfever(?:ish)?\b", r"\bhigh temperature\b", r"\bchills\b", r"\bshivering\b",
    ), {"general-medicine": 3}),
    Concept("fatigue", "Tiredness or weakness", "General / whole body", (
        r"\b(?:tired|tiredness|fatigue|weakness|low energy|lethargic|lethargy|exhausted|body ?aches?|body pain)\b",
    ), {"general-medicine": 2}),
    Concept("weight_appetite", "Weight or appetite change", "General / whole body", (
        r"\b(?:weight (?:loss|gain)|losing weight|gaining weight|loss of appetite|not hungry|poor appetite)\b",
    ), {"general-medicine": 2}),
    Concept("diabetes_thyroid", "Blood sugar or thyroid concern", "Hormones & metabolism", (
        r"\b(?:diabetes|diabetic|blood sugar|sugar (?:level|levels|is high|is low)|high sugar|excessive thirst|thyroid)\b",
    ), {"general-medicine": 2, "diabetes-care": 2}),
    Concept("checkup", "General health check-up", "General / whole body", (
        r"\b(?:health|general|routine|full body|medical|annual) check ?-?ups?\b",
    ), {"general-medicine": 3}),
    Concept("lump_general", "Lump or swelling", "General / whole body", (
        r"\b(?:lump|lumps|growth|swelling in " + _POSS + r"neck|swollen glands?|lymph nodes?)\b",
    ), {"general-surgery": 2, "general-medicine": 1}),
    Concept("cancer_care", "Cancer care / follow-up", "Cancer care", (
        r"\b(?:cancer|tumou?r|chemotherapy|chemo|radiotherapy|oncology)\b",
    ), {"oncology": 3}),
    Concept("allergy_mild", "Allergy", "General / whole body", (
        r"\ballerg(?:y|ies|ic)\b",
    ), {"general-medicine": 2, "dermatology": 1, "ent": 1}),
    Concept("ayurveda_request", "Preference for Ayurvedic care", "Traditional medicine", (
        r"\bayurved(?:a|ic)\b", r"\bpanchakarma\b", r"\bherbal treatment\b",
    ), {"ayurveda": 3}),
)

# Explicit requests for a type of clinician ("I want to see a dentist").
EXPLICIT_REQUESTS: tuple[tuple[str, str], ...] = (
    (r"\b(?:cardiologist|heart (?:specialist|doctor))\b", "cardiology"),
    (r"\b(?:dentist|dental clinic|dental surgeon)\b", "dentistry"),
    (r"\b(?:eye (?:doctor|specialist|hospital)|ophthalmologist)\b", "ophthalmology"),
    (r"\b(?:skin (?:doctor|specialist)|dermatologist)\b", "dermatology"),
    (r"\b(?:orthop(?:a)?edic(?: doctor| surgeon| specialist)?|orthop(?:a)?edist|bone (?:doctor|specialist))\b", "orthopaedics"),
    (r"\b(?:ent(?: doctor| specialist)?|ear nose (?:and )?throat)\b", "ent"),
    (r"\b(?:gyn(?:a)?ecologist|gynae|lady doctor|obstetrician)\b", "obstetrics-gynaecology"),
    (r"\bneurologist\b", "neurology"),
    (r"\bneurosurgeon\b", "neurosurgery"),
    (r"\burologist\b", "urology"),
    (r"\bnephrologist\b", "nephrology"),
    (r"\b(?:p(?:a)?ediatrician|child specialist|children'?s doctor)\b", "paediatrics"),
    (r"\b(?:psychiatrist|psychologist|counsellor|counselor)\b", "psychiatry-mental-health"),
    (r"\bphysiotherapist\b", "physiotherapy"),
    (r"\bgastroenterologist\b", "gastroenterology"),
    (r"\b(?:pulmonologist|chest (?:doctor|specialist|physician))\b", "pulmonology"),
    (r"\b(?:oncologist|cancer specialist)\b", "oncology"),
    (r"\b(?:general physician|family doctor|general doctor|physician)\b", "general-medicine"),
    (r"\b(?:general surgeon|surgeon)\b", "general-surgery"),
    (r"\brheumatologist\b", "rheumatology"),
    (r"\b(?:diabetologist|diabetes (?:doctor|specialist))\b", "diabetes-care"),
    (r"\bplastic surgeon\b", "plastic-surgery"),
    (r"\b(?:fertility (?:clinic|specialist|doctor)|ivf (?:clinic|centre|center))\b", "fertility-ivf"),
)

# Child context: phrases that indicate the person described is a child.
CHILD_PATTERNS: tuple[str, ...] = (
    r"\b(?:child|children|kid|kids|toddler|baby|babies|infant|newborn|new born)\b",
    r"\b(?:[1-9]|1[0-5]|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)[ -](?:year|yr)s?[ -]old\b",
    r"\b(?:\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven) (?:month|months|week|weeks|day|days) old\b",
)
NEWBORN_PATTERNS: tuple[str, ...] = (
    r"\b(?:newborn|new born|neonate)\b",
    r"\b(?:\d{1,2}|one|two|three|four) (?:week|weeks|day|days) old\b",
    r"\bpremature\b",
)
