"""VBFC के सुझावों के लिए स्रोतों का रजिस्टर (NewsBot की तरह: कई स्रोत, हर एक अलग try में, और सेहत-रिपोर्ट)।

समूह: रोज़गार, विद्यार्थी, किसान, ठगी से बचाव, स्थानीय, NGO/सेहत/पर्यावरण, सकारात्मक/नारी शक्ति,
       आज का दिन, विभूतियाँ (भारत रत्न/पद्म की जयंती-पुण्यतिथि), विशेष दिवस, बच्चों की कहानी।
हर वस्तु: {"kind","title","url","src","style","group","facts"(वैकल्पिक)}
- kind 'आधिकारिक-…'/'संदर्भ-…' वाली वस्तुओं का पन्ना स्क्रिप्ट लिखते समय पढ़ा जाता है (तथ्य वहीं से);
  ख़बर वाली वस्तुओं में सिर्फ़ शीर्षक का तथ्य भरोसेमंद है।
कोई स्रोत न चले तो health में दर्ज होता है और बाक़ी चलते रहते हैं।"""
import random, re
from datetime import datetime, timezone, timedelta
from urllib.parse import quote, urlparse
from .common import env, log, http

IST = timezone(timedelta(hours=5, minutes=30))
UA = lambda: {"User-Agent": env("OPEN_UA", "VBFC-videos/1.0 (https://post.vbfc.org.in; NGO video maker)"), "Accept": "application/json"}
PER_GROUP = 4

MONTHS = ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्तूबर", "नवंबर", "दिसंबर"]

# समूह -> (नाम, स्क्रिप्ट की शैली)
GROUPS = {
    "jobs": ("रोज़गार", "jobs"), "students": ("विद्यार्थी", "students"), "farmers": ("किसान", "useful"),
    "safety": ("ठगी से बचाव", "useful"), "local": ("बस्तर", "ngo"), "ngo": ("NGO-सेहत-पर्यावरण", "ngo"),
    "positive": ("प्रेरक-नारी शक्ति", "youth"), "today": ("आज का दिन", "history"), "vibhuti": ("विभूतियाँ", "history"),
    "days": ("विशेष दिवस", "ngo"), "story": ("बच्चों की कहानी", "education"), "bank": ("उपयोगी जानकारी", "useful"),
}

# (समूह, Google News खोज, कितने दिन पुरानी तक) — 'when:' से ताज़ा ख़बरें ही आती हैं
NEWS = [
    ("jobs", "छत्तीसगढ़ भर्ती अंतिम तिथि", 5), ("jobs", "CGPSC भर्ती", 7), ("jobs", "व्यापम छत्तीसगढ़ भर्ती", 7),
    ("jobs", "सरकारी नौकरी 10वीं 12वीं पास भर्ती", 3),
    ("students", "छात्रवृत्ति आवेदन अंतिम तिथि", 7), ("students", "परीक्षा तिथि परिणाम छत्तीसगढ़", 3),
    ("students", "प्रवेश आवेदन छत्तीसगढ़ विद्यार्थी", 7),
    ("farmers", "छत्तीसगढ़ किसान धान खरीदी", 5), ("farmers", "छत्तीसगढ़ मौसम चेतावनी किसान", 2),
    ("farmers", "पीएम किसान किस्त", 7), ("farmers", "किसान कृषि सलाह खेती", 5),
    ("safety", "साइबर ठगी से बचें चेतावनी", 7), ("safety", "ऑनलाइन फ्रॉड सावधान पुलिस अपील", 7), ("safety", "RBI सावधान ठगी", 14),
    ("local", "बस्तर", 2), ("local", "जगदलपुर", 2), ("local", "छत्तीसगढ़ सरकारी योजना", 3), ("local", "राशन कार्ड आयुष्मान कार्ड", 5),
    ("ngo", "स्वास्थ्य जागरूकता स्वच्छता अभियान", 7), ("ngo", "पर्यावरण संरक्षण पहल गाँव", 7),
    ("ngo", "ग्रामीण विकास पहल", 7), ("ngo", "सामाजिक संस्था सेवा कार्य छत्तीसगढ़", 14),
    ("positive", "सफलता की कहानी गाँव की बेटी", 14), ("positive", "महिला स्वयं सहायता समूह सफलता", 14),
    ("positive", "प्रेरणादायक युवा किसान उद्यमी", 14), ("positive", "बस्तर की बेटी उपलब्धि", 14),
]

