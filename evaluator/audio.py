"""Signal checks on the decoded clip."""
import struct

import numpy as np


def read_wav(data):
    """16-bit PCM WAV to mono floats. Tolerates the unknown lengths found in streamed headers."""
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("not a WAV file")
    pos, fmt = 12, None
    while pos + 8 <= len(data):
        name, size = data[pos:pos + 4], struct.unpack("<I", data[pos + 4:pos + 8])[0]
        pos += 8
        if name == b"fmt ":
            fmt = struct.unpack("<HHIIHH", data[pos:pos + 16])
        elif name == b"data":
            if not fmt or fmt[5] != 16:
                raise ValueError("expected 16-bit PCM")
            end = min(len(data), pos + size) if size else len(data)
            frame = 2 * fmt[1]
            raw = data[pos:pos + (end - pos) // frame * frame]
            return np.frombuffer(raw, "<i2").reshape(-1, fmt[1]).mean(axis=1) / 32768, fmt[2]
        pos += size + size % 2
    raise ValueError("no audio data")


def analyse(samples, rate):
    if not len(samples):
        return dict(silent=True, lead_s=0, trail_s=0, clipped=0, speech_s=0)
    step = max(1, rate // 50)  # 20 ms frames
    frames = samples[:len(samples) // step * step].reshape(-1, step)
    rms = np.sqrt((frames ** 2).mean(axis=1)) if len(frames) else np.zeros(1)
    loud = np.flatnonzero(rms > 10 ** (-45 / 20))
    if not len(loud):
        return dict(silent=True, lead_s=len(samples) / rate, trail_s=0, clipped=0, speech_s=0)
    return dict(
        silent=False,
        lead_s=float(loud[0] * step / rate),
        trail_s=float((len(samples) - (loud[-1] + 1) * step) / rate),
        speech_s=float((loud[-1] + 1 - loud[0]) * step / rate),
        clipped=float((np.abs(samples) >= 0.999).mean()),
    )
