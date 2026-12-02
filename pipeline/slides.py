"""स्लाइड/ओवरले/कैप्शन की तस्वीरें Chromium (Playwright) से — हिंदी अक्षर सही जुड़कर आते हैं।"""
import html, os, re
from playwright.sync_api import sync_playwright
from .styles import get_style, SAFFRON, GREEN, BLUE

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(os.path.dirname(HERE), "assets")

DEV = "U+0900-097F,U+1CD0-1CF9,U+200C-200D,U+20A8,U+20B9,U+20F0,U+25CC,U+A830-A839,U+A8E0-A8FF"
LAT = "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+20AC,U+2122,U+2212,U+FEFF"


def _fontcss() -> str:
    out = []
    for w in (400, 600, 700, 800):
        for sub, rng in (("devanagari", DEV), ("latin", LAT)):
            p = os.path.join(ASSETS, "fonts", f"mukta-{sub}-{w}-normal.woff2")
            out.append(f"@font-face{{font-family:'M';font-weight:{w};src:url('file://{p}') format('woff2');unicode-range:{rng}}}")
    return "".join(out)


def esc(s) -> str:
    return html.escape(str(s or ""), quote=True)


EMBLEM = "file://" + os.path.join(ASSETS, "emblem.png")


class Painter:
    def __init__(self, work: str):
        self.work = work
        self._pw = None
        self.page = None

    def __enter__(self):
        self._pw = sync_playwright().start()
        self.browser = self._pw.chromium.launch(args=["--allow-file-access-from-files"])
        self.page = self.browser.new_page(viewport={"width": 1080, "height": 1920})
        base = os.path.join(self.work, "_base.html")
        with open(base, "w", encoding="utf-8") as f:
            f.write("<!doctype html><html><head><meta charset='utf-8'><style>" + _fontcss() +
                    "html,body{margin:0;padding:0;background:transparent}*{box-sizing:border-box}"
                    "body{font-family:'M','Noto Sans Telugu','Noto Sans Oriya','Noto Sans Bengali','Noto Sans Tamil','Noto Sans Gujarati','Noto Sans Devanagari',sans-serif}</style><style id='dyn'></style></head><body></body></html>")
        self.page.goto("file://" + base)
        return self

    def __exit__(self, *a):
        try:
            self.browser.close()
        finally:
            self._pw.stop()

    def shot(self, body: str, css: str, w: int, h: int, out: str, transparent: bool = True, jpg: bool = False):
        pg = self.page
        pg.set_viewport_size({"width": w, "height": h})
        pg.evaluate("([b,c])=>{document.getElementById('dyn').textContent=c;document.body.innerHTML=b;}", [body, css])
        pg.evaluate("document.fonts.ready.then(()=>1)")
        pg.wait_for_function("[...document.images].every(i=>i.complete)")
        if jpg:
            pg.screenshot(path=out, type="jpeg", quality=92, clip={"x": 0, "y": 0, "width": w, "height": h})
        else:
            pg.screenshot(path=out, omit_background=transparent, clip={"x": 0, "y": 0, "width": w, "height": h})


def dims(orient):
    return (1080, 1920) if orient == "v" else (1920, 1080)


# ---------------------------------------------------------------- डिज़ाइन बैकग्राउंड
def bg_slide(p: Painter, style_key: str, orient: str, idx: int, out: str):
    st = get_style(style_key)
    W, H = dims(orient)
    flip = idx % 2
    css = f"""
    .bg{{position:absolute;inset:0;background:linear-gradient({135 if not flip else 215}deg,{st['bg1']} 0%,{st['bg2']} 100%);overflow:hidden}}
    .c1{{position:absolute;width:{int(W*0.9)}px;height:{int(W*0.9)}px;border-radius:50%;background:{st['accent']};opacity:.16;
        right:-{int(W*0.35)}px;top:-{int(W*0.25)}px}}
    .c2{{position:absolute;width:{int(W*0.7)}px;height:{int(W*0.7)}px;border-radius:50%;background:#fff;opacity:.07;
        left:-{int(W*0.3)}px;bottom:{int(H*0.18)}px}}
    .em{{position:absolute;width:{int(min(W,H)*0.78)}px;height:{int(min(W,H)*0.78)}px;opacity:.09;right:-{int(min(W,H)*0.12)}px;
        bottom:{int(H*0.12) if orient=='v' else 20}px;filter:grayscale(1) brightness(3)}}
    """
    v = idx % 4   # हर स्लाइड की सजावट अलग: चित्र न हों तो भी वीडियो एक-सा सपाट न लगे
    m = int(min(W, H))
    extra = {
        0: f".x1{{position:absolute;left:{int(W*0.08)}px;top:{int(H*0.55)}px;width:{int(m*0.5)}px;height:{int(m*0.5)}px;border:{int(m*0.02)}px solid {st['accent']};opacity:.25;border-radius:50%}}",
        1: f".x1{{position:absolute;inset:0;background:repeating-linear-gradient(135deg,rgba(255,255,255,.06) 0 {int(m*0.03)}px,transparent {int(m*0.03)}px {int(m*0.09)}px)}}",
        2: f".x1{{position:absolute;inset:0;background-image:radial-gradient(rgba(255,255,255,.16) {int(m*0.006)}px,transparent {int(m*0.007)}px);background-size:{int(m*0.06)}px {int(m*0.06)}px}}",
        3: f".x1{{position:absolute;left:-{int(W*0.1)}px;bottom:-{int(H*0.06)}px;width:{int(W*1.2)}px;height:{int(H*0.3)}px;background:{st['accent']};opacity:.14;transform:rotate(-8deg)}}",
    }[v]
    css += extra
    body = f"<div class='bg'><div class='c1'></div><div class='c2'></div><div class='x1'></div><img class='em' src='{EMBLEM}'></div>"
    p.shot(body, css, W, H, out, transparent=False, jpg=True)


