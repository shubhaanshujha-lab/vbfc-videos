#!/usr/bin/env python3
"""VBFC वीडियो वर्कर: post.vbfc.org.in से काम लेता है, वीडियो बनाता है, वापस अपलोड करता है।"""
import json, os, shutil, sys, tempfile, time, traceback
import requests
from pipeline.common import env, log
from pipeline import script as S, render
from pipeline.visuals import Visuals

PANEL = env("PANEL_URL").rstrip("/")
KEY = env("WORKER_KEY")
MAX_JOBS = int(env("MAX_JOBS", "3"))
BUDGET_MIN = float(env("BUDGET_MIN", "70"))  # इतने मिनट बाद नया काम न लें


def api(action: str, data=None, files=None, tries=3):
    url = f"{PANEL}/vworker.php"
    last = None
    for i in range(tries):
        try:
            r = requests.post(url, params={"action": action}, headers={"X-Worker-Key": KEY},
                              data=data, files=files, timeout=900)
            if r.status_code == 200:
                return r.json()
            last = f"HTTP {r.status_code}: {r.text[:200]}"
            if r.status_code < 500 and r.status_code != 429:
                break  # 4xx पर दोबारा कोशिश बेकार (जैसे 403 ग़लत कुंजी, 413 बहुत बड़ा अपलोड)
        except Exception as e:
            last = str(e)
        time.sleep(4 * (i + 1))
    raise RuntimeError(f"पैनल से बात नहीं हुई ({action}): {last}")


def fetch_media(job: dict, work: str) -> dict:
    """पैनल से इस काम की मीडिया उतारता है -> {id: {path, kind, role}}। जो न उतरे उसे छोड़ देता है।"""
    got = {}
    d = os.path.join(work, "media")
    os.makedirs(d, exist_ok=True)
    for m in job.get("media") or []:
        path = os.path.join(d, f"{m['id']}.{m.get('ext') or 'bin'}")
        ok = False
        for i in range(3):
            try:
                with requests.get(f"{PANEL}/vworker.php", params={"action": "media", "id": m["id"]},
                                  headers={"X-Worker-Key": KEY}, stream=True, timeout=600) as r:
                    if r.status_code == 404:
                        break
                    r.raise_for_status()
                    with open(path, "wb") as f:
                        for chunk in r.iter_content(1 << 20):
                            f.write(chunk)
                ok = True
                break
            except Exception as e:
                log(f"मीडिया #{m['id']} उतरी नहीं ({str(e)[:100]})")
                time.sleep(3 * (i + 1))
        if ok:
            got[int(m["id"])] = {"path": path, "kind": m["kind"], "role": m.get("role", "scene")}
        else:
            log(f"मीडिया #{m['id']} छोड़ दी")
    if got:
        log(f"आपकी मीडिया उतरी: {len(got)} फ़ाइल")
    return got


def make_previews(job: dict, script: dict, only=None) -> None:
    """जाँच-पन्ने के लिए हर दृश्य की पृष्ठभूमि पहले ही चुनकर पैनल में रख देता है, ताकि आप देखकर बदल सकें।
    only=None: जिनकी पूर्वावलोकन-तस्वीर नहीं है उन सबकी; वरना सिर्फ़ वही दृश्य-क्रमांक (दोबारा बनवाने पर)।"""
    work = tempfile.mkdtemp(prefix=f"pv{job['id']}_")
    try:
        orient = "v" if job.get("fmt", "short") == "short" else "h"
        seed = 7 if only is None else int(time.time()) % 100000 + 11
        vis = Visuals(job.get("visuals", "mix"), orient, job.get("style", "ngo"), work, seed=seed, look=job.get("look") or "real")
        done = 0
        for i, sc in enumerate(script["scenes"]):
            if sc.get("kind") == "outro" or sc.get("media_id") or sc.get("noimg"):
                continue
            if only is not None and i not in only:
                continue
            if only is None and sc.get("pv_id"):
                continue
            try:
                bg = vis.get(i, sc)
                if bg["type"] == "none" or not os.path.exists(bg["path"]):
                    continue
                mime = "video/mp4" if bg["type"] == "video" else "image/jpeg"
                with open(bg["path"], "rb") as f:
                    r = api("preview", data={"id": job["id"], "idx": i, "old": int(sc.get("pv_id") or 0)},
                            files={"img": (os.path.basename(bg["path"]), f, mime)})
                sc["pv_id"] = int(r["pid"])
                sc["pv_kind"] = bg["type"]
                done += 1
            except Exception as e:
                log(f"दृश्य {i + 1}: पूर्वावलोकन नहीं बना ({str(e)[:120]})")
        log(f"पूर्वावलोकन तस्वीरें तैयार: {done}")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    script.pop("_regen", None)


