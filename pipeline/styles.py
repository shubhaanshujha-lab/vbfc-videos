"""वीडियो की शैलियाँ (श्रेणियाँ): रंग, संगीत का मिज़ाज, AI के लिए लहज़ा।"""

SAFFRON, BLUE, GREEN = "#F28C38", "#0F5A96", "#3A9A3F"

STYLES = {
    "ngo": {
        "hi": "NGO / समाज सेवा", "en": "NGO / Community work",
        "accent": SAFFRON, "bg1": "#0F5A96", "bg2": "#0A3C69", "mood": "warm",
        "tag_hi": "VBFC सेवा", "tag_en": "VBFC Seva",
        "tone": "Warm, human, hopeful NGO storytelling. Focus on people, community, dignity and what ordinary "
                "villagers/volunteers can do. Avoid exaggerated claims about VBFC's own results; do not invent numbers.",
        "queries": ["village community india", "volunteers helping people", "rural india children", "india farmers field"],
        "tags": "#VBFC #समाजसेवा #बस्तर #छत्तीसगढ़",
    },
    "education": {
        "hi": "शिक्षा / ज्ञानवर्धक", "en": "Educational",
        "accent": "#F2B544", "bg1": "#0F5A96", "bg2": "#072C4D", "mood": "bright",
        "tag_hi": "जानिए", "tag_en": "Learn",
        "tone": "Clear teacher-like explanation, simple examples from everyday Indian life, step by step.",
        "queries": ["classroom india", "books learning", "student studying", "science experiment"],
        "tags": "#VBFC #शिक्षा #ज्ञान #जानिए",
    },
    "useful": {
        "hi": "बहुत काम की बातें", "en": "Useful tips",
        "accent": "#3A9A3F", "bg1": "#14532D", "bg2": "#0B3320", "mood": "bright",
        "tag_hi": "काम की बात", "tag_en": "Useful tip",
        "tone": "Practical, punchy life tips and checklists. Each point is actionable. Hook in the first line.",
        "queries": ["people discussing india", "smartphone usage", "family india home", "healthy lifestyle"],
        "tags": "#VBFC #कामकीबात #टिप्स #जानकारी",
    },
    "students": {
        "hi": "विद्यार्थियों के लिए", "en": "For students",
        "accent": "#FFC38A", "bg1": "#0F5A96", "bg2": "#173E7A", "mood": "bright",
        "tag_hi": "विद्यार्थी", "tag_en": "Students",
        "tone": "Encouraging mentor talking to school/college students: study habits, exams, scholarships, "
                "confidence. Friendly and motivating, never preachy.",
        "queries": ["student studying", "school children india", "college students", "exam preparation"],
        "tags": "#VBFC #विद्यार्थी #पढ़ाई #छात्र",
    },
    "youth": {
        "hi": "युवाओं के लिए", "en": "For youth",
        "accent": "#F28C38", "bg1": "#3B1D6E", "bg2": "#1A0F3D", "mood": "epic",
        "tag_hi": "युवा", "tag_en": "Youth",
        "tone": "Energetic, direct and motivating, for young people 16-30: skills, discipline, responsibility, "
                "being useful to society. Short, powerful sentences.",
        "queries": ["young people india", "youth teamwork", "young entrepreneur", "sunrise running"],
        "tags": "#VBFC #युवा #प्रेरणा #भारत",
    },
    "jobs": {
        "hi": "रोज़गार / करियर", "en": "Jobs & career",
        "accent": "#3A9A3F", "bg1": "#0B4F6C", "bg2": "#06293B", "mood": "calm",
        "tag_hi": "रोज़गार", "tag_en": "Jobs",
        "tone": "Practical employment guidance: how to apply, documents, skills, interview basics, safe-job "
                "warnings. Never promise a job or specific vacancy/salary/date unless it is in the given text; "
                "tell viewers to confirm on the official notification.",
        "queries": ["job interview", "office work india", "skill training workshop", "resume application"],
        "tags": "#VBFC #रोज़गार #करियर #नौकरी",
    },
    "schemes": {
        "hi": "शासकीय योजनाएँ", "en": "Government schemes",
        "accent": SAFFRON, "bg1": "#0F5A96", "bg2": "#0A2F57", "mood": "calm",
        "tag_hi": "योजना", "tag_en": "Scheme",
        "tone": "Neutral, accurate public-information style about government schemes: who is eligible, benefits, "
                "documents, how to apply. STRICT: do not invent amounts, dates, eligibility or website names that "
                "are not in the given text or are not certain; use cautious wording ('सामान्यतः', 'नियम बदल सकते हैं') "
                "and end by telling viewers to confirm at the official portal / local office.",
        "queries": ["india government office", "farmers india", "rural india women", "documents application form"],
        "tags": "#VBFC #सरकारीयोजना #जानकारी #योजना",
    },
    "history": {
        "hi": "इतिहास की बातें", "en": "History",
        "accent": "#F2B544", "bg1": "#5A2E0E", "bg2": "#2B1606", "mood": "epic",
        "tag_hi": "इतिहास", "tag_en": "History",
        "tone": "Storytelling about Indian/Bastar/Chhattisgarh history. Accuracy first: use only well-established "
                "facts; where uncertain say 'माना जाता है'. No communal or inflammatory framing; respectful of all "
                "communities and tribes.",
        "queries": ["ancient temple india", "old fort india", "historic monument", "tribal culture india"],
        "tags": "#VBFC #इतिहास #भारत #छत्तीसगढ़",
    },
}

DEFAULT_STYLE = "ngo"


def get_style(key: str) -> dict:
    return STYLES.get(key) or STYLES[DEFAULT_STYLE]


OUTRO = {
    "hi": {"headline": "VBFC को फ़ॉलो करें", "sub": "vbfc.org.in",
           "narration": "ऐसी और उपयोगी जानकारी के लिए वी बी एफ सी वेलफ़ेयर फ़ाउंडेशन को फ़ॉलो करें, और इस वीडियो को अपनों के साथ साझा करें।"},
    "en": {"headline": "Follow VBFC", "sub": "vbfc.org.in",
           "narration": "For more useful information, follow VBFC Welfare Foundation and share this video with your people."},
}


try:
    from .langs import OUTRO as _LO
    OUTRO.update(_LO)
except Exception:  # pragma: no cover
    pass
