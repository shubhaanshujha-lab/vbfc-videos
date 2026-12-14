"""रोज़ के विषय-सुझाव: Google रुझान + ख़बरें + आपके पुराने वीडियो के नतीजे -> AI से 10 स्कोर किए हुए सुझाव।
हर स्रोत अलग से try में है: कोई स्रोत न चले तो बाक़ी से काम चलता है।"""
import random, re, time, urllib.parse
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone, timedelta
from .common import env, log, http
from .script import _call_llm

UA = {"User-Agent": "Mozilla/5.0 (compatible; VBFC-topics/1.0)"}
TRENDS_URL = lambda: env("TRENDS_URL", "https://trends.google.com/trending/rss?geo=IN")
NEWS_URL = lambda: env("NEWS_BASE", "https://news.google.com/rss/search")
HT = "{https://trends.google.com/trending/rss}"

# (खोज, लेबल) — बस्तर/छत्तीसगढ़ + उपयोगी विषय
QUERIES = [
    ("बस्तर", "बस्तर"),
    ("छत्तीसगढ़ सरकारी योजना", "योजना"),
    ("छत्तीसगढ़ भर्ती", "रोज़गार"),
    ("छात्रवृत्ति अंतिम तिथि", "विद्यार्थी"),
    ("राशन कार्ड आयुष्मान कार्ड", "योजना"),
    ("छत्तीसगढ़ किसान", "किसान"),
]

SYSTEM = """You are the content strategist of VBFC Welfare Foundation, a non-partisan NGO in Bastar, Chhattisgarh (India) that
makes short Hindi videos (Facebook, Instagram, YouTube). Goal: videos people actually WATCH and SHARE, that are useful to rural/
small-town viewers, students and job seekers in Chhattisgarh.

You get (a) today's trending searches and news headlines, (b) how past VBFC videos performed, (c) recent video titles.
Propose exactly {n} video ideas.

RULES
- Use ONLY facts that appear in the given headlines. NEVER invent dates, amounts, eligibility, deadlines, names or numbers.
  If a fact is not in the sources, the idea must be evergreen ("how to apply / which documents are needed" style) and must not
  quote specific figures. In `prompt`, state clearly what is confirmed by the headline and say "बाक़ी विवरण आधिकारिक स्रोत से मिलाइए".
- Non-partisan: no party politics, no rumours, no communal/caste content, no crime stories that identify victims or accused.
- Mix (use what the sources allow; a group with no source today is simply skipped). Spread the ideas over DIFFERENT groups, never more than 2 from one group:
  (a) timely jobs / students (exams, scholarships) / farmers (weather, mandi, schemes) / scam-alert items that have a deadline or a warning;
  (b) "आज का दिन" or a जयंती/पुण्यतिथि of a Bharat Ratna / Padma awardee (sources of kind संदर्भ-जीवनी or संदर्भ-आज का दिन or आधिकारिक-दिवस) — include at least 1 when such sources exist;
  (c) 1 moral story for children (source kind कहानी-सूची) when present; (d) 1 positive / women-empowerment / success story from the news items;
  (e) NGO, health, hygiene, good habits, environment, rural development ideas; (f) 2 evergreen how-tos (documents, schemes); (g) 1 local Bastar/Chhattisgarh idea.
  Skip sports/celebrity gossip unless there is a clear public-benefit angle.
- Vary styles. Allowed `style` values: ngo, education, useful, students, youth, jobs, schemes, history. Allowed `fmt`: short, long.
  Every video explains its topic step by step so the viewer fully understands it: `short` ideas are 90-150 s, `long` ideas 180-300 s (use long when the topic has many steps or aspects).
- Do not repeat or closely paraphrase any recent title. Learn from the performance summary: lean towards what worked, but keep 2 experiments.
- QUALITY BAR (VBFC videos must be authentic, useful, attractive, and make people follow):
  * Prefer ideas built on sources marked आधिकारिक-… (official pages) or संदर्भ-… (Wikipedia reference page): the video writer will read that page,
    so these ideas can be accurate. News/trend items only tell what is happening now; their details cannot be verified by the writer.
  * Every idea needs a UNIQUE ANGLE, not a generic "what is X" explainer that many channels already made: myth vs fact, the common mistake that
    gets a form rejected, a checklist ("3 दस्तावेज़"), step-by-step on the official portal, a scam warning, or a local Bastar/Chhattisgarh angle.
    Write the angle in `prompt` as "कोण: ...".
  * Give each idea a recurring SERIES so viewers have a reason to follow. Pick one name: "सही जानकारी, सही हक़" (schemes/rights),
    "नौकरी और पढ़ाई" (jobs/students), "ठगी से बचो" (scams/safety), "बस्तर की बात" (local), "किसान की बात" (farming).
    Write it in `prompt` as "सीरीज़: ...".
  * `hook`: start by naming WHO it is for in the first words (e.g. "बस्तर के किसान भाइयो", "10वीं पास युवाओ") or open with a myth, a costly
    mistake or a concrete number FROM THE SOURCE. The most useful point must come within 3 seconds.
- SERIES names in addition to the ones below: "आज का दिन / विभूतियाँ" (biographies, anniversaries), "बच्चों की कहानी" (moral stories), "सेहत और सफ़ाई",
  "हमारी धरती" (environment), "नारी शक्ति", "प्रेरक सफ़र" (positive/success stories).
- BIOGRAPHY / आज का दिन: use ONLY the dates, awards and facts given in the source line (तथ्य:) — the writer will also read the linked reference page. Never invent
  anecdotes, quotes or numbers; if an anecdote is not in the source, do not promise it. Respectful tone. Choose style history (or youth).
- MORAL STORY: a traditional/public-domain tale (Panchatantra, Jataka, Hitopadesha, Aesop, Akbar-Birbal, Tenali Raman, Premchand). Brief says "अपने शब्दों में सुनाइए",
  child-friendly, no violence, the moral stated clearly at the end, style education. These are retellings, not news: do not attach dates or figures.
- POSITIVE NEWS about named private people: use only the positive facts in the headline, add no family/health/caste/political detail, credit the news source in `prompt`.
- `title`: a promise to the viewer in Hindi, max 70 chars (not clickbait that the video cannot deliver).
- `hook`: the first spoken line, max 14 words, a question or surprising fact FROM THE SOURCES.
- `prompt`: 2-5 Hindi sentences = the brief for the video writer: the angle, the confirmed facts, what the viewer should do.
- Scores are integers 0-10: useful (directly useful to the viewer), deadline (time-bound/urgent right now), short (can be explained completely and step by step in about 2 minutes),
  gap (few others make this in Hindi for Chhattisgarh).
- `why`: one short Hindi line on why this will get views.
- `src`: the number of the source it is based on, or null.
"""
SCHEMA = """{"ideas":[{"title":"...","hook":"...","prompt":"...","style":"schemes","fmt":"short","len_sec":100,
"scores":{"useful":0,"deadline":0,"short":0,"gap":0},"why":"...","src":3}]}"""

