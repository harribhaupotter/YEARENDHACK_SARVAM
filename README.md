# TTS-Fuzz

Tries to break AI voices in Indian languages, the way real use would. Testing a New TTS model. Mock by default; `--live` spends real credits.

## Status

Started. The app already calls live Sarvam APIs:

- **Text to speech:** `POST /text-to-speech` and `/text-to-speech/stream`, in `runner/clients.py` and `lab/net.py`.
- **Speech to text:** `POST /speech-to-text`, in `evaluator/asr.py`, to check what was really said.

Working today: two games (Faryaad and Chupke), 13 stress tests, live voice tests, and a blind arena.

## Run it

```bash
uv venv .venv && uv pip install -p .venv -r requirements.txt
source .venv/bin/activate
python -m runner run --dry-run                                  # plan and cost, sends nothing
python -m runner run --takes 3 --all-speakers --transport stream # mock run
python -m runner evaluate RUN_ID                                # re-score, no new TTS requests
./run.sh                                                        # the site: http://127.0.0.1:8001
python -m pytest -q
```

Live: `python -m runner run --live --max-credits 5 --prompt fin-otp-enhi`. Put the key in `.env`.

Filters: `--category financial_entities`, `--prompt fin-otp-enhi`. Control run: `--model NAME`, with its rate in `.env`.

## Chupke, the stealth game

A thief and their partner Meera are inside a haveli at night. The thief must stay hidden, so Mithu, a talking parrot, carries
the messages. Mithu speaks with a Sarvam voice, and the guards react to **how he really said it**. Open
http://127.0.0.1:8001/chupke. The insights are at `/chupke/findings`.

**How to play.** The game explains itself on the first visit, and again under **How to play**.

1. Read the goal. Each scene has one goal and one rule.
2. Choose Whisper, Full voice or Shout for each sentence. Some scenes also need a laugh, cough, cry or sigh in the right place.
   Or say the line into the microphone, and the choices are set to match you. This needs a Sarvam key. The first time, you also
   read one text in your normal voice. Recordings are not saved.
3. Send Mithu and watch the guards. The result says whether it was your choice or the voice, and what the line taught us.

Mithu gets the voice that has been played least, so the findings cover all of them. Settings has the voice, language and speed.

| Scene | What you must do | What it tests |
|---|---|---|
| Sleeping guard | Whisper one direction | Does `<whisper>` work at all? |
| Long gallery | Whisper several sentences | How long does a whisper last? |
| Distraction | Shout at the guard, then whisper to Meera | Can the voice switch inside one request? |
| Secret code | Whisper four digits | Do numbers survive a whisper? |
| Running out of time | Whisper before the guard returns | Does the style survive a time limit? |
| The signal | Cough right after the guard looks at the moon | Does `[COUGH]` come exactly where it was written? |
| The nobleman's joke | Laugh first, then speak normally | Is `[LAUGH]` a laugh, and does the voice recover? |
| The fake ghost | Cry, speak, then sigh | Can one request hold `[CRY]` and `[SIGH]`? |

**Who is to blame?** Each sentence is compared three ways: what the scene needs, what you asked for with tags, and what
the audio really sounds like. If you asked for the wrong thing, you are caught. If the voice did the wrong thing, it is
"Mithu slipped, not you": the try is free, and the identical request is sent five more times to see if the problem repeats.
If it does, the game changes one thing at a time (slower, a tag on every sentence, that part alone) to see what fixes it.
A missing whisper is only blamed on the voice when two separate judges agree. If the evidence is mixed, nobody is blamed.

**Questions with answers.** `chupke/studies.py` compares lines that differ in one way, for example the same whisper with and
without a cry in front, on every voice. The findings page says what was found, how likely luck is, and what to do about it.
Luck is worked out per voice with an exact test, and the bar rises with the number of questions. Three questions about the
cry (tag order, a cry in the middle, asking again) were added after the first answers came in, and the fading whisper got two
more takes per voice. One chart shows which voices can hold a whisper through five sentences.

**Check it by ear.** The findings page plays one sentence at a time without saying where it came from. The clips behind the
main findings come first, and the keys W, N, S and X answer. What people heard is then shown next to each finding.

**Pack for Sarvam.** One zip with the findings, the clips (good and bad from the same voice where possible) and the exact
request with its request ID.

**A demo from a link.** `python -m chupke.demo record` makes the clips (about 5 credits), and `python -m chupke.demo build FOLDER`
writes a plain website: the full 3D game with recorded Sarvam answers, slips included, and the findings. It needs no key and no server
code. Try it with `python -m http.server -d FOLDER`.

**Two scores.** *Your direction*: right style 40, message complete 30, few words 20, few tries 10. *The voice*: speech that
sounded as asked 60, key facts and words heard by Saaras 40.

