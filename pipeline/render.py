"""स्क्रिप्ट -> पूरा वीडियो (MP4)। हर दृश्य अलग फ़ाइल में एनकोड, फिर concat (-c copy), फिर आवाज़+संगीत जोड़ना।"""
import os, concurrent.futures as cf
from .common import env, log, ffmpeg, duration, atomic_mp4
from . import tts, music
from .slides import (Painter, bg_slide, overlay, caption_png, split_caption, caption_box, caption_y, dims, ASSETS)
from .visuals import Visuals
from . import usermedia
from .styles import get_style
from .langs import info

FPS = 30
ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-r", str(FPS),
       "-g", "60", "-profile:v", "high", "-an"]


def scene_pad(i: int, n: int, d: float) -> float:
    lead, tail = 0.2, (1.1 if i == n - 1 else 0.45)
    return lead, d + lead + tail


def render_scene(i, n, orient, bg, ov_png, caps, dur, out, logo=None):
    """caps: [(png, secs), ...]"""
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
    inputs += ["-framerate", str(FPS), "-i", ov_png, "-f", "concat", "-safe", "0", "-i", lst]
    cy = caption_y(orient)
    logo_f, logo_chain = "", ""
    if logo:
        inputs += ["-i", logo]
        lw = 190 if orient == "v" else 170
        lx, ly = (W - lw - 48, 150) if orient == "v" else (W - lw - 60, 130)
        logo_f = (f"[3:v]format=rgba,scale={lw}:-1,loop=loop=-1:size=1,fps={FPS},trim=duration={dur:.3f},setpts=PTS-STARTPTS[lg];")
        logo_chain = f"[a2][lg]overlay={lx}:{ly}:format=auto"
    fade = ""
    # पहले दृश्य में काले से फ़ेड-इन नहीं: Instagram/Facebook पहला फ़्रेम कवर बनाते हैं, काला फ़्रेम = काली थंबनेल
    if i == n - 1:
        fade += f",fade=t=out:st={max(0.0, dur - 0.5):.3f}:d=0.5"
    fc = (f"{bgf};"
          f"[1:v]format=rgba,loop=loop=-1:size=1,fps={FPS},trim=duration={dur:.3f},setpts=PTS-STARTPTS,"
          f"fade=t=in:st=0:d={0.01 if i == 0 else 0.3}:alpha=1[ov];"
          f"[2:v]format=rgba,fps={FPS},setpts=PTS-STARTPTS[cap];"
          f"{logo_f}"
          f"[bg][ov]overlay=0:0:format=auto[a];"
          + (f"[a][cap]overlay=0:{cy}:format=auto[a2];{logo_chain}" if logo else f"[a][cap]overlay=0:{cy}:format=auto")
          + f",trim=duration={dur:.3f},setpts=PTS-STARTPTS{fade},format=yuv420p[v]")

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
    scenes = script["scenes"]
    n = len(scenes)
    vis = Visuals(job.get("visuals", "mix"), orient, style_key, work, look=job.get("look") or "real")
    npoints = sum(1 for s in scenes if s["kind"] in ("point", "stat", "quote"))
    umedia = job.get("_media") or {}          # {id: {path, kind, role}}
    uassign = usermedia.assign(scenes, job, umedia) if umedia else {}
    logo_item = umedia.get(job.get("logo_id")) if job.get("logo_id") else None
    logo_path = logo_item["path"] if logo_item and os.path.exists(logo_item["path"]) else None
    if uassign:
        log(f"आपकी मीडिया {len(uassign)} दृश्यों में लगेगी")
    plan = []
    narr_parts = []

    with Painter(work) as P:
        pn = 0
        for i, sc in enumerate(scenes):
            wav = os.path.join(work, f"n{i}.wav")
            vlang = "hi" if info(lang).get("translit") else lang
            d = tts.synth(sc.get("voice_text") or sc["narration"], vlang, gender, wav)
            lead, dur = scene_pad(i, n, d)
            bg = usermedia.prepare(uassign[i], orient, work, i) if i in uassign else None
            if bg is None:
                bg = vis.get(i, sc)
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
    with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(render_scene, p["i"], n, orient, p["bg"], p["ov"], p["caps"], p["dur"], files[k], logo_path)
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
    ffmpeg("-ss", "1.2", "-i", final, "-frames:v", "1", "-q:v", "3", thumb)
    return {"video": final, "thumb": thumb, "duration": duration(final), "orient": orient}