W = {"useful": 3, "deadline": 2, "short": 2, "gap": 1}


def _text(el, tag):
    x = el.find(tag)
    return (x.text or "").strip() if x is not None else ""


def fetch_trends(limit=15):
    r = http("GET", TRENDS_URL(), headers=UA, timeout=40, tries=2)
    root = ET.fromstring(r.content)
    out = []
    for it in root.iter("item"):
        q = _text(it, "title")
        if not q:
            continue
        tr = _text(it, HT + "approx_traffic")
        n = it.find(HT + "news_item")
        head = _text(n, HT + "news_item_title") if n is not None else ""
        url = _text(n, HT + "news_item_url") if n is not None else ""
        src = _text(n, HT + "news_item_source") if n is not None else ""
        out.append({"kind": "रुझान", "title": f"{q} ({tr})" + (f" — {head}" if head else ""), "url": url, "src": src})
        if len(out) >= limit:
            break
    return out


def fetch_news(q, label, limit=6, days=3):
    r = http("GET", NEWS_URL(), params={"q": q, "hl": "hi", "gl": "IN", "ceid": "IN:hi"}, headers=UA, timeout=40, tries=2)
    root = ET.fromstring(r.content)
    out, cutoff = [], datetime.now(timezone.utc) - timedelta(days=days)
    for it in root.iter("item"):
        title = _text(it, "title")
        if not title:
            continue
        try:
            when = parsedate_to_datetime(_text(it, "pubDate"))
            if when.tzinfo and when < cutoff:
                continue
        except Exception:
            pass
        s = it.find("source")
        out.append({"kind": label, "title": title, "url": _text(it, "link"), "src": (s.text or "").strip() if s is not None else ""})
        if len(out) >= limit:
            break
    return out


