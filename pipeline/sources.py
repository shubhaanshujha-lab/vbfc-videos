"""प्रामाणिक स्रोत: सरकारी/संस्थागत साइटों से असली पाठ लाकर स्क्रिप्ट को उसी तक सीमित रखना, और बाद में जाँचना।
- OFFICIAL: सिर्फ़ इन डोमेन के लिंक 'आधिकारिक' माने जाते हैं।
- collect_facts(job): job['source_urls'] के आधिकारिक लिंकों से पाठ लाता है।
- pib_hindi(): PIB की हिंदी विज्ञप्तियाँ (सीधा आधिकारिक स्रोत)।
- TOPIC_BANK: हमेशा काम के, अनोखे कोण वाले विषय — हर एक के साथ आधिकारिक साइट।"""
import re, html
from html.parser import HTMLParser
from urllib.parse import urlparse
import xml.etree.ElementTree as ET
from .common import env, http, log

OFFICIAL = ("gov.in", "nic.in", "cgstate.gov.in", "cg.gov.in", "ac.in", "edu.in", "icar.org.in", "who.int", "un.org",
            "rbi.org.in", "sebi.gov.in", "uidai.gov.in", "isro.gov.in", "digilocker.gov.in")
REFERENCE = ("wikipedia.org", "wikisource.org")  # संदर्भ-स्रोत (आधिकारिक नहीं): जीवनी/इतिहास के तथ्यों के लिए
UA = {"User-Agent": "Mozilla/5.0 (compatible; VBFC-facts/1.0)"}
PIB_HI = lambda: env("PIB_RSS", "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=2&Regid=3")


def is_official(url: str) -> bool:
    try:
        h = (urlparse(url).hostname or "").lower()
    except Exception:
        return False
    return urlparse(url).scheme in ("http", "https") and any(h == d or h.endswith("." + d) for d in OFFICIAL)


def is_reference(url: str) -> bool:
    try:
        h = (urlparse(url).hostname or "").lower()
    except Exception:
        return False
    return urlparse(url).scheme in ("http", "https") and any(h == d or h.endswith("." + d) for d in REFERENCE)


def _wiki_text(url: str, cap: int):
    """विकिपीडिया का साफ़ पाठ (API से); न मिले तो None।"""
    from urllib.parse import unquote
    u = urlparse(url)
    if "/wiki/" not in u.path:
        return None
    title = unquote(u.path.split("/wiki/", 1)[1])
    r = http("GET", f"https://{u.hostname}/w/api.php", params={"action": "query", "prop": "extracts", "explaintext": 1, "redirects": 1,
                                                              "titles": title, "format": "json"}, headers=UA, timeout=40, tries=2)
    pages = (r.json().get("query") or {}).get("pages") or {}
    txt = next((p.get("extract", "") for p in pages.values()), "")
    txt = re.sub(r"\n{2,}", "\n", txt or "").strip()
    return txt[:cap] if len(txt) > 200 else None


