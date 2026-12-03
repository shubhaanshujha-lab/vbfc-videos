"""आपकी अपनी फ़ोटो/वीडियो: पैनल से उतारना, दृश्यों में बाँटना, माप के हिसाब से तैयार करना।"""
import os
from .common import log, probe_dims
from .slides import dims

FIT_TOL = 0.18  # चौखटे का अनुपात इतना (18%) तक अलग हो तो सीधे भर दें (crop); ज़्यादा हो तो धुँधली पृष्ठभूमि पर पूरी तस्वीर


def assign(scenes: list, job: dict, media: dict) -> dict:
    """दृश्य-क्रमांक -> मीडिया। पहले जाँच-पेज पर चुनी हुई, फिर बाक़ी चुनी हुई तस्वीरें बराबर दूरी पर।"""
    out, used = {}, set()
    for i, sc in enumerate(scenes):
        mid = sc.get("media_id") or sc.get("pv_id")      # आपकी चुनी हुई, वरना जाँच-पन्ने की पूर्वावलोकन तस्वीर
        if mid and int(mid) in media and sc.get("kind") != "outro" and not sc.get("noimg"):
            out[i] = media[int(mid)]
            used.add(int(mid))
    pool = [media[i] for i in (job.get("media_ids") or []) if i in media and i not in used and media[i].get("role", "scene") == "scene"]
    free = [i for i, sc in enumerate(scenes) if i not in out and sc.get("kind") != "outro"]
    if pool and free:
        k, m = len(pool), len(free)
        for j, item in enumerate(pool if k <= m else pool[:m]):
            slot = free[j * m // k] if k <= m else free[j]
            out[slot] = item
    return out


def prepare(item: dict, orient: str, work: str, idx: int):
    """-> {'type','path','fit'} (render के लिए)। विफल हो तो None (तब स्टॉक/AI)।"""
    W, H = dims(orient)
    tr = W / H
    try:
        if item["kind"] == "image":
            from PIL import Image, ImageFilter, ImageOps, ImageEnhance
            im = ImageOps.exif_transpose(Image.open(item["path"])).convert("RGB")
            w, h = im.size
            r = w / h
            out = os.path.join(work, f"um{idx}.jpg")
            if abs(r / tr - 1) <= FIT_TOL:
                im = ImageOps.fit(im, (W, H), Image.LANCZOS)
            else:
                bg = ImageOps.fit(im, (W // 4, H // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(14)).resize((W, H), Image.BILINEAR)
                bg = ImageEnhance.Brightness(bg).enhance(0.65)
                fg = ImageOps.contain(im, (W, H), Image.LANCZOS)
                bg.paste(fg, ((W - fg.width) // 2, (H - fg.height) // 2))
                im = bg
            im.save(out, quality=92)
            return {"type": "image", "path": out, "fit": False}
        d = probe_dims(item["path"])
        fit = bool(d) and abs((d[0] / d[1]) / tr - 1) > FIT_TOL
        return {"type": "video", "path": item["path"], "fit": fit}
    except Exception as e:
        log(f"दृश्य {idx + 1}: आपकी मीडिया तैयार नहीं हुई ({str(e)[:120]}) — स्टॉक/AI से भरूँगा")
        return None