# ---------------------------------------------------------------- मुख्य ओवरले
def overlay(p: Painter, scene: dict, style_key: str, orient: str, num: int, total_points: int,
            lang: str, photo: bool, out: str):
    st = get_style(style_key)
    W, H = dims(orient)
    v = orient == "v"
    acc = st["accent"]
    tag = st["tag_en"] if lang == "en" else st["tag_hi"]
    k = scene.get("kind", "point")
    head = esc(scene.get("headline"))
    bullets = scene.get("bullets") or []
    pad = 64 if v else 96
    top = {"title": 520, "point": 380, "stat": 410, "quote": 400, "outro": 470}[k] if v else {"title": 260, "point": 200, "stat": 210, "quote": 210, "outro": 170}[k]
    hs = {"title": 118, "point": 96, "stat": 70, "quote": 84, "outro": 96}[k] if v else {"title": 132, "point": 108, "stat": 80, "quote": 96, "outro": 110}[k]
    maxw = W - 2 * pad if v else 1400
    scrim = ("linear-gradient(180deg,rgba(0,0,0,.55) 0%,rgba(0,0,0,0) 22%,rgba(0,0,0,0) 38%,rgba(0,0,0,.78) 100%)"
             if photo else "linear-gradient(180deg,rgba(0,0,0,.18) 0%,rgba(0,0,0,0) 25%,rgba(0,0,0,.35) 100%)")
    if photo and not v:
        scrim = "linear-gradient(90deg,rgba(0,0,0,.72) 0%,rgba(0,0,0,.42) 55%,rgba(0,0,0,.1) 100%)," + scrim
    css = f"""
    .root{{position:absolute;inset:0;color:#fff;overflow:hidden}}
    .scrim{{position:absolute;inset:0;background:{scrim}}}
    .brand{{position:absolute;left:{pad - 16 if v else 60}px;top:{52 if v else 44}px;display:flex;align-items:center;gap:14px;
        background:rgba(255,255,255,.95);border-radius:60px;padding:8px 26px 8px 10px;box-shadow:0 4px 18px rgba(0,0,0,.25)}}
    .brand img{{width:{66 if v else 58}px;height:{66 if v else 58}px}}
    .brand b{{font-size:{40 if v else 36}px;font-weight:800;color:{BLUE};letter-spacing:1px}}
    .tag{{position:absolute;right:{pad - 16 if v else 60}px;top:{64 if v else 54}px;background:{acc};color:#1a1a1a;font-weight:800;
        font-size:{36 if v else 32}px;padding:6px 28px;border-radius:40px;box-shadow:0 4px 18px rgba(0,0,0,.25)}}
    .main{{position:absolute;left:{pad}px;top:{top}px;width:{maxw}px}}
    h1{{margin:0;font-weight:800;font-size:{hs}px;line-height:1.18;text-shadow:0 4px 22px rgba(0,0,0,.55)}}
    .bar{{width:190px;height:12px;border-radius:8px;background:{acc};margin:26px 0 8px}}
    .badge{{display:inline-flex;align-items:center;justify-content:center;min-width:{110 if v else 96}px;height:{110 if v else 96}px;
        border-radius:{30 if v else 26}px;background:{acc};color:#1a1a1a;font-weight:800;font-size:{64 if v else 56}px;margin-bottom:24px;padding:0 18px}}
    .of{{font-size:{30 if v else 28}px;font-weight:600;margin-left:14px;opacity:.9}}
    ul{{list-style:none;margin:30px 0 0;padding:0}}
    li{{font-size:{54 if v else 58}px;font-weight:600;line-height:1.3;margin-bottom:16px;padding:10px 26px 12px 22px;display:table;
        background:rgba(0,0,0,.38);border-left:10px solid {acc};border-radius:10px;text-shadow:0 2px 10px rgba(0,0,0,.4)}}
    .sub{{font-size:{52 if v else 56}px;font-weight:600;margin-top:22px;opacity:.95;text-shadow:0 2px 12px rgba(0,0,0,.5)}}
    .stat{{font-size:{210 if v else 230}px;font-weight:800;color:{acc};line-height:1.05;text-shadow:0 6px 26px rgba(0,0,0,.5)}}
    .lbl{{font-size:{64 if v else 68}px;font-weight:700;margin-top:6px}}
    .q{{font-size:{210 if v else 190}px;line-height:.7;color:{acc};font-weight:800;height:{110 if v else 100}px}}
    .out{{position:absolute;left:0;top:{top}px;width:{W}px;text-align:center}}
    .out .card{{width:{380 if v else 320}px;height:{380 if v else 320}px;border-radius:60px;background:#fff;margin:0 auto 40px;
        display:flex;align-items:center;justify-content:center;box-shadow:0 10px 50px rgba(0,0,0,.35)}}
    .out .card img{{width:84%;height:84%}}
    .out h1{{font-size:{hs}px}}
    .url{{display:inline-block;margin-top:26px;background:{acc};color:#1a1a1a;font-weight:800;font-size:{64 if v else 58}px;padding:6px 46px 10px;border-radius:60px}}
    .plat{{margin-top:34px;font-size:{40 if v else 36}px;font-weight:600;opacity:.95}}
    .flag{{position:absolute;left:0;bottom:0;width:{W}px;height:12px;background:linear-gradient(90deg,{SAFFRON} 33.3%,#fff 33.3%,#fff 66.6%,{GREEN} 66.6%)}}
    """
    if k == "title":
        main = f"<div class='main'><h1>{head}</h1><div class='bar'></div>" + \
               "".join(f"<div class='sub'>{esc(b)}</div>" for b in bullets[:2]) + "</div>"
    elif k == "stat" and scene.get("stat"):
        s = scene["stat"]
        main = f"<div class='main'><h1 style='font-size:{hs}px'>{head}</h1><div class='bar'></div>" \
               f"<div class='stat'>{esc(s.get('value'))}</div><div class='lbl'>{esc(s.get('label'))}</div></div>"
    elif k == "quote":
        main = f"<div class='main'><div class='q'>“</div><h1>{head}</h1><div class='bar'></div></div>"
    elif k == "outro":
        main = f"<div class='out'><div class='card'><img src='{EMBLEM}'></div><h1>{head}</h1>" \
               f"<div class='url'>{esc(bullets[0] if bullets else 'vbfc.org.in')}</div>" \
               f"<div class='plat'>Facebook · Instagram · YouTube</div></div>"
    else:  # point (और बिना stat का stat)
        n = f"{num:02d}"
        of = f"<span class='of'>/ {total_points:02d}</span>" if total_points > 1 else ""
        main = f"<div class='main'><div class='badge'>{n}{of}</div><h1>{head}</h1>" + \
               ("<ul>" + "".join(f"<li>{esc(b)}</li>" for b in bullets[:3]) + "</ul>" if bullets else "<div class='bar'></div>") + "</div>"
    body = f"<div class='root'><div class='scrim'></div><div class='brand'><img src='{EMBLEM}'><b>VBFC</b></div>" \
           f"<div class='tag'>{esc(tag)}</div>{main}<div class='flag'></div></div>"
    p.shot(body, css, W, H, out, transparent=True)