class _Text(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "nav", "footer", "header", "form", "iframe"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif tag in ("p", "br", "li", "tr", "h1", "h2", "h3", "h4", "div"):
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip:
            self.skip -= 1

    def handle_data(self, d):
        if not self.skip and d.strip():
            self.out.append(d.strip() + " ")


def html_to_text(raw: str, cap: int = 6000) -> str:
    p = _Text()
    try:
        p.feed(raw)
    except Exception:
        pass
    t = html.unescape("".join(p.out))
    lines = [re.sub(r"\s+", " ", l).strip() for l in t.split("\n")]
    seen, keep = set(), []
    for l in lines:  # छोटी/दोहराई पंक्तियाँ (मेनू) हटाइए
        if len(l) < 25 or l in seen:
            continue
        seen.add(l)
        keep.append(l)
    return "\n".join(keep)[:cap]


def fetch_text(url: str, cap: int = 6000) -> str:
    if is_reference(url):
        try:
            t = _wiki_text(url, max(cap, 7000))
            if t:
                return t
        except Exception:
            pass
    r = http("GET", url, headers=UA, timeout=40, tries=2)
    ct = (r.headers.get("content-type") or "").lower()
    if "pdf" in ct or url.lower().endswith(".pdf"):
        raise RuntimeError("PDF स्रोत अभी नहीं पढ़ पाते")
    r.encoding = r.encoding if (r.encoding and r.encoding.lower() != "iso-8859-1") else (r.apparent_encoding or "utf-8")
    return html_to_text(r.text, cap)


def collect_facts(job: dict) -> dict:
    """लौटाता है {'text': ..., 'used': [(url, label)], 'skipped': [(url, कारण)]}"""
    urls = job.get("source_urls") or []
    if isinstance(urls, str):
        urls = [u.strip() for u in re.split(r"[\s,]+", urls) if u.strip()]
    used, skipped, parts = [], [], []
    for u in urls[:4]:
        if not (is_official(u) or is_reference(u)):
            skipped.append((u, "आधिकारिक/संदर्भ साइट नहीं"))
            continue
        try:
            t = fetch_text(u)
            if len(t) < 200:
                skipped.append((u, "पन्ने में पर्याप्त पाठ नहीं"))
                continue
            host = urlparse(u).hostname or u
            used.append((u, host))
            parts.append(f"[SOURCE {len(used)}: {host}]\n{t}")
        except Exception as e:
            skipped.append((u, str(e)[:80]))
    return {"text": "\n\n".join(parts), "used": used, "skipped": skipped}


def pib_hindi(limit: int = 12) -> list:
    r = http("GET", PIB_HI(), headers=UA, timeout=40, tries=2)
    root = ET.fromstring(r.content)
    out = []
    for it in root.iter("item"):
        t = (it.findtext("title") or "").strip()
        l = (it.findtext("link") or "").strip()
        if t and l:
            out.append({"kind": "आधिकारिक-PIB", "title": t, "url": l, "src": "PIB"})
        if len(out) >= limit:
            break
    return out


# (शीर्षक-कोण, आधिकारिक साइट, शैली)। कोण = अनोखा तरीक़ा: भ्रम बनाम सच, आम ग़लती, जाँच-सूची, ठगी से बचाव
TOPIC_BANK = [
    ("आपके लिए कौन सी सरकारी योजना है — 1 मिनट में पता करने का तरीक़ा", "https://www.myscheme.gov.in/", "schemes"),
    ("आयुष्मान कार्ड: पात्रता कैसे जाँचें, अस्पताल में क्या मिलता है", "https://pmjay.gov.in/", "schemes"),
    ("पीएम किसान: किस्त क्यों रुकती है और उसे कैसे ठीक करें", "https://pmkisan.gov.in/", "schemes"),
    ("ई-श्रम कार्ड: असंगठित मज़दूर को क्या लाभ, कैसे बनवाएँ", "https://eshram.gov.in/", "schemes"),
    ("छात्रवृत्ति का फ़ॉर्म भरते समय होने वाली 3 आम ग़लतियाँ", "https://scholarships.gov.in/", "students"),
    ("छत्तीसगढ़ पोस्ट-मैट्रिक छात्रवृत्ति: कौन आवेदन कर सकता है", "https://postmatric-scholarship.cg.nic.in/", "students"),
    ("डिजिलॉकर: असली दस्तावेज़ फ़ोन में, कभी खोने का डर नहीं", "https://www.digilocker.gov.in/", "useful"),
    ("आधार से जुड़ी 4 ज़रूरी बातें जो हर किसी को पता होनी चाहिए", "https://uidai.gov.in/", "useful"),
    ("साइबर ठगी हो जाए तो पहले 1 घंटे में क्या करें (1930)", "https://cybercrime.gov.in/", "useful"),
    ("उपभोक्ता के रूप में आपके अधिकार: शिकायत कहाँ और कैसे", "https://consumerhelpline.gov.in/", "useful"),
    ("आरटीआई कैसे लगाएँ: आम आदमी के लिए आसान तरीक़ा", "https://rtionline.gov.in/", "useful"),
    ("मनरेगा में आपके अधिकार: काम माँगना, मज़दूरी, देरी पर मुआवज़ा", "https://nrega.nic.in/", "schemes"),
    ("प्रधानमंत्री आवास (ग्रामीण): पात्रता और सूची में नाम कैसे देखें", "https://pmayg.nic.in/", "schemes"),
    ("राशन कार्ड से जुड़ी बातें: क्या मिलता है, नाम कैसे जुड़वाएँ", "https://nfsa.gov.in/", "schemes"),
    ("वोटर कार्ड: नाम जाँचना, सुधार और नया आवेदन", "https://voters.eci.gov.in/", "useful"),
    ("नौकरी खोजने वालों के लिए राष्ट्रीय करियर सेवा पोर्टल कैसे इस्तेमाल करें", "https://www.ncs.gov.in/", "jobs"),
    ("मुफ़्त स्किल कोर्स: घर बैठे सीखिए, प्रमाणपत्र पाइए", "https://www.skillindiadigital.gov.in/", "jobs"),
    ("ज़मीन का रिकॉर्ड (भुइयाँ) ऑनलाइन कैसे देखें", "https://bhuiyan.cg.nic.in/", "useful"),
    ("छत्तीसगढ़ शासन की शिकायत/समाधान व्यवस्था: बात सही जगह कैसे पहुँचाएँ", "https://esamadhan.cg.gov.in/", "useful"),
    ("छत्तीसगढ़ की सरकारी सेवाएँ ऑनलाइन: कौन सी सेवा कहाँ मिलती है", "https://cgstate.gov.in/", "useful"),
]


def bank_items() -> list:
    return [{"kind": "आधिकारिक-सूची", "title": t, "url": u, "src": urlparse(u).hostname or "", "style": s} for t, u, s in TOPIC_BANK]
