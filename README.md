# Chupke

**A stealth game that tests AI voices.** A parrot speaks for you, and the guards react to how he *really* sounded.

### ▶ [Play the game](https://chupke-tts-fuzz.vercel.app) · 🎬 [Watch the demo video](https://x.com/harribhaupotter/status/2137951911542481024) · 📊 [See how the voice was tested](https://chupke-tts-fuzz.vercel.app/dashboard.html)

The game and the dashboard work in your browser, on a computer or a phone. No sign-up, no API key.

![A guard sleeps between two doors in a lamp-lit haveli. Meera crouches at one door, and the thief, with a parrot on his shoulder, at the other](docs/images/home.jpg)

## What is it?

An AI voice can say every word correctly and still get it wrong: a whisper that comes out loud, a laugh that never comes, a wrong digit
in a code. A transcript misses most of these mistakes. **Chupke** (Hindi for "quietly") turns finding them into a game.

You are a thief in a haveli at night, stealing back your village's land papers. If you speak, the guards wake up, so Mithu the parrot
speaks for you, with a Sarvam AI voice. If a whisper comes out loud, the guards hear it. The game then tells you whether the
mistake was yours or the voice's.

- **16 scenes in 11 languages:** Hindi, English, Bengali, Gujarati, Kannada, Malayalam, Marathi, Odia, Punjabi, Tamil and Telugu
- **Every choice leads somewhere,** the wrong ones too
- **A dashboard** with charts and clips from 3,435 test recordings

## Try it in two minutes

1. Open the [game](https://chupke-tts-fuzz.vercel.app), turn your sound on and press **Play the story**.
2. Pick a language and read what the scene needs.
3. Choose what Mithu says, or how he says it. Then listen, and watch the guards.
4. Short of time? Once the story starts, the numbers at the top jump to any scene. **4** (two doors), **6** (the tea-drinking guard) and **14** (the ghost) are good ones.
5. Open the [dashboard](https://chupke-tts-fuzz.vercel.app/dashboard.html) to see where the voice breaks.

| Choose how Mithu says it | See what the tests found |
|---|---|
| ![Scene 4: whisper, full voice or shout?](docs/images/choice.jpg) | ![The dashboard: 3,435 clips, 11 languages, 478 difficult texts, 12 stress tests](docs/images/dashboard.jpg) |

## How it works

1. **You choose** what Mithu says, or how he says it.
2. **Sarvam's voice speaks** the line.
3. **The game listens:** were the words right, and was it really a whisper?
4. **The guards react** to what they heard.

On the live site, steps 2 and 3 were done in advance: you hear saved Sarvam recordings, slips included. On your computer with a key,
they happen as you play.

## What we found

**A cry or a laugh just before a whisper stops the whisper.** The words are still right, so a transcript does not show the problem.

| What we sent | Really whispered |
|---|---|
| `<whisper>Leave this place. This house is mine.` | 27 of 27 |
| `[LAUGH] <whisper>Leave this place. This house is mine.` | 4 of 27 |
| `[CRY] <whisper>Leave this place. This house is mine.` | 0 of 29 |

The fix for now: send the sound and the whisper as two requests.

**Long whispers fade.** Shouts and codes are almost perfect.

| What we asked for | Came out right |
|---|---|
| A shout | 55 of 55 |
| A four-digit code | 55 of 55 |
| A laugh | 52 of 52 |
| One whispered sentence | 185 of 205 |
| Four whispered sentences | 31 of 49 |

**How we checked.** We tested with native speakers for the languages where we could get hold of them. For most languages, software
compared what we asked for with what a transcriber heard, and sound analysis checked for whispers, shouts and laughs. Clips that were
too close to call are left out.

## Run it on your computer

You need [uv](https://docs.astral.sh/uv/getting-started/installation/), which also gets the right Python for you.

**Mac or Linux**

```bash
git clone https://github.com/harribhaupotter/YEARENDHACK_SARVAM.git
cd YEARENDHACK_SARVAM
./run.sh
```

**Windows**

```powershell
git clone https://github.com/harribhaupotter/YEARENDHACK_SARVAM.git
cd YEARENDHACK_SARVAM
copy .env.example .env
uv run --python ">=3.11,<3.15" --with-requirements requirements.txt python -m uvicorn app.main:app --port 8001
```

Then open **http://127.0.0.1:8001**. The first start takes about a minute.

### Without an API key

You can open every page, use free play (`/chupke/free`) with a practice voice, and run the command-line tests with a fake voice. For the
full story with real voices, use the [live site](https://chupke-tts-fuzz.vercel.app).

### With an API key

Open `.env`, fill in these two lines and start again:

```bash
SARVAM_API_KEY=your_key        # from https://dashboard.sarvam.ai
TTS_MODEL=your_model_id        # the Sarvam text-to-speech model you want to test
```

Now every line is spoken live, and you can test your own words.

> **This spends real credits.** The limits are in `.env`. The site has no login, so never put it on the internet with your key.

## Test a voice yourself

| Open this page | To do this |
|---|---|
| `/chupke` | Play the story with live voices |
| `/chupke/free` | Type or say your own line and see how the voice handles it |
| `/tests` | Find every testing tool: 12 stress tests, difficult texts, and blind voice comparisons |
| `/chupke/listen` | Judge clips by ear |
| `/read` | Turn a photo, PDF or text into a checked recording |
| `/dashboard` | See charts of the tests saved on your computer |

Prefer the command line? In the project folder:

```bash
source .venv-game/bin/activate             # made by ./run.sh (use .venv if you have your own)
python -m runner run --takes 3             # a free run with a fake voice
python -m runner run --live --max-credits 5 --prompt fin-otp-enhi   # a real run, at most 5 credits
python -m pytest -q                        # check that the code works
```

## More

<details>
<summary><b>Make your own recorded website</b></summary>

```bash
python -m chupke.share record 50 hindi english   # records only what is missing, at most 50 credits in total
python -m chupke.share build data/site           # writes a plain website, about 77 MB with all 11 languages
python -m http.server -d data/site 8080          # try it at http://127.0.0.1:8080
```

All 11 languages took roughly 400 credits. The folder works on any static host and contains no key. Install `ffmpeg` first to make it much smaller.

</details>

<details>
<summary><b>What is in each folder</b></summary>

| Folder | What is inside |
|---|---|
| `chupke/` | The game: story, scenes and judging |
| `app/` | The website and the 3D game |
| `lab/` | The 12 stress tests and the voice comparison |
| `probe/` | The test of difficult texts |
| `hear/` | The listening scenes |
| `book/`, `narrate/` | The page reader, and repair for long scripts |
| `runner/`, `evaluator/` | Command-line tests and scoring |
| `suites/`, `cases/` | The test texts |
| `tests/` | Checks that the code works |
| `trailer/` | The code that films the trailer |

</details>

The [full details](docs/README.md) cover every test, all the results, and the limits of the judging.

*Built for the Beta Testers track of the Sarvam Year-End Hackathon.*
