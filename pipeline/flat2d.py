"""फ्लैट 2D एक्सप्लेनर शैली: स्क्रिप्ट के दृश्य (title/point/stat/quote/outro) अपने-आप
SVG-एनिमेशन बनकर Chromium (Playwright) से फ़्रेम-दर-फ़्रेम रेंडर होते हैं।

लुक-कुंजियाँ: flat2d_vbfc, flat2d_4thcolumn, flat2d_glovis  (ब्रांड = चेहरा/रंग/अंतिम कार्ड)।
नया ब्रांड जोड़ना हो तो BRANDS में एक प्रविष्टि जोड़ें; लोगो assets/brands/<कुंजी>.png में रखें
(न हो तो नाम का मोनोग्राम बनता है)। सिर्फ़ खड़ी (9:16) वीडियो; लंबी/आड़ी वीडियो पुराने रेंडरर से बनती है।
"""
import json, os, re, subprocess
from .common import log, ffmpeg
from . import sketch

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(os.path.dirname(HERE), "assets")
FONTS = os.path.join(ASSETS, "fonts")
W, H, FPS = 720, 1280, 30

BRANDS = {
    "vbfc": {
        "name": "VBFC WELFARE FOUNDATION", "tag": "Seva · Shiksha · Samriddhi",
        "full": "Viksit Bharat Fourth Column Welfare Foundation", "line": "सेवा · शिक्षा · समृद्धि",
        "foot": "VBFC Welfare Foundation · www.vbfc.org.in", "site": "www.vbfc.org.in", "follow": "फ़ॉलो करें · @vbfc.org.in",
        "logo": "brands/vbfc.png", "mono": "VB",
        "bg": "#F3E9D8", "dot": "#E3D3B8", "bar": "#1F3D26", "accent": "#D9A441", "title": "#1F4D2B", "sub": "#8a6a1f",
        "c1": "#2F5D3A", "c2": "#B8553A", "c3": "#3E6A8A", "c4": "#C9607A", "endbg": "#1F3D26",
        "endline": "Empowering People | Strengthening Communities",
        "endline2": "Building Viksit Bharat 2047",
    },
    "4thcolumn": {
        "name": "4TH COLUMN", "tag": "Franchisee of Lead India",
        "full": "4th Column", "line": "सच · सवाल · समाधान",
        "foot": "4th Column · www.4thcolumn.in", "site": "www.4thcolumn.in", "follow": "फ़ॉलो करें · @4thcolumn.in",
        "logo": "brands/4thcolumn.png", "mono": "4C",
        "bg": "#F4F1EA", "dot": "#E2DCCD", "bar": "#14213D", "accent": "#E63946", "title": "#14213D", "sub": "#B3262F",
        "c1": "#14213D", "c2": "#E63946", "c3": "#2A6F97", "c4": "#E9A03B", "endbg": "#14213D",
        "endline": "Hindi digital news edition", "endline2": "Lead India · Bastar",
    },
    "glovis": {
        "name": "GLOBAL VISION", "tag": "IT Consultancy & Services",
        "full": "Global Vision", "line": "Innovate · Build · Grow",
        "foot": "Global Vision · www.glovis.in", "site": "www.glovis.in", "follow": "Follow · @glovis.in",
        "logo": "brands/glovis.png", "mono": "GV",
        "bg": "#EEF3F8", "dot": "#D6E1EC", "bar": "#0B2A4A", "accent": "#F28C38", "title": "#0B2A4A", "sub": "#2A6F97",
        "c1": "#0F5A96", "c2": "#F28C38", "c3": "#3A9A3F", "c4": "#7B4FC2", "endbg": "#0B2A4A",
        "endline": "IT consultancy & services from India", "endline2": "Websites · Apps · Software",
    },
}


def brand_for(look: str):
    """look 'flat2d_vbfc' → ब्रांड-शब्दकोश; ऐसा लुक न हो तो None।"""
    look = look or ""
    style = look.split("_", 1)[0]
    if style not in ("flat2d", "sketch", "chalk"):
        return None
    k = look.split("_", 1)[1] if "_" in look else "vbfc"
    b = dict(BRANDS.get(k) or BRANDS["vbfc"], key=k if k in BRANDS else "vbfc")
    if style != "flat2d":   # स्टिक-फ़िगर कहानी (सफ़ेद बोर्ड / ब्लैकबोर्ड)
        b["sketch"] = style
    return b


