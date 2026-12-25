"""One request at a time, with optional network damage, plus playback and sound measurements."""
import asyncio
import base64
import json
import socket
import subprocess
import time

import httpx
import numpy as np

import config
from evaluator import audio
from runner.clients import retry_after

PIECE = 1024
RAW = {"mulaw": "mulaw", "alaw": "alaw"}  # sent without a header


class Net:
    def __init__(self, transport=None):
        def client(**kw):
            return httpx.AsyncClient(base_url=config.BASE_URL, timeout=90, headers={"api-subscription-key": self.key},
                                     limits=httpx.Limits(max_connections=200, max_keepalive_connections=100),
                                     transport=transport or httpx.AsyncHTTPTransport(limits=httpx.Limits(max_connections=200, max_keepalive_connections=100), **kw))
        self.key = config.api_key()
        self.fast = client()
        # A small receive buffer makes the server feel the slow reader, as on a real weak link.
        self.slow = client(socket_options=[(socket.SOL_SOCKET, socket.SO_RCVBUF, 8192)])

    async def close(self):
        await self.fast.aclose()
        await self.slow.aclose()

    async def fetch(self, payload, transport="stream", kbps=0, outage_at=None, outage_s=0, cut_bytes=None):
        start = time.perf_counter()
        now = lambda: time.perf_counter() - start
        out = dict(status=0, data=b"", chunks=[], total_ms=None, error=None, warnings=[], request_id=None, retry_after=None)
        clean = lambda t: t[:600].replace(self.key, "[REDACTED]")
        http = self.slow if kbps or outage_s else self.fast
        try:
            if transport == "rest":
                r = await http.post("/text-to-speech", json=payload)
                out.update(status=r.status_code, total_ms=now() * 1000, retry_after=retry_after(r.headers))
                if r.status_code != 200:
                    return out | dict(error=clean(r.text))
                body = r.json()
                audios = body.get("audios") or [""]
                return out | dict(data=base64.b64decode(audios[0]), warnings=body.get("warnings") or [], request_id=body.get("request_id"))
            async with http.stream("POST", "/text-to-speech/stream", json=payload) as r:
                out.update(status=r.status_code, retry_after=retry_after(r.headers), request_id=r.headers.get("x-request-id"))
                if r.status_code != 200:
                    await r.aread()
                    return out | dict(error=clean(r.text), total_ms=now() * 1000)
                raw = r.headers.get("x-tts-warnings")
                try:
                    out["warnings"] = json.loads(raw) if raw else []
                except ValueError:
                    out["warnings"] = [raw]
                data, chunks, link, first, dark = bytearray(), out["chunks"], 0.0, None, False
                async for block in r.aiter_raw():
                    link = max(link, now())
                    for i in range(0, len(block), PIECE):
                        piece = block[i:i + PIECE]
                        if kbps:
                            link += len(piece) * 8 / (kbps * 1000)
                        if first is None and len(data) + len(piece) > 44:
                            first = link
                        if outage_s and not dark and first is not None and link >= first + outage_at:
                            link, dark = link + outage_s, True
                        chunks.append((link * 1000, len(piece)))
                        data += piece
                        if cut_bytes and len(data) >= cut_bytes:
                            break
                    out["data"] = bytes(data)
                    if link > now():
                        await asyncio.sleep(link - now())
                    if cut_bytes and len(data) >= cut_bytes:
                        out["cut"] = True
                        break
                return out | dict(total_ms=now() * 1000)
        except httpx.HTTPError as e:
            return out | dict(error=clean(f"{type(e).__name__}: {e}"), total_ms=now() * 1000)


def decode(data, codec="wav", rate=8000):
    """Any codec to mono float samples and a sample rate."""
    if codec == "wav":
        return audio.read_wav(data)
    source = ["-f", RAW[codec], "-ar", str(rate), "-ac", "1"] if codec in RAW else []
    p = subprocess.run(["ffmpeg", "-v", "error", *source, "-i", "pipe:0", "-c:a", "pcm_s16le", "-f", "wav", "pipe:1"],
                       input=data, capture_output=True, timeout=60)
    if not p.stdout:
        raise ValueError(f"could not decode the {codec} audio")
    return audio.read_wav(p.stdout)


def playback(chunks, seconds, header, prebuffer_s):
    """What a listener hears: playback starts once prebuffer_s is stored, and pauses to refill when it runs dry."""
    size = sum(n for _, n in chunks) - header
    if size <= 0 or not seconds:
        return dict(start_ms=None, stalls=[], silence_s=0)
    per_byte, stalls = seconds / size, []
    stored, runs_out, started, dry_since, skip = 0.0, 0.0, None, None, header
    for i, (ms, n) in enumerate(chunks):
        t, use = ms / 1000, max(0, n - skip)
        skip = max(0, skip - n)
        last = i == len(chunks) - 1
        if started is not None and dry_since is None and t > runs_out + 1e-6:
            dry_since, stored = runs_out, 0.0
        if started is None or dry_since is not None:
            stored += use * per_byte
            if stored >= prebuffer_s or last:
                if started is None:
                    started = t
                else:
                    stalls.append(dict(at=round(dry_since - started - sum(s["s"] for s in stalls), 2), s=round(t - dry_since, 3)))
                    dry_since = None
                runs_out = t + stored
        else:
            runs_out += use * per_byte
    return dict(start_ms=started * 1000, stalls=stalls, silence_s=round(sum(s["s"] for s in stalls), 3))


def sound(samples, rate):
    """Signal facts. Pitch is the median voiced pitch: a stand-in for voice drift, not speaker recognition."""
    info = audio.analyse(samples, rate)
    if info["silent"]:
        return info | dict(loud_db=None, pitch_hz=None)
    size = int(rate * 0.04)
    frames = samples[:len(samples) // size * size].reshape(-1, size)
    rms = np.sqrt((frames ** 2).mean(axis=1))
    voiced = frames[rms > 10 ** (-40 / 20)]
    loud = 20 * np.log10(np.sqrt((voiced ** 2).mean())) if len(voiced) else None
    pitch = None
    if len(voiced):
        x = (voiced - voiced.mean(axis=1, keepdims=True)) * np.hanning(size)
        ac = np.fft.irfft(np.abs(np.fft.rfft(x, 2 * size)) ** 2)[:, :size]
        lo, hi = int(rate / 400), min(size - 1, int(rate / 70))
        lag = ac[:, lo:hi].argmax(axis=1) + lo
        strong = ac[np.arange(len(ac)), lag] > 0.45 * ac[:, 0]
        pitch = float(np.median(rate / lag[strong])) if strong.sum() >= 3 else None
    return info | dict(loud_db=None if loud is None else float(loud), pitch_hz=pitch)