# ---------------------------------------------------------------- कैप्शन (बोले गए शब्द)
def caption_box(orient):
    return (1080, 380) if orient == "v" else (1920, 270)


def caption_y(orient):
    W, H = dims(orient)
    cw, ch = caption_box(orient)
    return H - ch - (170 if orient == "v" else 50)


def split_caption(text: str, maxc: int) -> list:
    words = text.split()
    chunks, cur = [], ""
    for w in words:
        cand = (cur + " " + w).strip()
        if len(cand) > maxc and cur:
            chunks.append(cur); cur = w
        else:
            cur = cand
            if re.search(r"[।.!?,;:]$", w) and len(cur) > maxc * 0.55:
                chunks.append(cur); cur = ""
    if cur:
        chunks.append(cur)
    if len(chunks) > 1 and len(chunks[-1]) < 8:  # बहुत छोटा आख़िरी टुकड़ा पिछले में जोड़ें
        chunks[-2] += " " + chunks[-1]; chunks.pop()
    return chunks


def caption_png(p: Painter, text: str, orient: str, out: str):
    v = orient == "v"
    cw, ch = caption_box(orient)
    css = f"""
    .w{{position:absolute;inset:0;display:flex;align-items:flex-end;justify-content:center}}
    .t{{max-width:{980 if v else 1680}px;text-align:center;color:#fff;font-weight:800;font-size:{62 if v else 64}px;line-height:1.3;
        background:rgba(0,0,0,.66);padding:14px 34px 18px;border-radius:26px;text-shadow:0 2px 8px rgba(0,0,0,.6)}}
    """
    p.shot(f"<div class='w'><div class='t'>{esc(text)}</div></div>", css, cw, ch, out, transparent=True)