# विषय के शब्दों से चित्र चुनना (हिंदी + अंग्रेज़ी)
MOTIFS = [
    ("money", r"₹|रुपय|पैसा|धन|बजट|खर्च|राशि|फ़ीस|फीस|वेतन|छात्रवृत्ति|भुगतान|बैंक|loan|ऋण|money|budget|fee|pay|bank|price|cost"),
    ("doc", r"आवेदन|फ़ॉर्म|फॉर्म|दस्तावेज|कागज|प्रमाण|रिकॉर्ड|आधार|राशन|कार्ड|नियम|कानून|अधिकार|document|form|apply|card|rule|law|right"),
    ("school", r"शिक्षा|स्कूल|पढ़|छात्र|विद्यार्थ|परीक्षा|कॉलेज|किताब|ज्ञान|school|study|student|exam|learn|book"),
    ("health", r"स्वास्थ्य|अस्पताल|दवा|बीमारी|टीका|इलाज|सेहत|स्वच्छ|health|hospital|doctor|medicine|vaccine"),
    ("farm", r"किसान|खेत|फसल|खेती|पौधा|पेड़|पर्यावरण|जल|पानी|मौसम|farm|crop|plant|tree|water|rain"),
    ("phone", r"मोबाइल|फ़ोन|फोन|ऑनलाइन|इंटरनेट|ऐप|साइबर|डिजिटल|सॉफ्टवेयर|वेबसाइट|phone|online|app|cyber|digital|software|website"),
    ("shield", r"सुरक्षा|धोखा|ठगी|चेतावनी|सावधान|अपराध|पुलिस|नशा|scam|fraud|safe|security|warning|crime"),
    ("work", r"नौकरी|रोज़गार|रोजगार|काम|व्यापार|कारोबार|हुनर|कौशल|job|work|career|skill|business"),
    ("vote", r"चुनाव|वोट|मतदान|सरपंच|पंच|ग्राम सभा|सभा|सरकार|योजना|विधायक|सांसद|vote|election|scheme|government"),
    ("people", r"महिला|बच्च|परिवार|समाज|लोग|समुदाय|युवा|बुज़ुर्ग|women|child|family|people|youth|community"),
]


NEW_MOTIFS = [
    ("space", r"उपग्रह|नासा|अंतरिक्ष|इसरो|चंद्र|रॉकेट|सैटेलाइट|satellite|nasa|space|isro|rocket|moon|orbit"),
    ("fire", r"आग|विस्फोट|धमाका|जल गय|जली|fire|blast|explosion"),
    ("vehicle", r"सड़क|हादसा|दुर्घटना|गाड़ी|वाहन|ट्रक|टक्कर|यातायात|बाइक|road|accident|vehicle|traffic|truck"),
    ("train", r"रेल|ट्रेन|स्टेशन|train|railway"),
    ("scales", r"न्यायालय|अदालत|कोर्ट|हाईकोर्ट|फ़ैसला|फैसला|जज|सज़ा|सजा|court|judge|verdict"),
    ("sports", r"क्रिकेट|मैच|खिलाड़ी|ओलंपिक|टूर्नामेंट|ट्रॉफी|cricket|match|sport|player|olympic|trophy"),
    ("bolt", r"बिजली|ऊर्जा|सोलर|power|electric|energy|solar"),
    ("temple", r"मंदिर|पूजा|त्योहार|उत्सव|दीपावली|temple|festival|puja"),
    ("weather", r"बारिश|ठंड|कोहरा|तूफ़ान|तूफान|बाढ़|गर्मी|तापमान|मौसम|rain|storm|flood|weather|cold"),
    ("water", r"नदी|बांध|पेयजल|तालाब|जलाशय|river|dam|drinking"),
    ("globe", r"दुनिया|विश्व|अंतरराष्ट्रीय|अंतर्राष्ट्रीय|वैश्विक|पृथ्वी|धरती|globe|world|earth|international|global"),
    ("calendar", r"तारीख|तिथि|कैलेंडर|date|calendar|schedule"),
    ("camera", r"तस्वीर|फोटो|फ़ोटो|वीडियो|कैमरा|photo|picture|image|camera|video"),
]


def pick_motif(sc: dict, i: int) -> str:
    if sc.get("motif"):
        return sc["motif"]
    own = " ".join([sc.get("headline") or "", sc.get("visual_query") or "", " ".join(sc.get("bullets") or []),
                    sc.get("narration") or ""]).lower()
    ctx = (sc.get("ctx") or "").lower()
    # पहले इस दृश्य के अपने शब्द (विशिष्ट विषय पहले), फिर पूरी ख़बर का संदर्भ; कुछ न मिले तो तटस्थ "ख़बर" चित्र
    for txt in (own, ctx):
        if not txt:
            continue
        for name, rx in NEW_MOTIFS + MOTIFS:
            if re.search(rx, txt):
                return name
    return "news"


