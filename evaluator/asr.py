"""Transcribers: Saaras, local Whisper and a mock."""
import asyncio

import httpx
import numpy as np

import config
from evaluator import audio
from runner.clients import retry_after, to_wav

MAX_S, SEARCH_FROM_S = 28.0, 18.0  # Saaras REST accepts up to 30 s


def split(samples, rate):
    """Cut long audio at its quietest 200 ms, between 18 and 28 seconds in."""
    parts, win = [], rate // 5
    while len(samples) > MAX_S * rate:
        lo = int(SEARCH_FROM_S * rate)
        power = np.convolve(samples[lo:int(MAX_S * rate)] ** 2, np.ones(win), "valid")
        cut = lo + int(power.argmin()) + win // 2
        parts.append(samples[:cut])
        samples = samples[cut:]
    return parts + [samples]


class SaarasASR:
    """No keyterms on purpose: hinting the expected words would hide the model's mistakes."""
    name, paid = "saaras:v4", True

    def __init__(self, mode="codemix", transport=None):
        self.mode = mode
        self.http = httpx.AsyncClient(base_url=config.BASE_URL, timeout=60, transport=transport,
                                      headers={"api-subscription-key": config.api_key()})

    async def close(self):
        await self.http.aclose()

    async def transcribe(self, path, language_code, mock_spoken):
        samples, rate = audio.read_wav(path.read_bytes())
        return " ".join([await self._send(to_wav(p, rate), language_code) for p in split(samples, rate)])

    async def _send(self, wav, language_code):
        for attempt in range(1, 4):
            r = await self.http.post("/speech-to-text", files={"file": ("clip.wav", wav, "audio/wav")},
                                     data=dict(model="saaras:v4", mode=self.mode, language_code=language_code))
            if r.status_code == 200:
                return r.json()["transcript"]
            if r.status_code not in (429, 500, 503, 504) or attempt == 3:
                raise RuntimeError(f"Saaras HTTP {r.status_code}")
            await asyncio.sleep(retry_after(r.headers) or 2 ** attempt)


class MockASR:
    name = "mock"
    paid = False

    async def transcribe(self, path, language_code, mock_spoken):
        return mock_spoken or ""


class WhisperASR:
    name = "whisper"
    paid = False

    def __init__(self):
        try:
            from faster_whisper import WhisperModel
        except ImportError:
            raise SystemExit("Install local ASR first: uv pip install faster-whisper")
        self.model = WhisperModel("large-v3", compute_type="int8")
        self.lock = asyncio.Lock()

    async def transcribe(self, path, language_code, mock_spoken):
        def work():
            # No context carry-over: it can make Whisper invent loops of its own.
            segments, _ = self.model.transcribe(str(path), language=language_code[:2], condition_on_previous_text=False)
            return " ".join(s.text for s in segments)
        async with self.lock:
            return await asyncio.to_thread(work)


def get(name):
    return {"saaras": SaarasASR, "mock": MockASR, "whisper": WhisperASR}[name]()
