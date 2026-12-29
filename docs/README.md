# Chupke (TTS-FUZZ): the full details

Every test, result, limit and setting. For a short introduction, start with the [main README](../README.md).

Chupke tries to break AI voices in Indian languages, the way real use would. The command-line tests use a free fake voice unless you
add `--live`, which spends real credits.

## Contents

- [Which Sarvam services it uses](#which-sarvam-services-it-uses)
- [Run it](#run-it)
- [Chupke, the stealth game](#chupke-the-stealth-game)
  - [The story](#the-story)
  - [How to play](#how-to-play)
  - [The voices of the story](#the-voices-of-the-story)
  - [The report](#the-report)
  - [What 440 clips showed (26 December 2026)](#what-440-clips-showed-26-december-2026)
  - [The listening scenes](#the-listening-scenes)
  - [The wide test](#the-wide-test)
  - [How to fix a word](#how-to-fix-a-word)
  - [Read a page](#read-a-page)
  - [Repair a story](#repair-a-story)
  - [The words](#the-words)
  - [Free play](#free-play)
  - [What each Sarvam model does here](#what-each-sarvam-model-does-here)
  - [Who is to blame?](#who-is-to-blame)
  - [Questions with answers](#questions-with-answers)
  - [Check it by ear](#check-it-by-ear)
  - [Pack for Sarvam](#pack-for-sarvam)
  - [The story from a link](#the-story-from-a-link)
  - [Free play from a link](#free-play-from-a-link)
  - [Two scores](#two-scores)
  - [How it hears a whisper](#how-it-hears-a-whisper)
  - [How it hears a laugh, cry, sigh or cough](#how-it-hears-a-laugh-cry-sigh-or-cough)
  - [Voices](#voices)
- [Pages](#pages)
- [Live testing in the dashboard](#live-testing-in-the-dashboard)
- [The 12 tests and the arena](#the-12-tests-and-the-arena)
- [Reading the results](#reading-the-results)
- [Credits](#credits)
- [Limits of the new Sarvam model that shape the tests](#limits-of-the-new-sarvam-model-that-shape-the-tests)

## Which Sarvam services it uses

- **Text to speech:** `POST /text-to-speech` and `/text-to-speech/stream`, in `runner/clients.py` and `lab/net.py`.
- **Speech to text:** `POST /speech-to-text`, in `evaluator/asr.py`, to check what was really said.
- **Text models:** language detection, transliteration, translation, Sarvam 105B, Sarvam Prism and Token Factory, in `chupke/brain.py`.

## Run it

```bash
./run.sh                                                        # first start sets everything up, then opens http://127.0.0.1:8001
source .venv-game/bin/activate                                  # for the commands below
python -m runner run --dry-run                                  # plan and cost, sends nothing
python -m runner run --takes 3 --all-speakers --transport stream # mock run
python -m runner evaluate RUN_ID                                # re-score, no new TTS requests
python -m pytest -q
```

Live: `python -m runner run --live --max-credits 5 --prompt fin-otp-enhi`. Put the key in `.env`.

The laugh, cough and second whisper judge needs `onnxruntime`, which has no build for Python 3.15 yet. `./run.sh` then uses its own
`.venv-game`. Without it, those sounds are always "could not tell".

Filters: `--category financial_entities`, `--prompt fin-otp-enhi`. Control run: `--model NAME`, with its rate in `.env`.

## Chupke, the stealth game

A thief and their partner Meera are inside a haveli at night. The thief must stay hidden, so Mithu, a talking parrot, carries
the messages. Mithu speaks with a Sarvam voice, and the guards react to **how he really said it**. Open
http://127.0.0.1:8001/chupke. The insights are at `/chupke/findings`.

### The story

The zamindar took every family's land papers and will sell the whole village to a merchant at sunrise. You, Meera and
Mithu have one night to bring them back. It is one story in four parts and 16 scenes, from the banyan tree at sunset to the same
tree at sunrise. The words are in `chupke/tale/`, one file for each of the 11 languages.

### How to play

Pick a language, read or listen, and decide. The scenes are played in seven ways, set in `chupke/play.py` (`KIND`):

| What you do | Scenes | What it tests in the voice |
|---|---|---|
| Choose how he says it | 4, 6, 8, 9, 11, 14 | Whisper, shout, speed, laugh, cry, sigh, cough |
| Choose a feeling, then say which one you heard | 1, 3, 12 | Happy, sad and angry |
| Choose the words | 2, 5, 15 | Whether every word is said |
| Listen and set the lock | 7 | Reading a code |
| Put a story in order | 10 | A longer line with changing voices |
| Hold to run while he shouts, let go when he stops | 13 | Switching between shout and normal at the right moment |
| Direct every sentence yourself | 16 | Any mix of styles |

If you chose wrong, the story answers and you choose again. If Mithu slipped, send him again for free or go on.
No machine here can tell a happy voice from a sad one, so the player's answer is the test. It is kept in the table `chupke_felt`.

### The voices of the story

Bulbul v3 tells it, v4 Flash is Meera, and the model in `TTS_MODEL` is everybody else. Each line is made the first time it
is needed and then kept, about 15 credits for a whole language. `CHUPKE_VOICE_MAX_CREDITS` stops this spending (default 180). The
button "Voices" turns them off.

### The report

It comes after the ending (`chupke/ending.py`). It lists every choice, what Mithu did and the clip, then says where this voice
fits and where to be careful, such as short whispers, long whispers, codes or laughs. A clip is judged on what was asked for, so a
wrong choice still tests the voice. "Fits" means at least 80% of the clips from all games so far were right, and anything under 10
clips is marked as an early sign. Clips nobody could judge and automatic retests are not counted.

### What 440 clips showed (26 December 2026)

`python -m chupke.sweep 5` had the new Sarvam model say the right line of every scene five
times in all 11 languages. Clips that could not be judged are left out, so totals differ. Ranges are 95%.

| Asked for | Came out right | Range |
|---|---|---|
| A four-digit code | 55 of 55 | 93% to 100% |
| A shout, then a whisper | 54 of 54 | 93% to 100% |
| A shout | 55 of 55 | 93% to 100% |
| A laugh | 52 of 52 | 93% to 100% (3 could not be judged) |
| A cough | 51 of 52 | 90% to 100% (3 could not be judged) |
| A cry | 23 of 26 | 71% to 96% (29 could not be judged) |
| A sigh | 18 of 25 | 52% to 86% (30 could not be judged) |
| One whispered sentence | 185 of 205 | 85% to 94% |
| A fast whisper, every key word heard | 45 of 55 | 70% to 90% |
| Four whispered sentences | 31 of 49 | 49% to 75% |

- **A long whisper fades.** The first sentence was a whisper in 51 of 53 clips, the last in 34 of 51.
- **It may depend on the voice.** Four whispered sentences held in 5 of 5 clips for Tamil (Gokul), Punjabi (Harpreet) and Bengali
  (Bimal), but in 0 of 5 for Kannada (Suchitra). With one or two voices per language, voice and language cannot be told apart.
- **Most lost words are one letter off** ("pillow" for "pillar"), in whispers. Saaras may have misheard them, so listen first.
- The normal voice was only tested together with a sound or a shout, and nobody has checked these clips by ear.

### The listening scenes

In `hear/`, `app/hear.py`. After five of the scenes the player becomes Meera or a guard and uses their own
ears: turn the lock to the code, say where the whisper stopped, name the sound or the emotion behind the curtain, or find the message
that was cut and joined. The words stay hidden until the answer is in, and the page never says if it was right. The story goes on
either way. `/chupke/listen` has only these scenes, one after another. The clips are made once, with `python -m hear.bank make 150`
(at most 150 credits; a second run fills the gaps), so everybody judges the same ones. About one in six is a control with a known
answer. Somebody with four or more controls and under 75% of them right is left out. The texts are in `hear/words.yaml`. Claude wrote
them and only checked them by translating them back, so have native speakers read them.

### The wide test

In `probe/`. `python -m probe.run screen 4 650` reads 478 difficult texts four times: names, prices, formulas, mixed
languages, links, messy characters, broken tags, repeated words. 298 of them come from a public set by Sarvam, which is downloaded
with `python -m probe.run get` and is not in git because of its licence. Saaras writes down each clip, and two language models compare
that with the script. Both must see a problem. `confirm 30 30 650` then makes 30 new takes of the 30 worst texts, and only those say
how often a text fails. `chapter 650` reads a long text per language and compares the joins between requests with the sentence breaks
inside one. The last number is always the most credits this test may use in total. `recheck`, `second` and `compare` are explained in
`probe/run.py`. The results are at `/breaks`. **A mark is a suspicion until somebody has listened.**

### How to fix a word

`python -m probe.fixes 25` sends a failing sentence as it is, with a pronunciation dictionary, and spelled
another way, ten times each. On 27 December 2026 a Hindi sentence that starts with "Workshop" was right 0, 10 and 10 times, and
"₹10,450" in Kannada 0, 0 and 10 times (it says 10,400). Sarvam's page says dictionaries are only for v3 and v4 Flash, but the new model uses them.

### Read a page

In `book/`, `app/read.py`. `/read` takes a photo, a PDF or pasted text. Document AI finds the words, language detection
picks the voice, transliteration writes English words in the page's own script, Bulbul reads, Saaras listens, and Sarvam-105B helps
to mark what may be wrong. The page is sent to Sarvam. The limit is `CAP` in `book/page.py`, 60 credits in total.

### Repair a story

In `narrate/`, `app/narrate.py`. `/narrate` reads a long script in requests of at most 500 characters, checks each part, and
reads only the bad parts again. It looks for skipped words, an early stop, repeats, formatting read aloud, wrong words, long silences, a voice that
changes, and a whisper that fades. It tries the same text again, then one sentence per request, and keeps the best take. For a wrong name it asks
you how the name sounds. **It only has a mock voice so far** (`espeak-ng`, which must be installed), and that voice makes mistakes on purpose.
A wrong word that shares two thirds of its letters with the right one is not noticed, because transcribers vary spellings that much too.
The mock knows its own words, so catching every planted mistake shows that the parts work together, not how good the check is on the real model.
The limits for pitch, volume and silence come from 101 recorded parts of the real model, in `narrate/check.py`. `python -m narrate` runs all 11 languages offline.
Emotions other than a whisper, and sounds such as a laugh, are not checked.

### The words

The judged lines are in `chupke/lines.yaml` for the first eight scenes and in `chupke/tale/` for the others. The choices are in `chupke/play.py`. Hindi and English lines are the
original ones. The other nine languages were written by Claude, so have a native speaker read them. Gujarati, Odia and Malayalam borrow
Hindi voices, because the new model has none of their own.

### Free play

`/chupke/free` has the same scenes with your own words, a choice for every sentence, the microphone, and the voice,
speed and language settings. The microphone needs a Sarvam key and does not save recordings.

Mithu gets the voice that has been played least, so the findings cover all of them.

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

### What each Sarvam model does here

All in `chupke/brain.py`. None of these text models judge the voice.

| Model | Its job |
|---|---|
| Sarvam's latest TTS model | Mithu's voice, the one being tested |
| Saaras v4 | Writes down what Mithu really said, with word times |
| Language detection, transliteration | You can type `Meera, baayen darwaze se jao`, or use any of 11 languages. We spot Urdu by its letters |
| Mayura | Your words into the language of the scene |
| Sarvam Translate | The same for Urdu, and each goal and rule into any of 23 languages |
| Sarvam 105B | "Write it for me" turns an idea into a line that fits the scene. The settings offer eight other choices from Token Factory |
| Sarvam Prism and Clef | Stop a line that has the right words but the wrong message, such as "do **not** take the left door" |
| Bulbul v3 | Reads the goal aloud |
| Bulbul v4 Flash | Meera's short answers |
| EmbeddingGemma 2 | Finds tested lines by meaning on the insights page |
| GLM 5.3 Flash, with Gemma 4 as a backup | Answers questions about the insights, from the report only |

A line is stopped only when Prism and Clef both doubt it. On 37 lines we wrote and labelled ourselves, all with the right key words, they let
through 18 of 18 good ones and stopped 19 of 19 bad ones (`python -m chupke.meaning`). Goals are machine translated and nobody has checked them yet, so the English rule stays visible under each one.

### Who is to blame?

Each sentence is compared three ways: what the scene needs, what you asked for with tags, and what
the audio really sounds like. If you asked for the wrong thing, you are caught. If the voice did the wrong thing, it is
"Mithu slipped, not you": the try is free, and the identical request is sent five more times to see if the problem repeats.
If it does, the game changes one thing at a time (slower, a tag on every sentence, that part alone) to see what fixes it.
A missing whisper is only blamed on the voice when two separate judges agree. If the evidence is mixed, nobody is blamed.

### Questions with answers

`chupke/studies.py` compares lines that differ in one way, for example the same whisper with and
without a cry in front, on every voice. The findings page says what was found, how likely luck is, and what to do about it.
Luck is worked out per voice with an exact test, and the bar rises with the number of questions. Three questions about the
cry (tag order, a cry in the middle, asking again) were added after the first answers came in, and the fading whisper got two
more takes per voice. One chart shows which voices can hold a whisper through five sentences.

### Check it by ear

The findings page plays one sentence at a time without saying where it came from. The clips behind the
main findings come first, and the keys W, N, S and X answer. What people heard is then shown next to each finding.

### Pack for Sarvam

One zip with the findings, the clips (good and bad from the same voice where possible) and the exact
request with its request ID.

### The story from a link

`python -m chupke.share record CREDITS LANGUAGE...` records everything a player of the 16 scenes can hear, and
`python -m chupke.share build FOLDER` writes a plain website with a first page, the game and the dashboard, in all 11 languages. A line
without a recording is shown as text, the page says so, and it is never counted. Its outcome is what the story says for that choice. Record
again and build again to fill the gaps. Things to know:

- The first take is what a player hears first, good or bad. Only slips get more takes (up to two), for "send him again".
- One voice plays Mithu in each language: the first in the list, not the best.
- Every choice is recorded, the wrong ones too, so a player can hear what each one leads to.
- The code is always 4715, and the last scene offers four recorded directions instead of any mix.
- The listening scenes, the microphone and free play are not in it. What players answer stays in their browser and is not collected.
- Its clips are never counted in the findings.

### Free play from a link

`python -m chupke.demo record` makes the clips (about 5 credits), and `python -m chupke.demo build FOLDER`
writes a plain website: the full 3D game with recorded Sarvam answers, slips included, and the findings. It needs no key and no server
code. Try it with `python -m http.server -d FOLDER`.

### Two scores

*Your direction*: right style 40, message complete 30, few words 20, few tries 10. *The voice*: speech that
sounded as asked 60, key facts and words heard by Saaras 40.

### How it hears a whisper

`chupke/listen.py` takes five measurements (vocal-cord activity, how clean the pulse is,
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

### How it hears a laugh, cry, sigh or cough

`chupke/sounds.py` takes the word times from Saaras. Any other stretch of
sound is not a word. Two open recognisers taught by human listeners, [YAMNet](https://huggingface.co/zeropointnine/yamnet-onnx)
and [CED-small](https://huggingface.co/k2-fsa/sherpa-onnx-ced-small-audio-tagging-2024-04-19) (both Apache-2.0), say what it is. On voices
they were not tuned on, they were sure about 118 of 153 sounds and right on 111 of those. Cries and sighs are often confused, so the
ghost scene accepts either, while the findings keep the strict answer. The models (38 MB) are downloaded once, on first use.

### Voices

With a key in `.env`, the game uses Sarvam. "Practice voice" uses the voices built into a Mac, costs nothing and
works offline. It slips on purpose sometimes, and its results are never mixed with Sarvam's. `CHUPKE_MAX_CREDITS` stops the
game's spending (default 100). One turn costs roughly 0.1 to 0.3 credits.

Code: `chupke/levels.py` (scenes and judging), `chupke/listen.py` (whisper, normal or shout), `chupke/sounds.py` (laugh, cry, sigh, cough), `chupke/act.py` (your performance to cards), `chupke/engine.py` (turns, retests,
fixed test), `chupke/studies.py` (questions), `chupke/brain.py` (text models), `chupke/pack.py`, `chupke/share.py`, `chupke/demo.py`, `chupke/report.py` (findings), `app/static/chupke/` (the 3D game). Retrain with `python -m chupke.train MANIFEST.json`.

## Pages

| Page | What it is |
|---|---|
| `/` | Home: play, why the game exists, or the testing room |
| `/chupke` | The game, in 11 languages |
| `/chupke/free` | Free play: your own words, the microphone and every setting, in Hindi and English |
| `/chupke/findings` | What the game found |
| `/dashboard` | How the voice was tested: charts, clips and the 12 stress tests |
| `/chupke/listen` | Only the listening scenes |
| `/breaks` | What breaks: the wide test, 30 takes of the worst texts, and what people heard |
| `/read` | Read a page: a photo or PDF becomes a checked recording |
| `/narrate` | Repair a story, with a mock voice |
| `/tests` | Testing room: links to every tool |
| `/voice-tests`, `/lab`, `/arena` | Live voice tests, stress tests, blind arena |

## Live testing in the dashboard

At `/voice-tests`:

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