def split_lines(text: str, per: int = 22, maxlines: int = 2):
    """कैप्शन को ≤ maxlines पंक्तियों में शब्द-सीमा पर बाँटना।"""
    words = (text or "").split()
    lines, cur = [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > per:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return [lines[k:k + maxlines] for k in range(0, len(lines), maxlines)] or [[""]]


def caption_pages(narration: str, lead: float, dur: float):
    """[(शुरू, [पंक्ति1, पंक्ति2]), ...] — अक्षरों के अनुपात में समय बाँटकर।"""
    pages = split_lines(narration)
    tot = sum(len(" ".join(p)) for p in pages) or 1
    t0, t1 = lead, max(lead + 1.0, dur - 0.25)
    out, acc = [], 0
    for p in pages:
        out.append((t0 + (t1 - t0) * acc / tot, p))
        acc += len(" ".join(p))
    return out


PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{font-family:MK;font-weight:400;src:url(%(F)s/mukta-devanagari-400-normal.woff2)}
@font-face{font-family:MK;font-weight:700;src:url(%(F)s/mukta-devanagari-700-normal.woff2)}
@font-face{font-family:MK;font-weight:800;src:url(%(F)s/mukta-devanagari-800-normal.woff2)}
@font-face{font-family:MK;font-weight:400;unicode-range:U+0000-00FF;src:url(%(F)s/mukta-latin-400-normal.woff2)}
@font-face{font-family:MK;font-weight:700;unicode-range:U+0000-00FF;src:url(%(F)s/mukta-latin-700-normal.woff2)}
@font-face{font-family:MK;font-weight:800;unicode-range:U+0000-00FF;src:url(%(F)s/mukta-latin-800-normal.woff2)}
html,body{margin:0;background:%(bg)s;overflow:hidden}
svg{display:block;width:720px;height:1280px;font-family:MK,FreeSans,sans-serif}
.t{font-weight:800;text-anchor:middle}.s{font-weight:700;text-anchor:middle}
g.e{transform-box:fill-box;transform-origin:center}
</style></head><body>
<svg id="v" viewBox="0 0 720 1280" xmlns="http://www.w3.org/2000/svg">
<defs><pattern id="dots" width="36" height="36" patternUnits="userSpaceOnUse"><circle cx="6" cy="6" r="2" fill="%(dot)s"/></pattern></defs>
<rect width="720" height="1280" fill="%(bg)s"/><rect width="720" height="1280" fill="url(#dots)"/>
<g id="scene"></g>
<g id="chrome"></g>
</svg>
<script>
const B=%(brand)s, D=%(data)s;
const C={ink:'#2B2118',cream:B.bg,c1:B.c1,c2:B.c2,c3:B.c3,c4:B.c4,gold:B.accent,sand:B.dot,white:'#fff'};
const ease=p=>p<0?0:p>1?1:1-Math.pow(1-p,3);
const back=p=>{p=Math.max(0,Math.min(1,p));const c=1.9;return 1+(c+1)*Math.pow(p-1,3)+c*Math.pow(p-1,2)};
const cv=document.createElement('canvas').getContext('2d');
function wrap(txt,size,maxW,wt){cv.font=(wt||800)+' '+size+'px MK';const w=txt.split(/\s+/),L=[];let c='';
 for(const x of w){const t=c?c+' '+x:x;if(cv.measureText(t).width>maxW&&c){L.push(c);c=x}else c=t}if(c)L.push(c);return L}
function fitLines(txt,size,maxW,maxLines,min){let s=size,L=wrap(txt,s,maxW);while(L.length>maxLines&&s>(min||30)){s-=4;L=wrap(txt,s,maxW)}return [L,s]}
const T=(x,y,txt,sz=64,fill=C.ink,cls='t')=>`<text class="${cls}" x="${x}" y="${y}" font-size="${sz}" style="fill:${fill}">${txt}</text>`;
const LINES=(x,y,L,sz,fill,gap)=>L.map((l,i)=>T(x,y+i*(gap||sz*1.15),l,sz,fill)).join('');
const stroke=`stroke="${C.ink}" stroke-width="5" stroke-linejoin="round"`;
const person=(x,y,col,s=1)=>`<g transform="translate(${x} ${y}) scale(${s})"><rect x="-24" y="-52" width="48" height="52" rx="20" fill="${col}" ${stroke}/><circle cx="0" cy="-74" r="22" fill="#F1C9A0" ${stroke}/><path d="M-22 -80 q22 -26 44 0" fill="${C.ink}"/></g>`;
const hut=(x,y,s=1,col=C.c2)=>`<g transform="translate(${x} ${y}) scale(${s})"><rect x="-50" y="-60" width="100" height="60" fill="${C.sand}" ${stroke}/><path d="M-66 -58 L0 -118 L66 -58 Z" fill="${col}" ${stroke}/><rect x="-14" y="-38" width="28" height="38" fill="${C.ink}"/></g>`;
const tree=(x,y,s=1)=>`<g transform="translate(${x} ${y}) scale(${s})"><rect x="-10" y="-80" width="20" height="80" fill="#7A4B2E" ${stroke}/><circle cx="0" cy="-116" r="58" fill="#4E8B52" ${stroke}/></g>`;
const ground=(y)=>`<rect x="0" y="${y}" width="720" height="${1060-y}" fill="${C.sand}"/><rect x="0" y="${y}" width="720" height="8" fill="${C.ink}"/>`;
const pill=(x,y,w,txt,col,fg,sz)=>`<g><rect x="${x-w/2}" y="${y-38}" width="${w}" height="68" rx="34" fill="${col}" ${stroke}/>${T(x,y+12,txt,sz||36,fg||'#fff')}</g>`;
const coin=(x,y,r,sym)=>`<g><circle cx="${x}" cy="${y}" r="${r}" fill="${C.gold}" ${stroke}/>${T(x,y+r*0.35,sym||'₹',r*1.1)}</g>`;
const MOT={
 money:(x,y)=>`<g transform="translate(${x} ${y})"><rect x="-130" y="-70" width="260" height="140" rx="16" fill="#fff" ${stroke}/>${coin(0,0,52)}<rect x="-110" y="-52" width="34" height="14" rx="7" fill="${C.c1}"/><rect x="76" y="38" width="34" height="14" rx="7" fill="${C.c1}"/></g>`,
 doc:(x,y)=>`<g transform="translate(${x} ${y})"><rect x="-90" y="-120" width="180" height="230" rx="12" fill="#fff" ${stroke}/>${[-70,-34,2,38].map(v=>`<rect x="-62" y="${v}" width="124" height="12" rx="6" fill="${C.sand}"/>`).join('')}<path d="M-50 74 l22 22 l50 -52" fill="none" stroke="${C.c1}" stroke-width="12" stroke-linecap="round"/></g>`,
 school:(x,y)=>`<g transform="translate(${x} ${y})"><rect x="-110" y="-40" width="220" height="110" fill="${C.sand}" ${stroke}/><path d="M-130 -38 L0 -110 L130 -38 Z" fill="${C.c2}" ${stroke}/><rect x="-22" y="8" width="44" height="62" fill="${C.ink}"/>${[-76,56].map(v=>`<rect x="${v}" y="-12" width="30" height="34" fill="${C.c3}" ${stroke}/>`).join('')}</g>`,
 health:(x,y)=>`<g transform="translate(${x} ${y})"><circle r="104" fill="#fff" ${stroke}/><rect x="-22" y="-66" width="44" height="132" rx="8" fill="${C.c2}"/><rect x="-66" y="-22" width="132" height="44" rx="8" fill="${C.c2}"/></g>`,
 farm:(x,y)=>`<g transform="translate(${x} ${y})">${tree(-70,70,1.0)}${tree(80,70,0.8)}<rect x="-150" y="70" width="300" height="12" fill="${C.ink}"/>${coin(0,-90,34,'☀')}</g>`,
 phone:(x,y)=>`<g transform="translate(${x} ${y})"><rect x="-70" y="-124" width="140" height="248" rx="26" fill="${C.ink}"/><rect x="-58" y="-104" width="116" height="196" rx="8" fill="#fff"/><circle cx="0" cy="-30" r="30" fill="${C.c3}"/><rect x="-40" y="22" width="80" height="12" rx="6" fill="${C.sand}"/><rect x="-40" y="46" width="56" height="12" rx="6" fill="${C.sand}"/></g>`,
 shield:(x,y)=>`<g transform="translate(${x} ${y})"><path d="M0 -120 L100 -80 L100 10 Q100 80 0 124 Q-100 80 -100 10 L-100 -80 Z" fill="${C.c1}" ${stroke}/><path d="M-42 4 l30 30 l56 -64" fill="none" stroke="#fff" stroke-width="16" stroke-linecap="round" stroke-linejoin="round"/></g>`,
 work:(x,y)=>`<g transform="translate(${x} ${y})"><rect x="-110" y="-50" width="220" height="140" rx="16" fill="${C.c2}" ${stroke}/><rect x="-44" y="-86" width="88" height="40" rx="12" fill="none" stroke="${C.ink}" stroke-width="10"/><rect x="-110" y="8" width="220" height="14" fill="${C.ink}"/><rect x="-16" y="-2" width="32" height="34" rx="6" fill="${C.gold}" ${stroke}/></g>`,
 vote:(x,y)=>`<g transform="translate(${x} ${y})"><rect x="-90" y="-20" width="180" height="130" rx="10" fill="${C.c2}" ${stroke}/><rect x="-46" y="-20" width="92" height="14" fill="${C.ink}"/><g transform="translate(0 -70)"><rect x="-34" y="-46" width="68" height="86" fill="#fff" ${stroke}/><path d="M-16 0l12 14 22-30" fill="none" stroke="${C.c1}" stroke-width="10" stroke-linecap="round"/></g></g>`,
 people:(x,y)=>`<g transform="translate(${x} ${y})">${person(-110,70,C.c3,1.5)}${person(0,84,C.c4,1.9)}${person(110,70,C.c1,1.5)}</g>`
};
Object.assign(MOT,{
 space:(x,y)=>`<g transform="translate(${x} ${y})"><circle r="92" fill="#4A90C8" ${stroke}/><path d="M-58 -26 q18 -36 54 -14 q-8 34 -30 34 q-14 0 -24 -20z" fill="#4E8B52"/><path d="M16 22 q36 -14 48 18 q-34 22 -48 -18z" fill="#4E8B52"/><ellipse rx="150" ry="44" transform="rotate(-24)" fill="none" stroke="${C.ink}" stroke-width="5" stroke-dasharray="14 10"/><g transform="translate(112 -72) rotate(-24)"><rect x="-56" y="-9" width="30" height="18" fill="${C.c2}" ${stroke}/><rect x="26" y="-9" width="30" height="18" fill="${C.c2}" ${stroke}/><rect x="-20" y="-16" width="40" height="32" rx="6" fill="${C.gold}" ${stroke}/></g></g>`,
 globe:(x,y)=>`<g transform="translate(${x} ${y})"><circle r="104" fill="#4A90C8" ${stroke}/><ellipse rx="44" ry="104" fill="none" stroke="${C.ink}" stroke-width="5"/><path d="M-104 0 H104 M-90 -52 H90 M-90 52 H90" stroke="${C.ink}" stroke-width="5" fill="none"/></g>`,
 camera:(x,y)=>`<g transform="translate(${x} ${y})"><rect x="-120" y="-70" width="240" height="160" rx="22" fill="${C.ink}"/><rect x="-50" y="-96" width="100" height="40" rx="10" fill="${C.ink}"/><circle cy="10" r="58" fill="#fff" ${stroke}/><circle cy="10" r="34" fill="#4A90C8" ${stroke}/><circle cx="86" cy="-44" r="10" fill="${C.gold}"/></g>`,
 calendar:(x,y)=>`<g transform="translate(${x} ${y})"><rect x="-110" y="-100" width="220" height="210" rx="18" fill="#fff" ${stroke}/><rect x="-110" y="-100" width="220" height="56" rx="18" fill="${C.c1}" ${stroke}/>${[-60,0,60].map(a=>[-10,40,90].map(b=>`<rect x="${a-18}" y="${b-8}" width="36" height="28" rx="6" fill="${C.sand}"/>`).join('')).join('')}</g>`,
 weather:(x,y)=>`<g transform="translate(${x} ${y})"><path d="M-90 20 q-40 0 -40 -36 q0 -36 44 -34 q14 -50 72 -40 q54 8 52 52 q50 -4 50 36 q0 22 -30 22 Z" fill="#fff" ${stroke}/>${[-60,-10,40].map(a=>`<path d="M${a} 50 l-12 40" stroke="#4A90C8" stroke-width="10" stroke-linecap="round"/>`).join('')}</g>`,
 fire:(x,y)=>`<g transform="translate(${x} ${y})"><path d="M0 -120 C30 -70 90 -40 80 30 C74 90 30 118 0 118 C-40 118 -86 84 -80 28 C-76 -10 -50 -20 -44 -56 C-20 -40 -10 -80 0 -120Z" fill="${C.c1}" ${stroke}/><path d="M0 -10 C20 20 50 30 40 66 C34 90 14 100 0 100 C-22 100 -44 84 -40 60 C-36 36 -10 30 0 -10Z" fill="${C.gold}"/></g>`,
 vehicle:(x,y)=>`<g transform="translate(${x} ${y})"><path d="M-130 30 V-10 L-90 -20 L-60 -70 H50 L90 -20 L130 -8 V30Z" fill="${C.c2}" ${stroke}/><path d="M-50 -54 H-6 V-20 H-76Z M6 -54 H42 L66 -20 H6Z" fill="#fff" ${stroke}/><circle cx="-76" cy="34" r="26" fill="${C.ink}"/><circle cx="76" cy="34" r="26" fill="${C.ink}"/><circle cx="-76" cy="34" r="10" fill="#fff"/><circle cx="76" cy="34" r="10" fill="#fff"/></g>`,
 train:(x,y)=>`<g transform="translate(${x} ${y})"><rect x="-90" y="-110" width="180" height="190" rx="26" fill="${C.c1}" ${stroke}/><rect x="-62" y="-84" width="124" height="70" rx="10" fill="#fff" ${stroke}/><circle cx="-44" cy="40" r="12" fill="${C.gold}"/><circle cx="44" cy="40" r="12" fill="${C.gold}"/><path d="M-70 110 L-100 140 M70 110 L100 140" stroke="${C.ink}" stroke-width="10"/></g>`,
 scales:(x,y)=>`<g transform="translate(${x} ${y})"><rect x="-8" y="-100" width="16" height="190" fill="${C.ink}"/><rect x="-60" y="84" width="120" height="22" rx="8" fill="${C.ink}"/><rect x="-120" y="-96" width="240" height="14" rx="7" fill="${C.ink}"/>${[-120,120].map(a=>`<path d="M${a} -88 L${a-44} 0 H${a+44}Z" fill="none" stroke="${C.ink}" stroke-width="5"/><path d="M${a-54} 0 H${a+54} q0 44 -54 44 q-54 0 -54 -44Z" fill="${C.gold}" ${stroke}/>`).join('')}</g>`,
 sports:(x,y)=>`<g transform="translate(${x} ${y})"><path d="M-70 -100 H70 V-30 Q70 40 0 50 Q-70 40 -70 -30Z" fill="${C.gold}" ${stroke}/><path d="M-70 -80 H-110 Q-110 -20 -64 -10 M70 -80 H110 Q110 -20 64 -10" fill="none" stroke="${C.ink}" stroke-width="9"/><rect x="-12" y="50" width="24" height="40" fill="${C.gold}" ${stroke}/><rect x="-60" y="90" width="120" height="26" rx="8" fill="${C.c1}" ${stroke}/></g>`,
 bolt:(x,y)=>`<g transform="translate(${x} ${y})"><path d="M20 -124 L-70 16 H-8 L-30 124 L76 -26 H8Z" fill="${C.gold}" ${stroke}/></g>`,
 temple:(x,y)=>`<g transform="translate(${x} ${y})"><rect x="-100" y="20" width="200" height="90" fill="${C.sand}" ${stroke}/><path d="M-70 20 Q-70 -70 0 -110 Q70 -70 70 20Z" fill="${C.c2}" ${stroke}/><rect x="-4" y="-150" width="8" height="46" fill="${C.ink}"/><path d="M4 -150 L44 -138 L4 -126Z" fill="${C.c1}"/><path d="M-22 110 V64 Q0 40 22 64 V110Z" fill="${C.ink}"/></g>`,
 water:(x,y)=>`<g transform="translate(${x} ${y})"><path d="M0 -124 C50 -50 96 -10 96 44 C96 96 54 124 0 124 C-54 124 -96 96 -96 44 C-96 -10 -50 -50 0 -124Z" fill="#4A90C8" ${stroke}/><path d="M-50 40 Q-50 80 -10 90" fill="none" stroke="#fff" stroke-width="12" stroke-linecap="round"/></g>`,
 news:(x,y)=>`<g transform="translate(${x} ${y})"><rect x="-120" y="-100" width="240" height="200" rx="14" fill="#fff" ${stroke}/><rect x="-96" y="-78" width="192" height="44" rx="6" fill="${C.c1}"/>${[-6,22,50].map(v=>`<rect x="-96" y="${v}" width="110" height="10" rx="5" fill="${C.sand}"/>`).join('')}<rect x="30" y="-6" width="66" height="66" rx="8" fill="${C.c2}" ${stroke}/></g>`
});
const shapeS=(m,x,y,s)=>D.art?artG(x,y,s*0.8):`<g transform="translate(${x} ${y}) scale(${s})">${(MOT[m]||MOT.news)(0,0)}</g>`;
const artG=(x,y,k)=>`<g transform="translate(${x} ${y}) scale(${k})"><circle r="168" fill="${C.sand}" opacity="0.6"/>${D.art}</g>`;
const shape=(m,x,y)=>D.art?artG(x,y,1.2):(MOT[m]||MOT.news)(x,y);
// ---- दृश्य-निर्माण: हर तत्व [शुरू-सेकंड, प्रभाव, svg] ----
const NUMB=(n,x,y)=>`<g><circle cx="${x}" cy="${y}" r="58" fill="${C.c1}" ${stroke}/>${T(x,y+26,String(n),76,'#fff')}</g>`;
function build(){
 const sc=D.sc, els=[], i=D.i, hl=sc.headline||'', bl=(sc.bullets||[]).filter(Boolean).slice(0,3);
 const [L,fs]=fitLines(hl,sc.kind==='title'?96:76,620,sc.kind==='title'?3:2,44);
 const m=D.motif;
 if(sc.kind==='outro'){return {els:[], outro:true}}
 if(sc.kind==='title'){
  els.push([0,'fade',ground(1000)]);
  els.push([0.15,'rise',LINES(360,250,L,fs,B.title,fs*1.15)]);
  els.push([0.7,'pop',shapeS(m,360,640+(L.length>2?60:0),1.55)]);
  if(bl[0])els.push([1.5,'pop',pill(360,1010,560,bl[0],C.c2,'#fff',34)]);
 } else if(sc.kind==='stat'){
  const v=(sc.stat&&sc.stat.value)||hl, lb=(sc.stat&&sc.stat.label)||'';
  els.push([0,'fade',T(360,190,hl&&sc.stat?hl:'',54,B.title)]);
  const [vl,vs]=fitLines(v,170,600,1,70);
  els.push([0.4,'pop',`<g><rect x="60" y="300" width="600" height="300" rx="40" fill="${C.c1}" ${stroke}/>${T(360,300+190,vl[0],vs,'#fff')}</g>`]);
  const [ll,ls]=fitLines(lb,48,600,2,32);
  els.push([1.1,'rise',LINES(360,690,ll,ls,C.ink,ls*1.2)]);
  els.push([1.6,'pop',shape(m,360,930)]);
  } else if(sc.kind==='myth'){
  const dv=/[\u0900-\u097F]/.test(hl), LM=dv?'मिथक':'MYTH', LT=dv?'सच':'FACT';
  const [ml,ms]=fitLines(hl,54,560,3,34), [tl,ts]=fitLines(bl[0]||'',52,560,3,34);
  const iconX=(cx,cy)=>`<path d="M${cx-17} ${cy-17} L${cx+17} ${cy+17} M${cx+17} ${cy-17} L${cx-17} ${cy+17}" fill="none" stroke="#fff" stroke-width="12" stroke-linecap="round"/>`;
  const iconOK=(cx,cy)=>`<path d="M${cx-22} ${cy} l16 18 l30 -36" fill="none" stroke="#fff" stroke-width="12" stroke-linecap="round" stroke-linejoin="round"/>`;
  els.push([0,'pop',`<g><rect x="40" y="130" width="640" height="400" rx="34" fill="#fff" ${stroke}/><path d="M40 164 a34 34 0 0 1 34 -34 H646 a34 34 0 0 1 34 34 V214 H40Z" fill="#C0392B" ${stroke}/>${iconX(110,172)}${T(380,190,LM,48,'#fff')}</g>`]);
  els.push([0.35,'rise',LINES(360,325,ml,ms,B.title,ms*1.22)]);
  els.push([2.3,'pop',`<g><rect x="40" y="580" width="640" height="440" rx="34" fill="#fff" ${stroke}/><path d="M40 614 a34 34 0 0 1 34 -34 H646 a34 34 0 0 1 34 34 V664 H40Z" fill="#2E7D4F" ${stroke}/>${iconOK(110,622)}${T(380,640,LT,48,'#fff')}</g>`]);
  els.push([2.6,'rise',LINES(360,775,tl,ts,B.title,ts*1.22)]);
} else if(sc.kind==='quote'){
  els.push([0,'fade',T(120,330,'“',300,C.c2)]);
  els.push([0.3,'rise',LINES(360,470,L,Math.min(fs,70),B.title,80)]);
  bl.slice(0,1).forEach(b=>els.push([1.2,'rise',T(360,470+L.length*80+40,'— '+b,40,C.c2,'s')]));
  els.push([1.4,'pop',shape(m,360,900)]);
 } else { // point
  els.push([0,'fade',ground(980)]);
  if(sc.num)els.push([0,'pop',NUMB(sc.num,360,150)]);
  els.push([0.1,'rise',LINES(360,sc.num?290:200,L,fs,B.title,fs*1.15)]);
  els.push([0.6,'pop',sc.num?shapeS(m,360,680,0.95):shape(m,360,560)]);
  if(!bl.length){els.push([0.8,'rise',person(150,980,C.c3,1.4)]);els.push([1.0,'rise',person(580,980,C.c4,1.4)]);}
  bl.forEach((b,k)=>{const [bb,bs]=fitLines(b,38,560,1,26);els.push([1.5+k*0.9,'pop',pill(360,800+k*88,600,bb[0],[C.c1,C.c2,C.c3][k-3*Math.floor(k/3)],'#fff',bs)])});
 }
 return {els};
}
const SC=build();
// ---- ब्रांड-चौखटा ----
const logoImg=B.logo_url?`<image href="${B.logo_url}" x="26" y="28" width="72" height="72"/>`:`<g><circle cx="62" cy="64" r="36" fill="${B.bar}"/>${T(62,76,B.mono,30,B.accent)}</g>`;
function chrome(t){
 const pr=Math.min(1,t/D.dur);
 let s=`<g>${logoImg}<text x="112" y="58" font-size="25" style="font-weight:800;fill:${B.title}">${B.name}</text><text x="112" y="88" font-size="20" style="font-weight:700;fill:${B.sub}">${B.tag}</text></g>`;
 // कैप्शन
 let cur=D.caps[0];for(const c of D.caps){if(t>=c[0])cur=c}
 const show=t>=D.caps[0][0];
 if(show&&!SC.outro){s+=`<rect x="36" y="1086" width="648" height="150" rx="26" fill="${B.bar}"/><rect x="36" y="1086" width="648" height="8" rx="4" fill="${B.accent}"/>`;
  cur[1].slice(0,2).forEach((l,k)=>{s+=`<text class="s" x="360" y="${1148+k*54}" font-size="34" style="fill:#fff">${l}</text>`})}
 s+=`<text x="360" y="1262" class="s" font-size="22" style="fill:${B.sub}">${B.foot}</text>`;
 s+=`<rect x="0" y="0" width="720" height="14" fill="${B.dot}"/><rect x="0" y="0" width="${720*pr}" height="14" fill="${B.accent}"/>`;
 return s;
}
function outro(t){
 const p=ease(t/0.8);
 let s=`<rect width="720" height="1280" fill="${B.endbg}"/><rect x="24" y="24" width="672" height="1232" rx="30" fill="none" stroke="${B.accent}" stroke-width="6"/>`;
 s+=`<g opacity="${p}"><circle cx="360" cy="330" r="150" fill="#F3E9D8"/>`+(B.logo_url?`<image href="${B.logo_url}" x="230" y="200" width="260" height="260"/>`:T(360,372,B.mono,120,B.bar))+`</g>`;
 s+=`<g opacity="${ease((t-0.4)/0.6)}">${T(360,590,B.name,50,B.accent)}${T(360,650,B.full.length>26?B.full:B.full,30,'#F3E9D8','s')}${T(360,730,B.line,44,'#fff')}</g>`;
 s+=`<g opacity="${ease((t-1.0)/0.6)}">${T(360,830,B.endline,28,'#F3E9D8','s')}${T(360,872,B.endline2,28,'#F3E9D8','s')}`;
 s+=`<rect x="140" y="930" width="440" height="72" rx="36" fill="${B.accent}"/>${T(360,980,B.site,36,B.bar)}${T(360,1090,B.follow,34,'#F3E9D8','s')}</g>`;
 return s;
}
function fx(e,t){const [st,kind,svg,bob]=e;const p=(t-st)/0.55;if(p<=0)return '';let o=Math.min(1,p*1.6),tr='';
 if(kind==='pop'){const k=back(p);tr=`transform:scale(${Math.max(0.01,k)})`}
 else if(kind==='rise'){tr=`transform:translateY(${(1-ease(p))*60}px)`}
 else if(kind==='drop'){tr=`transform:translateY(${-(1-ease(p))*160}px)`}
 const b=bob&&p>1?`translateY(${Math.sin((t-st)*4)*6}px)`:'';
 return `<g class="e" style="opacity:${o};${tr?tr+' '+b:(b?'transform:'+b:'')}">${svg}</g>`}
function render(t){
 const sc=document.getElementById('scene'),ch=document.getElementById('chrome');
 if(SC.outro){sc.innerHTML='';ch.innerHTML=outro(t);return}
 sc.innerHTML=SC.els.map(e=>fx(e,t)).join('');
 ch.innerHTML=chrome(t);
}
window.render=render;render(0);
</script></body></html>"""


def _html(brand: dict, data: dict, path: str, brand_logo_url: str) -> None:
    b = dict(brand)
    b["logo_url"] = brand_logo_url
    page = PAGE % {"F": "file://" + FONTS, "bg": b["bg"], "dot": b["dot"],
                   "brand": json.dumps(b, ensure_ascii=False), "data": json.dumps(data, ensure_ascii=False)}
    if brand.get("sketch"):
        page = sketch.inject(page, "file://" + FONTS)
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)


def _logo_url(brand: dict) -> str:
    p = os.path.join(ASSETS, brand["logo"])
    return ("file://" + p) if os.path.exists(p) else ""


class Renderer:
    """एक ब्राउज़र खोलकर कई दृश्य रेंडर करता है (with ब्लॉक में)।"""

    def __init__(self, work: str):
        self.work = work

    def __enter__(self):
        from playwright.sync_api import sync_playwright
        self._pw = sync_playwright().start()
        self.browser = self._pw.chromium.launch(args=["--allow-file-access-from-files"])
        self.page = self.browser.new_page(viewport={"width": W, "height": H})
        return self

    def __exit__(self, *a):
        try:
            self.browser.close()
        finally:
            self._pw.stop()

    def scene(self, brand: dict, sc: dict, i: int, lead: float, dur: float, out: str, still_at=None) -> None:
        """दृश्य sc का मौन वीडियो out (mp4) में; still_at=सेकंड हो तो सिर्फ़ उस पल का JPEG out में।"""
        data = {"sc": sc, "i": i, "dur": dur, "motif": pick_motif(sc, i), "art": sc.get("art"),
                "caps": [[round(t, 3), ln] for t, ln in caption_pages(sc.get("narration") or "", lead, dur)]}
        hp = os.path.join(self.work, f"f2d_{i}.html")
        _html(brand, data, hp, _logo_url(brand))
        self.page.goto("file://" + hp)
        self.page.wait_for_function("document.fonts.ready.then(()=>true)")
        if brand.get("sketch"):
            self.page.wait_for_function("window.__sketchReady===true")
        if still_at is not None:
            self.page.evaluate(f"render({still_at})")
            self.page.screenshot(path=out, type="jpeg", quality=92)
            return
        n = max(1, int(round(dur * FPS)))
        tmp = out[:-4] + ".tmp.mp4"
        pr = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", str(FPS),
                               "-i", "-", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p", tmp],
                              stdin=subprocess.PIPE)
        try:
            for k in range(n):
                self.page.evaluate(f"render({k / FPS:.4f})")
                pr.stdin.write(self.page.screenshot(type="jpeg", quality=90))
            pr.stdin.close()
            if pr.wait() != 0:
                raise RuntimeError("ffmpeg विफल (flat2d दृश्य)")
        except BrokenPipeError:
            raise RuntimeError("ffmpeg बीच में बंद हुआ (flat2d दृश्य)")
        os.replace(tmp, out)