# (महीना, दिन, नाम, आधिकारिक पन्ना, शैली)
_UN = "https://www.un.org/en/observances/list-of-international-days-and-weeks"
_WHO = "https://www.who.int/campaigns"
DAYS = [
    (1, 12, "राष्ट्रीय युवा दिवस (स्वामी विवेकानंद जयंती)", "https://www.india.gov.in/", "youth"),
    (1, 24, "राष्ट्रीय बालिका दिवस", "https://wcd.gov.in/", "ngo"),
    (1, 25, "राष्ट्रीय मतदाता दिवस", "https://eci.gov.in/", "useful"),
    (2, 4, "विश्व कैंसर दिवस", _WHO, "ngo"), (2, 21, "अंतर्राष्ट्रीय मातृभाषा दिवस", _UN, "education"),
    (2, 28, "राष्ट्रीय विज्ञान दिवस", "https://dst.gov.in/", "education"),
    (3, 3, "विश्व वन्यजीव दिवस", _UN, "ngo"), (3, 8, "अंतर्राष्ट्रीय महिला दिवस", _UN, "ngo"),
    (3, 15, "विश्व उपभोक्ता अधिकार दिवस", "https://consumerhelpline.gov.in/", "useful"),
    (3, 21, "अंतर्राष्ट्रीय वन दिवस", _UN, "ngo"), (3, 22, "विश्व जल दिवस", _UN, "ngo"),
    (3, 24, "विश्व क्षय रोग (टीबी) दिवस", _WHO, "ngo"), (4, 7, "विश्व स्वास्थ्य दिवस", _WHO, "ngo"),
    (4, 22, "पृथ्वी दिवस", _UN, "ngo"), (4, 24, "राष्ट्रीय पंचायती राज दिवस", "https://panchayat.gov.in/", "useful"),
    (5, 5, "विश्व हाथ स्वच्छता दिवस", _WHO, "ngo"), (5, 31, "विश्व तंबाकू निषेध दिवस", _WHO, "ngo"),
    (6, 5, "विश्व पर्यावरण दिवस", _UN, "ngo"), (6, 14, "विश्व रक्तदाता दिवस", _WHO, "ngo"),
    (6, 21, "अंतर्राष्ट्रीय योग दिवस", _UN, "ngo"), (7, 1, "राष्ट्रीय चिकित्सक दिवस", "https://mohfw.gov.in/", "ngo"),
    (7, 11, "विश्व जनसंख्या दिवस", _UN, "ngo"), (8, 12, "अंतर्राष्ट्रीय युवा दिवस", _UN, "youth"),
    (8, 29, "राष्ट्रीय खेल दिवस", "https://yas.nic.in/", "youth"), (9, 5, "शिक्षक दिवस", "https://education.gov.in/", "education"),
    (9, 8, "अंतर्राष्ट्रीय साक्षरता दिवस", _UN, "education"), (9, 14, "हिंदी दिवस", "https://rajbhasha.gov.in/", "education"),
    (9, 29, "विश्व हृदय दिवस", _WHO, "ngo"), (10, 1, "अंतर्राष्ट्रीय वृद्धजन दिवस", _UN, "ngo"),
    (10, 2, "गांधी जयंती और स्वच्छ भारत दिवस", "https://swachhbharatmission.gov.in/", "ngo"),
    (10, 10, "विश्व मानसिक स्वास्थ्य दिवस", _WHO, "ngo"), (10, 11, "अंतर्राष्ट्रीय बालिका दिवस", _UN, "ngo"),
    (10, 15, "विश्व हाथ धुलाई दिवस", _WHO, "ngo"), (10, 16, "विश्व खाद्य दिवस", _UN, "ngo"),
    (10, 31, "राष्ट्रीय एकता दिवस", "https://www.india.gov.in/", "history"),
    (11, 1, "छत्तीसगढ़ राज्य स्थापना दिवस", "https://cgstate.gov.in/", "history"),
    (11, 14, "बाल दिवस और विश्व मधुमेह दिवस", _WHO, "education"),
    (11, 26, "संविधान दिवस", "https://legislative.gov.in/", "education"), (12, 1, "विश्व एड्स दिवस", _WHO, "ngo"),
    (12, 3, "अंतर्राष्ट्रीय दिव्यांग दिवस", _UN, "ngo"), (12, 5, "विश्व मृदा (मिट्टी) दिवस", _UN, "useful"),
    (12, 10, "मानवाधिकार दिवस", _UN, "useful"), (12, 23, "राष्ट्रीय किसान दिवस", "https://agricoop.gov.in/", "useful"),
    (12, 24, "राष्ट्रीय उपभोक्ता दिवस", "https://consumerhelpline.gov.in/", "useful"),
]

