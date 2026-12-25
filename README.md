# TTS-Fuzz

Tries to break AI voices in Indian languages, the way real use would. Testing a New TTS model. Mock by default; `--live` spends real credits.

## Status

Started. The app already calls live Sarvam APIs:

- **Text to speech:** `POST /text-to-speech` and `/text-to-speech/stream`, in `runner/clients.py` and `lab/net.py`.
- **Speech to text:** `POST /speech-to-text`, in `evaluator/asr.py`, to check what was really said.

Working today: 12 stress tests with their own pages, and a blind arena where people pick the better voice.

## Run it

```bash
uv venv .venv && uv pip install -p .venv -r requirements.txt
source .venv/bin/activate
python -m runner run --dry-run                                  # plan and cost, sends nothing
python -m runner run --takes 3 --all-speakers --transport stream # mock run
python -m runner evaluate RUN_ID                                # re-score, no new TTS requests
uvicorn app.main:app --port 8001                                            # http://127.0.0.1:8001
python -m pytest -q
```

Live: `python -m runner run --live --max-credits 5 --prompt fin-otp-enhi`. Put the key in `.env`.

Filters: `--category financial_entities`, `--prompt fin-otp-enhi`. Control run: `--model NAME`, with its rate in `.env`.

## Live testing in the dashboard

1. Record a line, or open a test case and choose **Test this case**.
2. Saaras writes down what you said. Fix the text and add tags, then **Send to the model**.
3. Compare the two voices. **Passed** is final. **Failed** opens a popup that replays both before your final answer.

Results go to the "Live tests" run. Every send spends real credits. Comparison cases are in `cases/comparison.yaml`;
cases added in the dashboard are stored in the local database. Recordings stay in `data/recordings/`, and are sent to
Sarvam for transcription. The microphone needs `127.0.0.1`, `localhost` or https. Non-WAV formats need `ffmpeg`.
There is no login: do not expose the server, because anyone who reaches it can spend your credits.

## The 12 tests and the arena

Open http://127.0.0.1:8001/lab. Each test has its own page: pick or write an input, set how hard to push, and run it.
**Run all 12** uses the starter inputs. Runs wait in a queue, so one test cannot spoil another's timings.

- Starter inputs are in `cases/lab_inputs.yaml`, and the novels are in `cases/literature.yaml` with their Wikisource sources.
  Inputs saved on a page stay in the local database.
- In tests that take several lines, `tamil | text` changes the language of one line.
- The limits under **What counts as broken** are first guesses. Change them per run.
- **Playback stalls** limits the speed at which this computer reads the stream. It does not touch your real network.
- **Long scripts** compares pitch, volume and pace. Pitch stands in for voice drift: it is not speaker recognition.
- **Emotion** needs a listener. Guess before you open the answers.
- **Model drift** compares with the first finished run of the same model. Nothing runs it for you, so repeat it weekly.
- `/arena` plays the New TTS model against other models without naming them, at matched volume and with tags removed.

Code: `lab/tests.py` (what is sent and how it is judged), `lab/engine.py` (queue), `lab/net.py` (network and sound), `lab/arena.py`.

## Reading the results

- **P0:** a number or key entity was not heard, a 5xx, a rejected valid request, or no audio.
- **P1:** WER over 25%, a tag or symbol read aloud, babbling, truncation, odd duration, a broken documented rule.
- **P2:** long silence, clipping, stream gaps over 500 ms.
- **Needs listening:** the words are right, but emotion or acronym style needs a person.
- **Not scored:** rate limits, access errors or failed transcription. Never counted as model bugs.

A transcriber can mishear, so listen before reporting. "Not a bug" removes a clip from the export.
Thresholds are first guesses, at the top of `evaluator/evaluate.py`. Tune them on real clips.

## Credits

Each attempt, retries included, is logged before it is sent. A run must fit both `--max-credits` and
`TOTAL_CREDIT_BUDGET`. The ledger is local, so teammates' spending is not visible.
Set `TOTAL_CREDIT_BUDGET=unlimited` for no cap. Lab runs use only that total.

## Limits of the new Sarvam model that shape the tests

- No WebSocket. `--transport stream` means HTTP streaming.
- 500 characters per request, tags included.
- `temperature` and `enable_preprocessing` have no effect, and the docs advise writing numbers clearly.
  Digit failures are therefore labelled "admitted weakness" and are best reported as rates.
