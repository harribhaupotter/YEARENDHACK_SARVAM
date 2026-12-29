"""A second opinion on the clips of the experiments, sharing no code or weights with listen.py.

    python -m chupke.pulse

A full voice has a regular pulse from the vocal cords and a whisper mostly does not. This counts the 40 ms frames with a
clear pulse. Only the second sentence is measured, so a cry or laugh at the start cannot be mistaken for the voice.
"""
from collections import defaultdict

import numpy as np

import config
from chupke import engine
from db import store
from evaluator import audio

FRAME_S, CLEAR, QUIET = 0.04, 0.6, 0.15  # CLEAR: how alike two pulses must be. QUIET: softer frames, against the loud ones, are pauses
ARMS = dict(plain="whisper", cry="[CRY], then whisper", laugh="[LAUGH], then whisper", inside="whisper tag, then [CRY]", cry_first="[CRY], no whisper asked for")


def share(x, rate):
    """The share of frames with a clear pulse between 70 and 400 Hz, or None when there is no sound."""
    n = int(FRAME_S * rate)
    frames = [x[i:i + n] for i in range(0, len(x) - n, n // 2)]
    loud = np.array([np.sqrt(np.mean(f ** 2)) for f in frames])
    if not len(frames) or not loud.max():
        return None
    window = np.hanning(n)
    alike = lambda f: np.fft.irfft(abs(np.fft.rfft(f, 2 * n)) ** 2)[:n]
    fade, out = alike(window), []
    for f, level in zip(frames, loud):
        if level < QUIET * np.percentile(loud, 95):
            continue
        a = alike((f - f.mean()) * window)
        r = (a / a[0]) / (fade / fade[0] + 1e-9)
        out.append(r[int(rate / 400):min(int(rate / 70), int(0.8 * n))].max() > CLEAR)
    return float(np.mean(out))


def main():
    con, got = engine.db(), defaultdict(lambda: defaultdict(list))
    for r in map(store.decode, con.execute("SELECT * FROM chupke_turns WHERE source='study' AND mode='sarvam'")):
        parts = r["result"]["parts"]
        if r["level"] in ARMS and len(parts) > 1:
            x, rate = audio.read_wav((config.DATA / r["audio_path"]).read_bytes())
            v = share(np.asarray(x, float)[int((parts[1]["start"] + 0.1) * rate):int(parts[1]["end"] * rate)], rate)
            if v is not None:
                got[r["level"]][r["voice"]].append(v)
    con.close()
    if not got["plain"]:
        raise SystemExit("No experiment clips yet. Run the experiments on /chupke/findings first.")
    print("Second sentence: frames with a clear vocal-cord pulse (lower means more like a whisper)")
    for arm, name in ARMS.items():
        if voices := got[arm]:
            both = [v for v in voices if v in got["plain"]]
            more = sum(np.mean(voices[v]) > np.mean(got["plain"][v]) for v in both)
            print(f"  {name:28} median {np.median(sum(voices.values(), [])):4.0%} of {sum(map(len, voices.values()))} clips" + ("" if arm == "plain" else f", more voice than the plain whisper on {more} of {len(both)} voices"))


if __name__ == "__main__":
    main()
