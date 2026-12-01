"""पार्श्व-संगीत: शून्य से बनाया गया (कोई सैंपल/कॉपीराइट नहीं)। assets/music/ में आपका लाइसेंस वाला mp3 हो तो वही लगेगा।"""
import glob, os, random, wave
import numpy as np
from .common import ffmpeg, run, duration, log

SR = 32000
NOTE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "Bb": 10, "B": 11}


def midi(n: int) -> float:
    return 440.0 * 2 ** ((n - 69) / 12)


def chord(root: str, kind: str, octave: int = 4):
    r = 12 * (octave + 1) + NOTE[root]
    iv = {"": (0, 4, 7), "m": (0, 3, 7), "maj7": (0, 4, 7, 11), "m7": (0, 3, 7, 10), "6": (0, 4, 7, 9)}[kind]
    return [r + i for i in iv]


MOODS = {
    "warm":   dict(bpm=88,  prog=[("A", "m"), ("F", ""), ("C", ""), ("G", "")], pad=0.5, pluck=0.35),
    "bright": dict(bpm=108, prog=[("C", ""), ("G", ""), ("A", "m"), ("F", "")], pad=0.4, pluck=0.45),
    "epic":   dict(bpm=96,  prog=[("D", "m"), ("Bb", ""), ("F", ""), ("C", "")], pad=0.65, pluck=0.25),
    "calm":   dict(bpm=72,  prog=[("C", "maj7"), ("A", "m7"), ("F", "maj7"), ("G", "6")], pad=0.55, pluck=0.3),
}


def _env(n, a, r):
    e = np.ones(n)
    a, r = min(a, n // 2), min(r, n // 2)
    e[:a] = np.linspace(0, 1, a)
    e[-r:] = np.linspace(1, 0, r)
    return e


def synth_loop(mood: str, out_wav: str, cycles: int = 2, seed: int = 3) -> float:
    m = MOODS.get(mood, MOODS["warm"])
    rnd = np.random.default_rng(seed)
    beat = 60.0 / m["bpm"]
    bar = beat * 4
    prog = list(m["prog"])
    total = bar * len(prog) * cycles
    n_total = int(total * SR)
    tail = int(2.0 * SR)
    buf = np.zeros(n_total + tail)

    def add(sig, start):
        s = int(start * SR)
        buf[s:s + len(sig)] += sig[: len(buf) - s]

    t = 0.0
    for c in range(cycles):
        for root, kind in prog:
            semis = chord(root, kind, 4)
            # पैड
            n = int((bar + 1.2) * SR)
            tt = np.arange(n) / SR
            pad = np.zeros(n)
            for note in semis:
                f = midi(note - 12)
                for det in (-0.4, 0.4):
                    pad += np.sin(2 * np.pi * (f + det) * tt) + 0.25 * np.sin(2 * np.pi * 2 * (f + det) * tt)
            pad *= _env(n, int(0.5 * SR), int(1.0 * SR)) * (m["pad"] / (len(semis) * 3))
            add(pad, t)
            # बेस
            nb = int(beat * 2 * SR)
            tb = np.arange(nb) / SR
            f0 = midi(semis[0] - 24)
            bass = np.sin(2 * np.pi * f0 * tb) * np.exp(-tb * 1.6) * 0.34
            add(bass, t)
            add(bass * 0.8, t + beat * 2)
            # पिज़्ज़िकाटो-सी arpeggio (आठवें स्वर)
            order = [0, 1, 2, 1, 2, 1, 2, 3 % len(semis)]
            for i, oi in enumerate(order):
                note = semis[oi % len(semis)] + 12
                f = midi(note)
                np_ = int(0.7 * SR)
                tp = np.arange(np_) / SR
                pl = (np.sin(2 * np.pi * f * tp) * np.exp(-tp * 7) + 0.3 * np.sin(2 * np.pi * 2 * f * tp) * np.exp(-tp * 11))
                pl *= m["pluck"] * 0.3 * (0.8 + 0.2 * rnd.random())
                add(pl, t + i * beat / 2)
            t += bar
    # लूप के लिए पूँछ को शुरुआत में मोड़ें
    y = buf[:n_total].copy()
    y[: min(tail, len(buf) - n_total)] += buf[n_total:n_total + tail][: len(y)]
    y = y / (np.max(np.abs(y)) + 1e-9) * 0.85
    # हल्का स्टीरियो
    d = int(0.012 * SR)
    L = y
    R = np.concatenate([np.zeros(d), y[:-d]])
    st = np.stack([L, R], axis=1)
    pcm = (st * 32767).astype("<i2")
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return total


def music_for(mood: str, work: str, assets_dir: str) -> str:
    """लौटाता है: संगीत फ़ाइल का रास्ता (उपयोगकर्ता का mp3 हो तो वही)।"""
    own = sorted(glob.glob(os.path.join(assets_dir, "music", "*.mp3")) + glob.glob(os.path.join(assets_dir, "music", "*.wav")))
    good = []
    for f in own:
        try:   # ख़राब/अधूरी/नकली mp3 (जैसे वेबपेज या अधूरा अपलोड) हो तो उसे छोड़ दें, वीडियो न रुके
            if os.path.getsize(f) > 20000 and duration(f) > 5:
                run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-t", "3", "-i", f, "-f", "null", "-"])
                good.append(f)
                continue
        except Exception:
            pass
        log(f"संगीत फ़ाइल ख़राब, छोड़ दी: {os.path.basename(f)}")
    if good:
        return random.Random(len(good)).choice(good)
    out = os.path.join(work, f"music_{mood}.wav")
    if not os.path.exists(out):
        synth_loop(mood, out)
    return out
