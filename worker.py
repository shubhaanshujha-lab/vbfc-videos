#!/usr/bin/env python3
"""VBFC वीडियो वर्कर: post.vbfc.org.in से काम लेता है, वीडियो बनाता है, वापस अपलोड करता है।"""
import json, os, shutil, sys, tempfile, time, traceback
import requests
from pipeline.common import env, log
from pipeline import script as S, render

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


def process(job: dict) -> None:
    jid = job["id"]
    log(f"== काम #{jid}: {job.get('style')} / {job.get('fmt')} / {job.get('mode')} ==")
    script = json.loads(job["script"]) if job.get("script") else None
    if script is None:
        script = S.make_script(job)
        log(f"स्क्रिप्ट बनी: {len(script['scenes'])} दृश्य")
        if job.get("review"):
            api("script", data={"id": jid, "script": json.dumps(script, ensure_ascii=False)})
            log("स्क्रिप्ट पैनल में जाँच के लिए भेज दी")
            return
    work = tempfile.mkdtemp(prefix=f"vbfc{jid}_")
    out = os.path.join(work, "out")
    try:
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


def main() -> int:
    if not PANEL or not KEY:
        log("PANEL_URL / WORKER_KEY secrets नहीं मिले")
        return 2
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