# आधिकारिक पन्ने वाले सदाबहार विषय (सेहत, सफ़ाई, आदतें, पर्यावरण, नारी शक्ति, ग्रामीण विकास)
BANK_EXTRA = [
    ("हाथ धोने के 6 सही कदम: बीमारियों से बचाव की सबसे सस्ती आदत", "https://www.who.int/campaigns/world-hand-hygiene-day", "ngo"),
    ("स्वच्छ भारत: घर और गाँव को साफ़ रखने की आसान आदतें", "https://swachhbharatmission.gov.in/", "ngo"),
    ("पोषण अभियान: बच्चों और गर्भवती महिला के खाने में क्या ज़रूरी", "https://poshanabhiyaan.gov.in/", "ngo"),
    ("जल जीवन मिशन: नल से जल, पानी की बचत के आसान तरीक़े", "https://jaljeevanmission.gov.in/", "ngo"),
    ("बेटी बचाओ बेटी पढ़ाओ: बेटियों के लिए सरकारी मदद कहाँ मिलती है", "https://wcd.gov.in/", "ngo"),
    ("स्वयं सहायता समूह (दीदी): कैसे जुड़ें, क्या मदद मिलती है", "https://aajeevika.gov.in/", "ngo"),
    ("सुकन्या समृद्धि योजना: बेटी के भविष्य के लिए बचत", "https://www.indiapost.gov.in/", "schemes"),
    ("टीकाकरण: बच्चे का कौन सा टीका कब लगता है", "https://mohfw.gov.in/", "ngo"),
    ("प्लास्टिक कम करें: गाँव में कचरे के सही निपटान के आसान तरीक़े", "https://moef.gov.in/", "ngo"),
    ("पेड़ लगाने के फ़ायदे और सही तरीक़ा: एक पेड़, कई पीढ़ियाँ", "https://moef.gov.in/", "ngo"),
    ("मानसिक तनाव में मदद कहाँ मिले: टेली-मानस हेल्पलाइन", "https://telemanas.mohfw.gov.in/", "ngo"),
    ("टीबी की पहचान और मुफ़्त इलाज: समय पर जाँच क्यों ज़रूरी", "https://tbcindia.gov.in/", "ngo"),
    ("पीएम सूर्य घर: छत पर सोलर, बिजली बिल में बचत", "https://pmsuryaghar.gov.in/", "schemes"),
    ("अच्छी आदतें: सुबह जल्दी उठना, पानी, नींद और खेल के फ़ायदे", "https://www.who.int/health-topics/physical-activity", "education"),
]

