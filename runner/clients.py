"""TTS clients: live Sarvam and a mock."""
import asyncio
import base64
import hashlib
import io
import json
import random
import re
import time
import wave
from dataclasses import dataclass, field

import httpx
import numpy as np
import websockets

import config
from runner.suites import strip_tags


@dataclass
class Synth:
    status: int
    audio: bytes | None = None          # WAV
    total_ms: float = 0
    chunk_ms: list = field(default_factory=list)  # arrival times, streaming only
    warnings: list = field(default_factory=list)
    request_id: str | None = None
    error: str | None = None
    retry_after: float | None = None
    mock_spoken: str | None = None


def to_wav(samples, rate=22050):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
    return buf.getvalue()


def retry_after(headers):
    try:
        return min(60.0, float(headers["retry-after"]))
    except (KeyError, ValueError):
        return None


class SarvamTTS:
    WAV_HEADER = 44

    def __init__(self, transport=None):
        self.key = config.api_key()
        self.http = httpx.AsyncClient(base_url=config.BASE_URL, timeout=90, transport=transport,
                                      headers={"api-subscription-key": self.key})

    async def close(self):
        await self.http.aclose()

    def _failed(self, r, ms):
        try:
            rid = r.json()["error"].get("request_id")
        except (ValueError, KeyError, TypeError, AttributeError):
            rid = None
        return Synth(r.status_code, error=r.text[:1000].replace(self.key, "[REDACTED]"), total_ms=ms,
                     request_id=rid or r.headers.get("x-request-id"), retry_after=retry_after(r.headers))

    async def synthesize(self, payload, transport, take):
        start = time.perf_counter()
        elapsed = lambda: (time.perf_counter() - start) * 1000
        if transport == "websocket":
            return await self._socket(payload, elapsed)
        try:
            if transport == "rest":
                r = await self.http.post("/text-to-speech", json=payload)
                ms = elapsed()
                if r.status_code != 200:
                    return self._failed(r, ms)
                body = r.json()
                audios = body.get("audios") or []
                return Synth(200, base64.b64decode(audios[0]) if audios else None, ms,
                             warnings=body.get("warnings") or [], request_id=body.get("request_id"))
            async with self.http.stream("POST", "/text-to-speech/stream",
                                        json={"output_audio_codec": "wav"} | payload) as r:
                if r.status_code != 200:
                    await r.aread()
                    return self._failed(r, elapsed())
                data, times = bytearray(), []
                async for chunk in r.aiter_bytes():
                    data += chunk
                    if len(data) > self.WAV_HEADER:  # a bare header is not audio yet
                        times.append(elapsed())
                raw = r.headers.get("x-tts-warnings")
                try:
                    warnings = json.loads(raw) if raw else []
                except ValueError:
                    warnings = [raw]
                return Synth(200, bytes(data) or None, elapsed(), times, warnings, r.headers.get("x-request-id"))
        except httpx.HTTPError as e:
            return Synth(0, error=f"{type(e).__name__}: {e}".replace(self.key, "[REDACTED]"), total_ms=elapsed())


    async def _socket(self, payload, elapsed):
        """The model should refuse this. 408 stands for a hang, and any audio is reported as an error."""
        url = config.BASE_URL.replace("http", "ws", 1) + "/text-to-speech/ws?model=" + payload["model"]
        setup = {k: v for k, v in payload.items() if k not in ("text", "model")}
        clean = lambda e: f"{type(e).__name__}: {e}".replace(self.key, "[REDACTED]")
        try:
            async with asyncio.timeout(15):
                async with websockets.connect(url, additional_headers={"api-subscription-key": self.key}) as ws:
                    for frame in (dict(type="config", data=setup), dict(type="text", data=dict(text=payload["text"])), dict(type="flush")):
                        await ws.send(json.dumps(frame))
                    async for message in ws:
                        reply = json.loads(message)
                        if reply.get("type") == "audio":
                            return Synth(200, error="The socket returned audio, though the model is documented as unavailable there", total_ms=elapsed())
                        if reply.get("type") == "error":
                            return Synth(400, error=json.dumps(reply)[:1000].replace(self.key, "[REDACTED]"), total_ms=elapsed())
                    return Synth(400, error=f"Closed with code {ws.close_code}: {ws.close_reason or 'no reason given'}", total_ms=elapsed())
        except TimeoutError:
            return Synth(408, error="No reply within 15 seconds", total_ms=elapsed())
        except websockets.InvalidStatus as e:
            body = (e.response.body or b"").decode(errors="replace")[:1000].replace(self.key, "[REDACTED]")
            return Synth(e.response.status_code, error=f"Refused on connect: {body}", total_ms=elapsed())
        except websockets.ConnectionClosed as e:
            return Synth(400, error=clean(e), total_ms=elapsed())
        except (OSError, ValueError, websockets.WebSocketException) as e:
            return Synth(0, error=clean(e), total_ms=elapsed())


