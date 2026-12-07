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
    "flat": "clean modern flat vector illustration, simple geometric shapes, limited bright palette, no gradients",
}


def key(look: str) -> str:
    return look if look in LOOKS else "real"


def suffix(look: str) -> str:
    return LOOKS[key(look)] + ", no text, no watermark, no logo"


def is_real(look: str) -> bool:
    return key(look) == "real"


INDIA_CTX = ("authentic Indian scene, Indian people with warm brown skin and black hair, everyday Indian clothing "
             "(cotton saree or salwar-kurta for women, kurta or shirt with dhoti/trousers and a gamchha for men, school uniforms for students), "
             "realistic central-India (Chhattisgarh) surroundings: mud-and-tile village houses, sal and mahua trees, red-earth lanes, paddy fields, "
             "or an ordinary Indian small-town street, government office, clinic or school where the scene needs it")
NEG_BASE = ("text, letters, words, numbers, signboards, logos, watermark, western people, european or caucasian faces, american suburb, snow, "
            "skyscraper city, deformed hands, extra fingers, distorted or melted faces, blurry, low quality")


def india_context() -> str:
    return INDIA_CTX


def negative(look: str) -> str:
    return NEG_BASE + (", cartoon, illustration, painting" if is_real(look) else "")
