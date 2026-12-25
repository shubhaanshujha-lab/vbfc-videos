"""वीडियो की 'शैली' (look)। कुंजियाँ पैनल (vopts.php) जैसी ही हैं। 'real' के सिवा हर शैली AI चित्र से बनती है।
नोट: यह किसी असली फ़िल्म/स्टूडियो/पात्र की नक़ल नहीं; सिर्फ़ मिलता-जुलता दृश्य-अंदाज़ है (इसलिए प्रॉम्प्ट में किसी ब्रांड का नाम नहीं)।"""
LOOKS = {
    "real": "documentary photography style, natural light, realistic",
    "cartoon": "colourful friendly cartoon illustration, thick clean outlines, bright flat colours, cheerful, 2D cartoon",
    "kids": "children's picture-book illustration, very simple cute shapes, bright primary colours, smiling characters, soft rounded style",
    "bollywood": "dramatic Indian film-poster style, rich saturated colours, golden hour glow, cinematic hero framing, festive energy",
    "hollywood": "big-budget cinematic film still, anamorphic lighting, shallow depth of field, teal and orange grading, epic wide shot",
    "pixar3d": "soft-lit 3D animated feature film style, expressive rounded characters, glossy textures, warm cinematic lighting, high-quality 3D render",
    "anime": "Japanese anime style illustration, clean line art, vibrant colours, detailed sky and background",
    "comic": "comic book illustration, bold ink outlines, halftone shading, dynamic composition, vivid colours",
    "watercolor": "soft watercolour painting, gentle washes of colour, paper texture, hand-painted feel",
    "folk": "Gond tribal folk art of central India, intricate dots and lines filling the shapes, flat bold earthy colours, trees birds and animals motif",
    "flat2d_vbfc": "clean modern flat vector illustration, simple geometric shapes, limited bright palette, no gradients",
    "flat2d_4thcolumn": "clean modern flat vector illustration, simple geometric shapes, limited bright palette, no gradients",
    "flat2d_glovis": "clean modern flat vector illustration, simple geometric shapes, limited bright palette, no gradients",
    "sketch_vbfc": "simple black ink stick figure line drawing on white background",
    "sketch_4thcolumn": "simple black ink stick figure line drawing on white background",
    "sketch_glovis": "simple black ink stick figure line drawing on white background",
    "chalk_vbfc": "simple black ink stick figure line drawing on white background",
    "chalk_4thcolumn": "simple black ink stick figure line drawing on white background",
    "chalk_glovis": "simple black ink stick figure line drawing on white background",
    "flat": "clean modern flat vector illustration, simple geometric shapes, limited bright palette, no gradients",
}


def key(look: str) -> str:
    return look if look in LOOKS else "real"


def suffix(look: str) -> str:
    return LOOKS[key(look)] + ", no text, no watermark, no logo"


def is_real(look: str) -> bool:
    return key(look) == "real"


INDIA_CTX = "set in India, Indian people in everyday Indian clothing"   # छोटा रखें: लंबा संदर्भ दृश्य-वर्णन को दबा देता है (हर तस्वीर एक-सी खेत वाली बन जाती है)
NEG_BASE = ("text, letters, words, numbers, signboards, logos, watermark, western people, european or caucasian faces, american suburb, snow, "
            "skyscraper city, deformed hands, extra fingers, distorted or melted faces, blurry, low quality")


def india_context(prompt: str = "") -> str:
    """दृश्य-वर्णन में लोग हों तभी पहनावे का संकेत; वरना सिर्फ़ 'India'। (वर्णन ही मुख्य है, संदर्भ बस हल्का सहारा)"""
    p = (prompt or "").lower()
    if any(w in p for w in ("man", "woman", "farmer", "student", "child", "girl", "boy", "people", "family", "official", "worker", "villager", "elder")):
        return INDIA_CTX
    return "set in India"


def negative(look: str) -> str:
    return NEG_BASE + (", cartoon, illustration, painting" if is_real(look) else "")
