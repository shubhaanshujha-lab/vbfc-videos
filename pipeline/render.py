"""स्क्रिप्ट -> पूरा वीडियो (MP4)। हर दृश्य अलग फ़ाइल में एनकोड, फिर concat (-c copy), फिर आवाज़+संगीत जोड़ना।"""
import os, concurrent.futures as cf
from .common import env, log, ffmpeg, duration, atomic_mp4
from . import tts, music
from .slides import (Painter, bg_slide, overlay, caption_png, split_caption, caption_box, caption_y, dims, ASSETS, thumbnail)
from .visuals import Visuals
from . import imgguard
from . import usermedia
from .styles import get_style
from .langs import info
from . import flat2d, illustrate

FPS = 30
ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-r", str(FPS),
       "-g", "60", "-profile:v", "high", "-an"]


def scene_pad(i: int, n: int, d: float) -> float:
    lead, tail = 0.2, (1.1 if i == n - 1 else 0.45)
    return lead, d + lead + tail


def _ease(S: float, D: float) -> str:
    """0 -> 1 (धीमे अंत वाला): ffmpeg एक्सप्रेशन"""
    return f"(1-pow(1-min(max((t-{S:.3f})/{D:.3f},0),1),3))"


def render_scene(i, n, orient, bg, ov_png, caps, dur, out, logo=None, acc="F2B544", wipe=False):
    """ov_png: एक पुराना PNG (str) या परतों वाला dict {'base','head','items':[..],'lower'}।
    परतों वाले में शीर्षक नीचे से चढ़कर, बिंदु बाईं ओर से बारी-बारी आते हैं; पहले दृश्य के पहले फ़्रेम में सब पूरा दिखता है (कवर अच्छा बने)।"""
    W, H = dims(orient)
    N = max(1, round(dur * FPS))
    lst = out + ".caps.txt"
    with open(lst, "w") as f:
        for png, secs in caps:
            f.write(f"file '{os.path.abspath(png)}'\nduration {secs:.3f}\n")
        f.write(f"file '{os.path.abspath(caps[-1][0])}'\n")
    inputs = []
    if bg["type"] == "video":
        inputs += ["-stream_loop", "-1", "-i", bg["path"]]
        if bg.get("fit"):  # चौखटा अलग: धुँधली पृष्ठभूमि पर पूरा वीडियो बीच में
            bgf = (f"[0:v]split=2[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=40:6,eq=brightness=-0.12[bb];"
                   f"[b]scale={W}:{H}:force_original_aspect_ratio=decrease[ff];[bb][ff]overlay=(W-w)/2:(H-h)/2,setsar=1,fps={FPS},"
                   f"trim=duration={dur:.3f},setpts=PTS-STARTPTS[bg]")
        else:
            bgf = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS},"
                   f"trim=duration={dur:.3f},setpts=PTS-STARTPTS[bg]")
    else:
        inputs += ["-i", bg["path"]]
        z = f"1+0.10*on/{N}" if i % 2 == 0 else f"1.10-0.10*on/{N}"
        bw, bh = int(W * 1.4), int(H * 1.4)
        bgf = (f"[0:v]scale={bw}:{bh}:force_original_aspect_ratio=increase,crop={bw}:{bh},setsar=1,"
               f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={N}:s={W}x{H}:fps={FPS}[bg]")

    # ---- परतें: (png, fade-in शुरू, अवधि, x-एक्सप्रेशन, y-एक्सप्रेशन, fade-out कब)
    first = i == 0
    layers = []
    if isinstance(ov_png, dict):
        v = orient == "v"
        layers.append((ov_png["base"], 0.0, 0.01 if first else 0.35, "0", "0", None))
        if first:
            layers.append((ov_png["head"], 0.0, 0.01, "0", "0", None))
        else:
            layers.append((ov_png["head"], 0.18, 0.5, "0", f"{70 if v else 50}*(1-{_ease(0.18, 0.5)})", None))
        for k, png in enumerate(ov_png.get("items") or []):
            S = (0.6 if first else 0.7) + 0.45 * k
            layers.append((png, S, 0.45, f"-{120 if v else 160}*(1-{_ease(S, 0.45)})", "0", None))
        if ov_png.get("lower"):
            layers.append((ov_png["lower"], 0.8, 0.45, f"-{W}*0.5*(1-{_ease(0.8, 0.45)})", "0", min(dur - 0.4, 3.2)))
    else:
        layers.append((ov_png, 0.0, 0.01 if first else 0.3, "0", "0", None))
    for png, *_ in layers:
        inputs += ["-framerate", str(FPS), "-i", png]
    nL = len(layers)
    inputs += ["-f", "concat", "-safe", "0", "-i", lst]
    cap_idx = 1 + nL
    cy = caption_y(orient)
    logo_idx = cap_idx + 1
    if logo:
        inputs += ["-i", logo]
        lw = 190 if orient == "v" else 170
        lx, ly = (W - lw - 48, 150) if orient == "v" else (W - lw - 60, 130)

    fcp = [bgf]
    cur = "bg"
    for k, (png, S, D, xe, ye, fo) in enumerate(layers):
        fade_in = "null" if (first and S == 0.0 and D <= 0.011) else f"fade=t=in:st={S:.3f}:d={D:.3f}:alpha=1"   # पहला फ़्रेम पूरा दिखे
        fade_out = f",fade=t=out:st={fo:.3f}:d=0.35:alpha=1" if fo else ""
        fcp.append(f"[{1 + k}:v]format=rgba,loop=loop=-1:size=1,fps={FPS},trim=duration={dur:.3f},setpts=PTS-STARTPTS,{fade_in}{fade_out}[L{k}]")
        fcp.append(f"[{cur}][L{k}]overlay=x='{xe}':y='{ye}':eval=frame:format=auto[c{k}]")
        cur = f"c{k}"
    fcp.append(f"[{cap_idx}:v]format=rgba,fps={FPS},setpts=PTS-STARTPTS[cap]")
    fcp.append(f"[{cur}][cap]overlay=0:{cy}:format=auto[cc]")
    cur = "cc"
    if logo:
        fcp.append(f"[{logo_idx}:v]format=rgba,scale={lw}:-1,loop=loop=-1:size=1,fps={FPS},trim=duration={dur:.3f},setpts=PTS-STARTPTS[lg]")
        fcp.append(f"[{cur}][lg]overlay={lx}:{ly}:format=auto[cl]")
        cur = "cl"
    if wipe and not first:  # (वैकल्पिक, VBFC_TRANSITION=wipe) दृश्य बदलने पर रंगीन "स्वाइप" (सफ़ेद पट्टी + ब्रांड-रंग), बीच-बीच में सिर्फ़ ~0.4 सेकंड
        fcp.append(f"color=c=white:s={W}x{H}:r={FPS}:d=0.6,format=rgba[w1]")
        fcp.append(f"color=c=0x{acc.lstrip('#')}:s={W}x{H}:r={FPS}:d=0.6,format=rgba[w2]")
        fcp.append(f"[{cur}][w1]overlay=x='W*pow(min(max(t-0.05,0)/0.38,1),2)':y=0:eval=frame:enable='lt(t,0.46)':eof_action=pass[sw1]")
        fcp.append(f"[sw1][w2]overlay=x='W*pow(min(t/0.38,1),2)':y=0:eval=frame:enable='lt(t,0.42)':eof_action=pass[sw2]")
        cur = "sw2"
    fade = ""
    if i == n - 1:
        fade += f",fade=t=out:st={max(0.0, dur - 0.5):.3f}:d=0.5"
    fcp.append(f"[{cur}]trim=duration={dur:.3f},setpts=PTS-STARTPTS{fade},format=yuv420p[v]")
    fc = ";".join(fcp)

    def build(tmp):
        ffmpeg(*inputs, "-filter_complex", fc, "-map", "[v]", *ENC, "-t", f"{dur:.3f}", tmp)

    atomic_mp4(out, build)


def build_video(job: dict, script: dict, work: str, out_dir: str) -> dict:
    os.makedirs(work, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)
    lang = job.get("lang", "hi")
    gender = job.get("voice", "female")
    style_key = job.get("style", "ngo")
    st = get_style(style_key)
    orient = "v" if job.get("fmt", "short") == "short" else "h"
    brand = flat2d.brand_for(job.get("look")) if orient == "v" else None   # फ्लैट 2D एक्सप्लेनर (सिर्फ़ खड़ी वीडियो)
    if brand:
        st = dict(st, accent=brand["accent"])
        # स्क्रिप्ट की हर पंक्ति के अर्थ से मेल खाता चित्र (AI से; कुंजी न हो तो मानक आइकन)
        try:
            _art = illustrate.scene_art(
                [{"text": "" if sc.get("kind") == "outro" else " — ".join(x for x in [sc.get("headline"), " ; ".join(sc.get("bullets") or []), sc.get("narration")] if x)}
                 for sc in script["scenes"]], str(job.get("title") or (script["scenes"][0].get("headline") if script.get("scenes") else "")), log)
            for sc, a in zip(script["scenes"], _art):
                if a:
                    sc["art"] = a
        except Exception as e:
            log(f"चित्र बनाने में दिक़्क़त ({str(e)[:100]}) — मानक आइकन")
    if not brand:   # पुराने रेंडरर में "मिथक/सच" दृश्य सामान्य बिंदु-दृश्य बनकर दिखें
        for _s in script["scenes"]:
            if _s.get("kind") == "myth":
                _s["kind"] = "point"
                _s["bullets"] = ["सच: " + b for b in (_s.get("bullets") or [])][:1]
                _s["headline"] = "मिथक: " + (_s.get("headline") or "")
    scenes = script["scenes"]
    n = len(scenes)
    vis = Visuals(job.get("visuals", "mix"), orient, style_key, work, look=job.get("look") or "real")
    npoints = sum(1 for s in scenes if s["kind"] in ("point", "stat", "quote"))
    umedia = job.get("_media") or {}          # {id: {path, kind, role}}
    uassign = usermedia.assign(scenes, job, umedia) if umedia else {}
    logo_item = umedia.get(job.get("logo_id")) if job.get("logo_id") else None
    logo_path = logo_item["path"] if logo_item and os.path.exists(logo_item["path"]) else None
    vis.plan([s.get("kind") for s in scenes], skip=set(uassign) | {k for k, s in enumerate(scenes) if s.get("noimg")})
    if uassign:
        log(f"आपकी मीडिया {len(uassign)} दृश्यों में लगेगी")
    plan = []
    narr_parts = []
    base_cache = {}

    with Painter(work) as P:
        pn = 0
        for i, sc in enumerate(scenes):
            wav = os.path.join(work, f"n{i}.wav")
            vlang = "hi" if info(lang).get("translit") else lang
            d = tts.synth(sc.get("voice_text") or sc["narration"], vlang, gender, wav, job.get("voice_name") or "")
            lead, dur = scene_pad(i, n, d)
            if brand:   # फ्लैट 2D: पृष्ठभूमि/ओवरले/कैप्शन इंजन खुद बनाता है
                plan.append(dict(i=i, bg=None, ov=None, caps=[], dur=dur, wav=wav, lead=lead))
                log(f"दृश्य {i + 1}/{n}: आवाज़ {d:.1f}s, फ्लैट 2D ({brand['key']})")
                continue
            bg = usermedia.prepare(uassign[i], orient, work, i) if i in uassign else None
            if bg is None:
                bg = {"type": "none"} if sc.get("noimg") else vis.get(i, sc)
            if bg["type"] == "none":
                bgp = os.path.join(work, f"bg{i}.jpg")
                bg_slide(P, style_key, orient, i, bgp)
                bg = {"type": "image", "path": bgp}
                photo = False
            else:
                photo = True
            if sc["kind"] in ("point", "stat", "quote"):
                pn += 1
            ov = os.path.join(work, f"ov{i}.png")
            try:   # परतें: आधार (सब दृश्यों में एक-सा, एक बार बनता है), शीर्षक, बिंदु, (पहले दृश्य में) लोअर-थर्ड
                key = ("base", photo)
                if key not in base_cache:
                    bp = os.path.join(work, f"base_{int(photo)}.png")
                    overlay(P, sc, style_key, orient, pn, npoints, lang, photo, bp, only="base")
                    base_cache[key] = bp
                hp = ov + ".head.png"
                overlay(P, sc, style_key, orient, pn, npoints, lang, photo, hp, only="head")
                items = []
                for k in range(min(3, len(sc.get("bullets") or [])) if sc["kind"] in ("point", "stat", "quote") else 0):
                    ip = f"{ov}.li{k}.png"
                    overlay(P, sc, style_key, orient, pn, npoints, lang, photo, ip, only=f"li{k}")
                    items.append(ip)
                lw_ = None
                if sc["kind"] == "title":
                    lw_ = ov + ".lt.png"
                    overlay(P, sc, style_key, orient, pn, npoints, lang, photo, lw_, only="lower")
                ov = {"base": base_cache[key], "head": hp, "items": items, "lower": lw_}
            except Exception as e:
                log(f"दृश्य {i + 1}: परतें नहीं बनीं ({str(e)[:100]}) — सादा ओवरले")
                overlay(P, sc, style_key, orient, pn, npoints, lang, photo, ov)
            maxc = 44 if orient == "v" else 64
            chunks = split_caption(sc["narration"], maxc)
            tot = sum(len(c) for c in chunks) or 1
            caps = []
            for j, ch in enumerate(chunks):
                png = os.path.join(work, f"cap{i}_{j}.png")
                caption_png(P, ch, orient, png)
                secs = max(0.7, d * len(ch) / tot)
                caps.append((png, secs if j else secs + lead))
            plan.append(dict(i=i, bg=bg, ov=ov, caps=caps, dur=dur, wav=wav, lead=lead))
            log(f"दृश्य {i + 1}/{n}: आवाज़ {d:.1f}s, पृष्ठभूमि {bg['type']}")

    # दृश्य एनकोड (2 साथ में)
    files = [os.path.join(work, f"scene{p['i']}.mp4") for p in plan]
    workers = int(env("RENDER_WORKERS", "2"))
    if brand:
        with flat2d.Renderer(work) as R2:
            for k, p in enumerate(plan):
                R2.scene(brand, scenes[p["i"]], p["i"], p["lead"], p["dur"], files[k])
                log(f"दृश्य {k + 1}/{n} रेंडर हो गया")
    else:
      with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(render_scene, p["i"], n, orient, p["bg"], p["ov"], p["caps"], p["dur"], files[k], logo_path, st["accent"], env("VBFC_TRANSITION", "cut") == "wipe")
                for k, p in enumerate(plan)]
        for k, f in enumerate(futs):
            f.result()
            log(f"दृश्य {k + 1}/{n} रेंडर हो गया")

    lst = os.path.join(work, "scenes.txt")
    with open(lst, "w") as f:
        f.write("".join(f"file '{os.path.abspath(x)}'\n" for x in files))
    vid_only = os.path.join(work, "video_only.mp4")
    atomic_mp4(vid_only, lambda tmp: ffmpeg("-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", tmp))

    # आवाज़: हर दृश्य को ठीक उसकी लंबाई तक पैड करके जोड़ना
    padded = []
    for p in plan:
        o = os.path.join(work, f"np{p['i']}.wav")
        ffmpeg("-i", p["wav"], "-af", f"adelay={int(p['lead'] * 1000)}:all=1,apad", "-t", f"{p['dur']:.3f}",
               "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", o)
        padded.append(o)
    nl = os.path.join(work, "narr.txt")
    with open(nl, "w") as f:
        f.write("".join(f"file '{os.path.abspath(x)}'\n" for x in padded))
    narr = os.path.join(work, "narration.wav")
    ffmpeg("-f", "concat", "-safe", "0", "-i", nl, "-c", "copy", narr)

    total = duration(vid_only)
    mus = music.music_for(st["mood"], work, ASSETS)
    final = os.path.join(out_dir, f"video_{job['id']}.mp4")
    fa = (f"[1:a]aformat=sample_rates=44100:channel_layouts=stereo,asplit=2[n1][n2];"
          f"[2:a]aformat=sample_rates=44100:channel_layouts=stereo,volume=0.55,afade=t=in:st=0:d=1.5[m0];"
          f"[m0][n2]sidechaincompress=threshold=0.04:ratio=6:attack=30:release=500[md];"
          f"[n1][md]amix=inputs=2:duration=first:normalize=0:weights='1 0.45',"
          f"loudnorm=I=-16:TP=-1.5:LRA=11,afade=t=out:st={max(0.0, total - 1.5):.2f}:d=1.5[a]")

    def mix(tmp):
        ffmpeg("-i", vid_only, "-i", narr, "-stream_loop", "-1", "-i", mus, "-filter_complex", fa,
               "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-t", f"{total:.3f}",
               "-movflags", "+faststart", tmp)

    atomic_mp4(final, mix)
    thumb = os.path.join(out_dir, f"thumb_{job['id']}.jpg")
    try:   # क्लिक खींचने वाला अलग थंबनेल/कवर: पहले दृश्य की पृष्ठभूमि + बड़ा साफ़ शीर्षक
        if brand:
            with flat2d.Renderer(work) as R3:
                R3.scene(brand, scenes[0], 0, plan[0]["lead"], plan[0]["dur"], thumb, still_at=min(2.4, plan[0]["dur"] - 0.3))
            raise StopIteration
        b0 = plan[0]["bg"]
        src = b0["path"]
        if b0["type"] == "video":
            src = os.path.join(work, "thumb_src.jpg")
            ffmpeg("-ss", "1", "-i", b0["path"], "-frames:v", "1", "-q:v", "2", src)
        with Painter(work) as P2:
            thumbnail(P2, src, scenes[0], style_key, orient, lang, thumb, title=(script.get("thumb_text") or ""))
    except StopIteration:
        pass
    except Exception as e:
        log(f"थंबनेल बनाना विफल ({str(e)[:100]}) — वीडियो से फ़्रेम ले रहा हूँ")
        ffmpeg("-ss", "1.2", "-i", final, "-frames:v", "1", "-q:v", "3", thumb)
    log(imgguard.summary())
    if vis.credits and "फ़ोटो:" not in (script.get("caption") or ""):   # खुले-लाइसेंस की फ़ोटो का श्रेय कैप्शन में
        script["caption"] = (script.get("caption") or "").rstrip() + "\n\nफ़ोटो: " + "; ".join(vis.credits[:6])
    try:   # लंबे वीडियो के लिए YouTube अध्याय (पहला 0:00 पर, हर अध्याय ≥10 सेकंड, कम-से-कम 3)
        if sum(p["dur"] for p in plan) >= 150:
            t, ch, last = 0.0, [], -99.0
            for p in plan:
                if not ch or t - last >= 10:
                    ch.append([int(t), (scenes[p["i"]].get("headline") or "")[:60]])
                    last = t
                t += p["dur"]
            if len(ch) >= 3:
                script.setdefault("seo", {})["chapters"] = ch
    except Exception as e:
        log(f"अध्याय-समय नहीं बने ({str(e)[:80]})")
    return {"video": final, "thumb": thumb, "duration": duration(final), "orient": orient}