# बच्चों की नैतिक कहानियाँ: परंपरागत/सार्वजनिक (पंचतंत्र, जातक, हितोपदेश, ईसप, अकबर-बीरबल, प्रेमचंद)
STORIES = [
    ("पंचतंत्र: बंदर और मगरमच्छ — सच्ची दोस्ती और चतुराई", "सीख: संकट में धैर्य और बुद्धि"),
    ("पंचतंत्र: शेर और चतुर खरगोश — बुद्धि बल से बड़ी", "सीख: बुद्धिमानी"),
    ("पंचतंत्र: कबूतरों का जाल — एकता में शक्ति", "सीख: एकता"),
    ("पंचतंत्र: चार दोस्त (कबूतर, चूहा, कौआ, कछुआ और हिरण) — मित्रता", "सीख: सच्चे मित्र"),
    ("पंचतंत्र: नीला सियार — झूठे दिखावे का अंत", "सीख: दिखावा नहीं, सच्चाई"),
    ("पंचतंत्र: तीन मछलियाँ — समय रहते सँभलना", "सीख: दूरदर्शिता"),
    ("जातक कथा: सुनहरे पंखों वाला हंस — लालच का नतीजा", "सीख: संतोष"),
    ("जातक कथा: बंदरों का राजा — नेतृत्व और त्याग", "सीख: साहस और परोपकार"),
    ("हितोपदेश: मूर्ख बगुला और केकड़ा — चालाकी का उलटा असर", "सीख: दूसरों को धोखा न दें"),
    ("ईसप की कथा: कौआ और घड़ा — कोशिश से हल निकलता है", "सीख: सूझ-बूझ और कोशिश"),
    ("ईसप की कथा: खरगोश और कछुआ — धीमी पर लगातार मेहनत", "सीख: लगन"),
    ("ईसप की कथा: ईमानदार लकड़हारा — ईमानदारी का इनाम", "सीख: ईमानदारी"),
    ("अकबर-बीरबल: खिचड़ी — बीरबल की सूझ-बूझ", "सीख: समझदारी"),
    ("तेनालीराम की चतुराई: राजा का सवाल, छोटा सा हल", "सीख: बुद्धि"),
    ("प्रेमचंद की कहानी ईदगाह: हामिद का चिमटा — बच्चे की समझ और प्रेम", "सीख: दूसरों की परवाह"),
    ("प्रेमचंद की कहानी दो बैलों की कथा — आज़ादी और दोस्ती", "सीख: स्वतंत्रता और वफ़ादारी"),
    ("प्यासा कौआ, लालची कुत्ता और परछाईं — लालच बुरी बला", "सीख: जो है उसमें संतोष"),
    ("एक-एक पैसे की बचत: चींटी और टिड्डा — समय पर तैयारी", "सीख: मेहनत और बचत"),
]


def today_ist() -> datetime:
    return datetime.now(IST)


def _item(group, kind, title, url="", src="", facts="", style=None):
    return {"kind": kind, "title": title, "url": url, "src": src, "facts": facts, "group": group,
            "style": style or GROUPS[group][1]}


# ---------------------------------------------------------------- स्रोत-फ़ंक्शन

def news_items(group, q, days):
    from .topics import fetch_news  # देर से import: topics खुद feeds को लाता है
    out = fetch_news(f"{q} when:{days}d", GROUPS[group][0], limit=PER_GROUP, days=days + 1)
    for o in out:
        o["group"], o["style"], o["facts"] = group, GROUPS[group][1], ""
    return out


def days_items(now):
    out = []
    for mm, dd, name, url, style in DAYS:
        try:
            d = now.replace(month=mm, day=dd, hour=0, minute=0, second=0, microsecond=0)
        except ValueError:
            continue
        gap = (d.date() - now.date()).days
        if 0 <= gap <= 4:
            when = "आज" if gap == 0 else f"{gap} दिन बाद ({dd} {MONTHS[mm - 1]})"
            out.append(_item("days", "आधिकारिक-दिवस", f"{name} — {when}", url, urlparse(url).hostname or "", style=style))
    return out


def _pages(entry):
    p = (entry.get("pages") or [{}])[0]
    url = ((p.get("content_urls") or {}).get("desktop") or {}).get("page", "")
    return p, url