class MockTTS:
    """Beeps instead of speech, with seeded faults so every detector gets exercised."""

    FAULTS = ["drop_entity", "truncate", "babble", "speak_tag", "silence", "clip", "http_500"]

    def __init__(self, prompts, fault_rate=0.3, force=None, speed=1.0):
        self.prompts = {p["text"]: p for p in prompts}
        self.fault_rate, self.force, self.speed = fault_rate, force, speed
        self.calls = {}

    async def synthesize(self, payload, transport, take):
        text = payload["text"]
        key = f"{text}|{payload['speaker']}|{transport}|{take}"
        rng = random.Random(hashlib.sha256(key.encode()).digest())
        call = self.calls[key] = self.calls.get(key, 0) + 1
        rid = f"mock-{rng.getrandbits(40):010x}"
        fault = self.force or (rng.choice(self.FAULTS) if rng.random() < self.fault_rate else None)
        start = time.perf_counter()
        elapsed = lambda: (time.perf_counter() - start) * 1000

        if len(text) > config.CHAR_LIMIT or not strip_tags(text):
            return Synth(400, error="mock: invalid text", request_id=rid, total_ms=elapsed())
        if fault == "http_500":
            return Synth(500, error="mock: internal error", request_id=rid, total_ms=elapsed())
        if self.force is None and call == 1 and rng.random() < 0.05:
            return Synth(429, error="mock: busy", request_id=rid, retry_after=0.05, total_ms=elapsed())

        prompt = self.prompts[text]
        spoken = self._speak(prompt, fault)
        audio = to_wav(self._beeps(spoken, fault, payload.get("pace", 1.0)))
        chunks = []
        parts = 8 if transport == "stream" else 1
        for i in range(parts):
            await asyncio.sleep(self.speed * rng.uniform(0.005, 0.03) * (3 if i == 0 else 1))
            chunks.append(elapsed())
        return Synth(200, audio, elapsed(), chunks if transport == "stream" else [],
                     ["mock: emotion tag corrected"] if prompt.get("expect_warning") else [],
                     rid, mock_spoken=spoken)

    @staticmethod
    def _speak(prompt, fault):
        spoken = prompt["references"][0]
        words = spoken.split()
        if fault == "drop_entity":
            for e in prompt["entities"]:
                hit = next((a for a in e["accept"] if a in spoken), None)
                if hit:
                    return spoken.replace(hit, " ")
            del words[len(words) // 2]
        elif fault == "truncate":
            words = words[: max(1, int(len(words) * 0.6))]
        elif fault == "babble":
            words += words[-3:] * 6
        elif fault == "speak_tag":
            words.insert(0, (re.findall(r"[<\[](\w+)", prompt["text"]) or ["asterisk"])[0].lower())
        return " ".join(words)

    @staticmethod
    def _beeps(spoken, fault, pace):
        rate, out = 22050, [np.zeros(2200)]
        for word in spoken.split():
            t = np.arange(int(rate * len(word) / 14 / pace)) / rate
            pitch = 140 + sum(map(ord, word)) % 160
            out += [0.35 * np.sin(2 * np.pi * pitch * t) * np.hanning(len(t)) ** 0.3, np.zeros(700)]
        x = np.concatenate(out)
        if fault == "silence":
            x = np.concatenate([np.zeros(rate * 2), x])
        return x * 9 if fault == "clip" else x