def process(job: dict) -> None:
    jid = job["id"]
    log(f"== काम #{jid}: {job.get('style')} / {job.get('fmt')} / {job.get('mode')} ==")
    script = json.loads(job["script"]) if job.get("script") else None
    if script is not None and script.get("_regen") is not None:      # जाँच-पन्ने से "तस्वीरें दोबारा बनाएँ"
        make_previews(job, script, set(int(x) for x in script["_regen"]))
        api("script", data={"id": jid, "script": json.dumps(script, ensure_ascii=False)})
        log("नई तस्वीरें पैनल में जाँच के लिए भेज दीं")
        return
    if script is None:
        script = S.make_script(job)
        log(f"स्क्रिप्ट बनी: {len(script['scenes'])} दृश्य")
        chk = (script.get("_check") or {}).get("status")
        if chk == "issues":
            log("तथ्य-जाँच में स्रोत से न मिलने वाली बातें मिलीं — स्क्रिप्ट जाँच के लिए रोक रहा हूँ")
            job["review"] = 1
        if job.get("review"):
            try:
                make_previews(job, script)
            except Exception as e:
                log(f"पूर्वावलोकन छोड़ दिए ({str(e)[:120]})")
            api("script", data={"id": jid, "script": json.dumps(script, ensure_ascii=False)})
            log("स्क्रिप्ट पैनल में जाँच के लिए भेज दी")
            return
    work = tempfile.mkdtemp(prefix=f"vbfc{jid}_")
    out = os.path.join(work, "out")
    try:
        job["_media"] = fetch_media(job, work)
        res = render.build_video(job, script, os.path.join(work, "w"), out)
        mb = os.path.getsize(res["video"]) / 1e6
        log(f"वीडियो तैयार: {res['duration']:.0f}s, {mb:.1f} MB — अपलोड")
        with open(res["video"], "rb") as fv, open(res["thumb"], "rb") as ft:
            api("done", data={"id": jid, "duration": f"{res['duration']:.1f}", "orient": res["orient"],
                              "script": json.dumps(script, ensure_ascii=False)},
                files={"video": (f"video_{jid}.mp4", fv, "video/mp4"), "thumb": (f"thumb_{jid}.jpg", ft, "image/jpeg")})
        log(f"#{jid} पैनल में पहुँच गया ✔")
    finally:
        shutil.rmtree(work, ignore_errors=True)


def topics_run() -> None:
    """रोज़/माँग पर विषय-सुझाव का काम (पैनल की कतार में हो तो)।"""
    try:
        r = api("topics_claim")
    except Exception as e:
        log(f"सुझाव-कतार नहीं पढ़ सका ({str(e)[:100]})")
        return
    run = r.get("run")
    if not run:
        return
    log(f"== विषय-सुझाव #{run['id']} ==")
    try:
        from pipeline import topics
        ideas, notes = topics.make_ideas(run)
        api("topics_done", data={"id": run["id"], "ideas": json.dumps(ideas, ensure_ascii=False), "note": "; ".join(notes)[:300]})
        log(f"सुझाव पैनल में पहुँच गए: {len(ideas)}")
    except Exception as e:
        traceback.print_exc()
        try:
            api("topics_fail", data={"id": run["id"], "error": str(e)[:900]})
        except Exception as e2:
            log(f"सुझाव की विफलता दर्ज नहीं हो सकी: {e2}")


def main() -> int:
    if not PANEL or not KEY:
        log("PANEL_URL / WORKER_KEY secrets नहीं मिले")
        return 2
    topics_run()
    t0 = time.time()
    done = 0
    for _ in range(MAX_JOBS):
        if (time.time() - t0) / 60 > BUDGET_MIN:
            log("समय-सीमा के पास हूँ; बाक़ी काम अगली बार")
            break
        r = api("claim")
        job = r.get("job")
        if not job:
            log("कोई काम नहीं" if done == 0 else "कतार ख़ाली")
            break
        try:
            process(job)
            done += 1
        except Exception as e:
            traceback.print_exc()
            msg = str(e)[:900]
            try:
                api("fail", data={"id": job["id"], "error": msg})
            except Exception as e2:
                log(f"विफलता भी दर्ज नहीं हो सकी: {e2}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