def onthisday_items(now):
    """विकिपीडिया 'इस दिन': हिंदी के चुने हुए + अंग्रेज़ी के भारतीय जन्म/निधन। हर एक का पन्ना 'संदर्भ' बनता है।"""
    mm, dd = f"{now.month:02d}", f"{now.day:02d}"
    out = []
    base = "https://api.wikimedia.org/feed/v1/wikipedia/{lang}/onthisday/{kind}/" + f"{mm}/{dd}"
    r = http("GET", base.format(lang="hi", kind="selected"), headers=UA(), timeout=40, tries=2)
    if r.status_code == 200:
        for e in (r.json().get("selected") or [])[:12]:
            p, url = _pages(e)
            txt = re.sub(r"\s+", " ", str(e.get("text", ""))).strip()
            if txt and url:
                out.append(_item("today", "संदर्भ-आज का दिन", f"आज के दिन {e.get('year', '')}: {txt}"[:200], url, "hi.wikipedia.org",
                                 facts=re.sub(r"\s+", " ", str(p.get("extract", "")))[:300]))
    for kind in ("births", "deaths"):
        try:
            r = http("GET", base.format(lang="en", kind=kind), headers=UA(), timeout=40, tries=2)
            if r.status_code != 200:
                continue
            for e in (r.json().get(kind) or []):
                p, url = _pages(e)
                desc = str(p.get("description", ""))
                if not url or not re.search(r"\bIndian\b|\bIndia\b", desc):
                    continue
                name = str((p.get("titles") or {}).get("normalized", "")) or ""
                label = "जन्म" if kind == "births" else "निधन"
                out.append(_item("today", "संदर्भ-आज का दिन", f"आज के दिन {e.get('year', '')} में {label}: {name} ({desc})"[:200], url,
                                 "en.wikipedia.org", facts=re.sub(r"\s+", " ", str(p.get("extract", "")))[:300]))
        except Exception:
            continue
    random.shuffle(out)
    return out[:PER_GROUP + 2]


AWARD_HI = {"Bharat Ratna": "भारत रत्न", "Padma Vibhushan": "पद्म विभूषण", "Padma Bhushan": "पद्म भूषण", "Padma Shri": "पद्म श्री"}
AWARD_RANK = {"Bharat Ratna": 0, "Padma Vibhushan": 1, "Padma Bhushan": 2, "Padma Shri": 3}
SPARQL = "https://query.wikidata.org/sparql"


def _awardees(now, prop):
    q = ('SELECT ?p ?pLabel ?d ?awardName ?art WHERE { VALUES ?awardName {"Bharat Ratna"@en "Padma Vibhushan"@en "Padma Bhushan"@en "Padma Shri"@en} '
         '?award rdfs:label ?awardName . ?p wdt:P166 ?award ; wdt:%s ?d . FILTER(MONTH(?d)=%d && DAY(?d)=%d) '
         'OPTIONAL { ?art schema:about ?p ; schema:isPartOf <https://hi.wikipedia.org/> . } '
         'SERVICE wikibase:label { bd:serviceParam wikibase:language "hi,en". } } LIMIT 80') % (prop, now.month, now.day)
    r = http("GET", SPARQL, params={"query": q, "format": "json"}, headers=UA(), timeout=70, tries=2)
    if r.status_code != 200:
        raise RuntimeError(f"Wikidata HTTP {r.status_code}")
    people = {}
    for b in r.json().get("results", {}).get("bindings", []):
        pid = b["p"]["value"]
        name = b.get("pLabel", {}).get("value", "")
        if not name or re.fullmatch(r"Q\d+", name):
            continue
        try:
            yr = int(b["d"]["value"][:4])
        except Exception:
            continue
        aw = b["awardName"]["value"]
        e = people.setdefault(pid, {"name": name, "year": yr, "awards": set(), "url": ""})
        e["awards"].add(aw)
        if b.get("art"):
            e["url"] = b["art"]["value"]
    ranked = []
    for e in people.values():
        years = now.year - e["year"]
        if years <= 0:
            continue
        best = min(AWARD_RANK[a] for a in e["awards"])
        score = (best, 0 if years % 25 == 0 else 1, -years)
        ranked.append((score, e, years))
    ranked.sort(key=lambda x: x[0])
    return ranked


