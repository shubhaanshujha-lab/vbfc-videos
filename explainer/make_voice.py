"""explainer/lines.json की हर पंक्ति के लिए आवाज़ बनाता है (pipeline/tts.py से: Google Aoede, न चले तो edge-tts)।
नतीजा: explainer/out/line_N.wav और explainer/out/timing.json (हर पंक्ति की अवधि)।"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline.tts import synth
from pipeline.common import log

here = os.path.dirname(os.path.abspath(__file__))
cfg = json.load(open(os.path.join(here, "lines.json"), encoding="utf-8"))
out = os.path.join(here, "out")
os.makedirs(out, exist_ok=True)
timing = []
for i, text in enumerate(cfg["lines"]):
    wav = os.path.join(out, f"line_{i}.wav")
    d = synth(text, cfg.get("lang", "hi"), cfg.get("gender", "female"), wav)
    log(f"पंक्ति {i}: {d:.2f}s")
    timing.append({"i": i, "file": f"line_{i}.wav", "seconds": round(d, 3)})
json.dump({"id": cfg["id"], "lines": timing}, open(os.path.join(out, "timing.json"), "w"), ensure_ascii=False, indent=1)