def gather(recent=None):
    items, notes = [], []
    try:  # आधिकारिक स्रोत पहले: PIB की हिंदी विज्ञप्तियाँ + हमारी आधिकारिक विषय-सूची (हर बार 8 अलग-अलग)
        from .sources import pib_hindi, bank_items
        items += pib_hindi()
        b = bank_items()
        random.shuffle(b)
        items += b[:8]
    except Exception as e:
        notes.append(f"PIB/सूची नहीं मिली ({str(e)[:60]})")
    try:
        items += fetch_trends()
    except Exception as e:
        notes.append(f"रुझान नहीं मिले ({str(e)[:60]})")
    health = []
    try:  # नए समूह: रोज़गार, विद्यार्थी, किसान, ठगी, स्थानीय, NGO/सेहत, प्रेरक, आज का दिन, विभूतियाँ, दिवस, कहानियाँ
        from . import feeds
        got, health = feeds.collect(recent)
        items += got
        notes.insert(0, feeds.health_note(health))
    except Exception as e:
        notes.append(f"नए स्रोत नहीं चले ({str(e)[:60]})")
    from . import feeds as _f
    uniq = _f.balance(items)
    ref = ("आधिकारिक", "संदर्भ", "जीवनी", "कहानी")
    off = [i for i in uniq if i["kind"].startswith(ref)]
    rest = [i for i in uniq if not i["kind"].startswith(ref)]
    return (off + rest)[:120], notes


def build_prompt(sources, ctx):
    lines = [f"[{i}] ({s['kind']}) {s['title']}" + (f" — {s['src']}" if s.get("src") else "") + (f"\n    तथ्य: {s['facts']}" if s.get("facts") else "") for i, s in enumerate(sources)]
    perf = ctx.get("performance") or "अभी कोई आँकड़े नहीं (यह शुरुआत है — अलग-अलग शैलियाँ आज़माइए)।"
    recent = "\n".join("- " + t for t in (ctx.get("recent") or [])[:50]) or "(कोई नहीं)"
    return (f"आज की तारीख़ (IST): {ctx.get('today', '')}\n\nSOURCES (headlines/trends):\n" + ("\n".join(lines) or "(कोई स्रोत नहीं मिला — सिर्फ़ evergreen उपयोगी विषय सुझाइए)")
            + f"\n\nPAST PERFORMANCE:\n{perf}\n\nRECENT TITLES (do not repeat):\n{recent}\n\nJSON SCHEMA:\n{SCHEMA}")


def normalize(raw, sources, n):
    ideas = []
    for x in (raw.get("ideas") or []):
        title = re.sub(r"\s+", " ", str(x.get("title", ""))).strip()[:90]
        prompt = str(x.get("prompt", "")).strip()
        if not title or len(prompt) < 20:
            continue
        sc = x.get("scores") or {}
        s = {k: max(0, min(10, int(float(sc.get(k, 0) or 0)))) for k in W}
        total = round(sum(W[k] * s[k] for k in W) / (10 * sum(W.values())) * 100)
        fmt = "long" if x.get("fmt") == "long" else "short"
        style = x.get("style") if x.get("style") in ("ngo", "education", "useful", "students", "youth", "jobs", "schemes", "history") else "useful"
        ln = int(float(x.get("len_sec", 100) or 100))
        ln = max(180, min(300, ln)) if fmt == "long" else max(90, min(150, ln))
        src = x.get("src")
        si = sources[src] if isinstance(src, int) and 0 <= src < len(sources) else None
        ideas.append({"title": title, "hook": str(x.get("hook", "")).strip()[:140], "prompt": prompt[:1500], "style": style, "fmt": fmt,
                      "len_sec": ln, "s_useful": s["useful"], "s_deadline": s["deadline"], "s_short": s["short"], "s_gap": s["gap"],
                      "total": total, "why": str(x.get("why", "")).strip()[:200],
                      "src_title": si["title"][:200] if si else "", "src_url": si["url"] if si else ""})
    ideas.sort(key=lambda i: -i["total"])
    return ideas[:max(n, 1) + 2]


def make_ideas(ctx):
    n = int(ctx.get("n") or 10)
    sources, notes = gather(ctx.get("recent"))
    log(f"स्रोत: {len(sources)} शीर्षक" + (" | " + "; ".join(notes) if notes else ""))
    raw = _call_llm(SYSTEM.format(n=n), build_prompt(sources, ctx), ctx.get("model") or "")
    ideas = normalize(raw, sources, n)
    if not ideas:
        raise RuntimeError("AI से कोई उपयोगी सुझाव नहीं बना")
    return ideas, notes