def vibhuti_items(now):
    """आज जिन भारत रत्न/पद्म सम्मानित लोगों की जयंती या पुण्यतिथि है (Wikidata)।"""
    out = []
    for prop, label, cap in (("P569", "जयंती", 3), ("P570", "पुण्यतिथि", 2)):
        try:
            for _, e, years in _awardees(now, prop)[:cap]:
                aw = sorted(e["awards"], key=lambda a: AWARD_RANK[a])
                awards = ", ".join(AWARD_HI[a] for a in aw)
                title = f"{e['name']}: {label} ({now.day} {MONTHS[now.month - 1]}, {years} वर्ष) — सम्मान: {awards}"
                out.append(_item("vibhuti", "संदर्भ-जीवनी" if e["url"] else "जीवनी-सूची", title, e["url"],
                                 "hi.wikipedia.org" if e["url"] else "wikidata.org",
                                 facts=f"जन्म/निधन वर्ष {e['year']}; सम्मान: {awards} (विकिडेटा)"))
        except Exception as ex:
            raise RuntimeError(f"{label}: {str(ex)[:60]}")
    return out


def story_items(recent):
    low = " ".join(recent or [])
    pool = [s for s in STORIES if s[0].split(":", 1)[-1].split("—")[0].strip() not in low] or STORIES
    pick = random.sample(pool, min(3, len(pool)))
    return [_item("story", "कहानी-सूची", t + f" ({m})", "", "परंपरागत/सार्वजनिक कहानी", style="education") for t, m in pick]


def bank_extra_items(recent):
    low = " ".join(recent or [])
    pool = [b for b in BANK_EXTRA if b[0][:14] not in low] or BANK_EXTRA
    pick = random.sample(pool, min(4, len(pool)))
    return [_item("bank", "आधिकारिक-सूची", t, u, urlparse(u).hostname or "", style=s) for t, u, s in pick]


# ---------------------------------------------------------------- सब मिलाकर

def collect(recent=None, now=None):
    """लौटाता है (items, health). health = [(नाम, ठीक?, गिनती/कारण)]"""
    now = now or today_ist()
    items, health = [], []

    def run(name, fn):
        try:
            got = fn() or []
            items.extend(got)
            health.append((name, True, len(got)))
        except Exception as e:
            health.append((name, False, str(e)[:60]))
            log(f"स्रोत '{name}' नहीं चला: {str(e)[:100]}")

    run("विशेष दिवस", lambda: days_items(now))
    run("आज का दिन", lambda: onthisday_items(now))
    run("विभूतियाँ", lambda: vibhuti_items(now))
    run("कहानियाँ", lambda: story_items(recent))
    run("उपयोगी जानकारी", lambda: bank_extra_items(recent))
    import time
    for g, q, d in NEWS:
        run(f"{GROUPS[g][0]}:{q}", lambda g=g, q=q, d=d: news_items(g, q, d))
        time.sleep(0.8)
    return items, health


def balance(items, per_group=PER_GROUP):
    """हर समूह से अधिकतम per_group, ताकि कोई एक समूह सब पर हावी न हो।"""
    seen, count, out = set(), {}, []
    for it in items:
        k = re.sub(r"\W+", "", it["title"].lower())[:60]
        g = it.get("group")
        if k in seen or (g and count.get(g, 0) >= (per_group + 2 if g in ("today", "vibhuti", "days") else per_group)):
            continue
        seen.add(k)
        if g:
            count[g] = count.get(g, 0) + 1
        out.append(it)
    return out


def health_note(health):
    ok = sum(1 for _, o, _ in health if o)
    empty = [n for n, o, c in health if o and c == 0]
    bad = [n for n, o, _ in health if not o]
    s = f"स्रोत: {ok}/{len(health)} चले"
    if bad:
        s += " | फेल: " + ", ".join(b.split(":")[-1][:14] for b in bad[:6])
    if empty:
        s += " | ख़ाली: " + ", ".join(e.split(":")[-1][:12] for e in empty[:5])
    return s[:280]