**How it hears a whisper.** `chupke/listen.py` takes five measurements (vocal-cord activity, how clean the pulse is,
low against high energy, chest energy, pitch), each relative to the same voice speaking normally. Volume is not used.
The weights were learned from the public Sarvam clips of [TagCheck](https://github.com/Alafedoyinsola/tagcheck) (MIT licence), and every voice was judged by
weights that never heard it: 268 of 293 clips matched the requested style. Limits to know:

- Those labels are the tags that were requested, not human opinions. Do the blind listening check on the findings page.
- The second whisper judge is CED's own "whispering" label. On 180 clips of four human actors ([Expresso](https://speechbot.github.io/expresso/),
  used for testing only) it heard 30 of 30 whispers and took 0 of 150 other clips for one.
- We had no recordings of people shouting. A shout into the microphone must sound like one and be 8 dB louder than your normal voice.
- Only 6 shout clips were available, so shouts are the weakest part. When no shout was asked for, the game only decides
  between a whisper and a full voice. It took a normal clip for a whisper once in 239.
- A key fact that Saaras did not hear can be Saaras's mistake. Listen before reporting it.

**How it hears a laugh, cry, sigh or cough.** `chupke/sounds.py` takes the word times from Saaras. Any other stretch of
sound is not a word. Two open recognisers taught by human listeners, [YAMNet](https://huggingface.co/zeropointnine/yamnet-onnx)
and [CED-small](https://huggingface.co/k2-fsa/sherpa-onnx-ced-small-audio-tagging-2024-04-19) (both Apache-2.0), say what it is. On voices
they were not tuned on, they were sure about 118 of 153 sounds and right on 111 of those. Cries and sighs are often confused, so the
ghost scene accepts either, while the findings keep the strict answer. The models (38 MB) are downloaded once, on first use.

**Voices.** With a key in `.env`, the game uses Sarvam. "Practice voice" uses this Mac's own voices, costs nothing and
works offline. It slips on purpose sometimes, and its results are never mixed with Sarvam's. `CHUPKE_MAX_CREDITS` stops the
game's spending (default 100). One turn costs roughly 0.1 to 0.3 credits.

Code: `chupke/levels.py` (scenes and judging), `chupke/listen.py` (whisper, normal or shout), `chupke/sounds.py` (laugh, cry, sigh, cough), `chupke/act.py` (your performance to cards), `chupke/engine.py` (turns, retests,
fixed test), `chupke/studies.py` (questions), `chupke/pack.py`, `chupke/demo.py`, `chupke/report.py` (findings), `app/static/chupke/` (the 3D game). Retrain with `python -m chupke.train MANIFEST.json`.

## Pages

| Page | What it is |
|---|---|
| `/` | Home: play, why the game exists, or the testing room |
| `/story` | Faryaad, the choice-based story game, in 11 languages |
| `/chupke` | Chupke, the stealth game, in Hindi and English |
| `/tests` | Testing room: links to every tool below |
| `/voice-tests`, `/lab`, `/arena` | Live voice tests, stress tests, blind arena |
| `/story/findings`, `/chupke/findings` | What each game found |

## Faryaad, the story game

A farmer pleads with a king against a moneylender. In each of five scenes the player picks a saying and a mood, Bulbul
speaks it, and the king reacts. Nothing is typed. Every choice, right or wrong, is saved as a test.

- **Sayings:** `cases/sayings.yaml` has the same five meanings in 11 languages, plus one everyday sentence in each as a control.
  Have a native speaker read a language's lines before reporting its results.
- **Checks:** Saaras writes down what it heard and `story/sayings.py` compares letters, not words. More than 10% different
  means "check it", more than 45% means the king could not understand. The player then answers two questions: were the
  words right, and did it sound as asked?
- **Harness:** the Sayings test (`/lab/sayings`) sends the same lines many times. Both feed the table at `/story/findings`.
- **Limits:** Saaras may correct a famous saying the voice got wrong, so a clean result is not proof. Gujarati, Odia
  and Malayalam borrow a Hindi voice, because Pro has none of their own.
- **Credits:** shares `CHUPKE_MAX_CREDITS` with Chupke. One choice costs about 0.05 credits.

Code: `story/scenes.py` (the story), `story/engine.py` (turns and report), `app/story.py` (pages and API), `app/static/story/`.

## Live testing in the dashboard

At `/voice-tests`:

1. Record a line, or open a test case and choose **Test this case**.
2. Saaras writes down what you said. Fix the text and add tags, then **Send to the model**.
3. Compare the two voices. **Passed** is final. **Failed** opens a popup that replays both before your final answer.

Results go to the "Live tests" run. Every send spends real credits. Comparison cases are in `cases/comparison.yaml`;
cases added in the dashboard are stored in the local database. Recordings stay in `data/recordings/`, and are sent to
Sarvam for transcription. The microphone needs `127.0.0.1`, `localhost` or https. Non-WAV formats need `ffmpeg`.
There is no login: do not expose the server, because anyone who reaches it can spend your credits.

## The 13 tests and the arena

Open http://127.0.0.1:8001/lab. Each test has its own page: pick or write an input, set how hard to push, and run it.
**Run all 13** uses the starter inputs. Runs wait in a queue, so one test cannot spoil another's timings.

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
