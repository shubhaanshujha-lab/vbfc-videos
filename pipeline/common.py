import json, os, subprocess, time, shutil
import requests


def env(name: str, default: str = "") -> str:
    return (os.environ.get(name) or default).strip()


def log(msg: str) -> None:
    print(msg, flush=True)


def http(method: str, url: str, tries: int = 3, **kw) -> requests.Response:
    """सरल retry वाला HTTP। 4xx पर तुरंत लौटता है (पर 429 पर रुककर दोबारा)।"""
    kw.setdefault("timeout", 120)
    last = None
    for i in range(tries):
        try:
            r = requests.request(method, url, **kw)
            if r.status_code == 429 or r.status_code >= 500:
                last = RuntimeError(f"HTTP {r.status_code}")
                time.sleep(3 * (i + 1))
                continue
            return r
        except requests.RequestException as e:  # नेटवर्क त्रुटि
            last = e
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"अनुरोध विफल: {last}")


def run(cmd: list, **kw) -> subprocess.CompletedProcess:
    p = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if p.returncode != 0:
        raise RuntimeError("कमांड विफल: " + " ".join(map(str, cmd[:6])) + "\n" + (p.stderr or "")[-1500:])
    return p


def ffmpeg(*args, **kw) -> None:
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *map(str, args)], **kw)


def duration(path: str) -> float:
    p = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", path])
    return float(p.stdout.strip())


def atomic_mp4(final: str, build) -> None:
    """tmp नाम (अंत .mp4) में बनाकर ffmpeg सफल होने पर ही नाम बदलता है।"""
    tmp = final[:-4] + ".tmp.mp4"
    build(tmp)
    os.replace(tmp, final)


def which(name: str) -> bool:
    return shutil.which(name) is not None


def probe_dims(path: str):
    """(चौड़ाई, ऊँचाई) जैसी स्क्रीन पर दिखेगी (फ़ोन के घुमाए वीडियो का rotation जोड़कर); न मिले तो None।"""
    try:
        p = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                 "stream=width,height:stream_side_data=rotation:stream_tags=rotate", "-of", "json", path])
        st = json.loads(p.stdout)["streams"][0]
        w, h = int(st["width"]), int(st["height"])
        rot = 0
        for sd in st.get("side_data_list", []) or []:
            if "rotation" in sd:
                rot = int(float(sd["rotation"]))
        rot = rot or int(float((st.get("tags") or {}).get("rotate", 0) or 0))
        if abs(rot) % 180 == 90:
            w, h = h, w
        return w, h
    except Exception:
        return None
