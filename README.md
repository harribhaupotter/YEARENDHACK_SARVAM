# Chupke (TTS-FUZZ)

**A stealth game where an AI voice speaks for you, and the guards react to how it really sounded.**

![The title screen: a guard sleeps in a lamp-lit haveli while the thief, with a parrot on his shoulder, and Meera wait on either side](docs/images/home.jpg)

*Chupke* means "quietly" in Hindi. TTS-FUZZ is what it does: it pushes a text-to-speech (TTS) voice until something breaks,
then records what went wrong.

## What is it about?

An AI voice can say every word correctly and still get it wrong: a whisper that comes out loud, a missing laugh, or a wrong digit
in a code. Chupke turns finding those mistakes into a game.

You are a thief in a haveli at night. A zamindar has taken the village's land papers, and you have until sunrise to bring
them back. You must stay hidden, so Mithu, a talking parrot, carries your messages to your partner Meera.

Mithu speaks with a Sarvam AI voice, and the guards react to **how he really said it**. If you asked for a whisper and the voice
shouted, that is a slip by the voice, not by you. The game tells you so and keeps the clip as evidence.

## The finding to hear first

**A cry or a laugh before a whisper stops the whisper.** Same voice, same words, one tag added:

| Request | Whispered |
|---|---|
| `<whisper>Leave this place. This house is mine.` | 27 of 27 |
| `[CRY] <whisper>Leave this place. This house is mine.` | 0 of 29 |
| `[LAUGH] <whisper>Leave this place. This house is mine.` | 4 of 27 |

The words were still right, so a transcript does not show the problem. The cry did this on all 10 Hindi and English voices we tried,
and writing the whisper tag first did not help (0 of 28). **Until it is fixed, send the sound and the whisper as two requests.**

This is from 370 clips made on 28 December 2026. We planned 390, and our credit limit stopped the last 20. Software judged the clips.
Nobody has checked them by ear yet, but a second, simpler measurement agreed (`python -m chupke.pulse`). Clips that were too close to call are left out.

## What you can do

- **Play the story:** 16 scenes in 11 languages, with whispers, shouts, laughs, cries, codes and feelings.
- **See the findings:** what the voice did well, where it slipped, and the clips to prove it.
- **Share it:** turn the whole story into a website that needs no key and cannot spend your credits.
- **Run stress tests:** 12 tests for things like long scripts, slow playback and emotion.
- **Compare voices:** a blind arena, where you vote without knowing which model is speaking.
- **Read a page aloud:** turn a photo, PDF or pasted text into a recording that is checked for mistakes.

**Languages:** Hindi, English, Bengali, Gujarati, Kannada, Malayalam, Marathi, Odia, Punjabi, Tamil and Telugu.

## Quick start

You need [uv](https://docs.astral.sh/uv/) and a [Sarvam AI](https://www.sarvam.ai/) API key.

1. Create your settings file:

   ```bash
   cp .env.example .env
   ```

2. Open `.env` and fill in these two lines:

   ```bash
   SARVAM_API_KEY=your_key
   TTS_MODEL=your_model_id
   ```

   `TTS_MODEL` is the ID of the Sarvam voice model you want to test.

3. Start the site. The first start also installs what it needs.

   ```bash
   ./run.sh
   ```

4. Open http://127.0.0.1:8001/chupke and play.

> **Good to know:** playing with a Sarvam voice spends real credits. The limits are in `.env`. The site has no login, so do not
> put it on the public internet with your key.

## Put it online without a key

The live game spends your credits, so do not put it on the internet. Share the recorded version instead. It is the same 3D game with
real Sarvam clips, slips included.

```bash
source .venv/bin/activate                              # or .venv-game
python -m chupke.share record 50 hindi english         # makes only the missing clips, at most 50 credits in total
python -m chupke.share build data/site                 # writes a plain website, about 77 MB
python -m http.server -d data/site 8080                # try it at http://127.0.0.1:8080
```

Recording all 11 languages took roughly 400 credits, wrong choices included. The folder works on any static host. `ffmpeg` makes it much smaller, but is optional.

![The first scene, under the banyan tree](docs/images/village.jpg)

## Pages

| Page | What it is |
|---|---|
| `/` | Home |
| `/chupke` | The game |
| `/chupke/free` | Free play, with your own words or your microphone |
| `/chupke/findings` | What the game found |
| `/dashboard` | How the voice was tested: charts, clips and the 12 stress tests. It spends nothing |
| `/chupke/listen` | Listening scenes, where you judge the voice by ear |
| `/breaks` | Difficult texts that may break the voice |
| `/read` | Read a page aloud |
| `/narrate` | Repair a story: finds and rereads only the parts of a long script that went wrong (mock voice for now) |
| `/tests` | Links to every testing tool |

## How it works

1. **You choose** what Mithu says or how he says it.
2. **Sarvam's voice speaks** the line.
3. **The game listens.** Speech recognition checks the words, and sound analysis checks for whispers, shouts, laughs and coughs.
4. **The story reacts.** If the voice slipped, you can send Mithu again for free.
5. **The result is saved** and added to the findings.

No tool here can reliably tell a happy voice from a sad one, so for feelings the game asks you what you heard.

## What we found so far

We had Sarvam's new voice model say the scenes' lines 440 times across the 11 languages, on 26 December 2026.

| We asked for | It came out right |
|---|---|
| A shout | 55 of 55 |
| A four-digit code | 55 of 55 |
| A laugh | 52 of 52 |
| One whispered sentence | 185 of 205 |
| Four whispered sentences | 31 of 49 |

Here the main weakness is that **long whispers fade** back into a normal voice.

These results were judged by software and nobody has checked the clips by ear yet. Clips that could not be judged are left out.

## Test from the command line

Test runs use a fake voice and cost nothing unless you add `--live`.

```bash
source .venv/bin/activate                  # or .venv-game, if ./run.sh created that one
python -m runner run --dry-run             # show the plan and the cost
python -m runner run --takes 3             # free run with the fake voice
python -m runner run --live --max-credits 5 --prompt fin-otp-enhi   # real run, at most 5 credits
python -m narrate                          # plant mistakes in 11 languages and count the repairs, offline
python -m pytest -q                        # check the code
```

## Project folders

| Folder | What is inside |
|---|---|
| `chupke/` | The game: story, scenes and judging |
| `hear/` | The listening scenes |
| `app/` | The website and the 3D game |
| `lab/` | The 12 stress tests and the arena |
| `probe/` | The wide test of difficult texts |
| `book/` | The page reader |
| `narrate/` | Check and repair for long scripts |
| `runner/`, `evaluator/` | Command-line tests and scoring |
| `suites/`, `cases/` | The test texts |

## Learn more

The [full details](docs/README.md) cover every test, all the results, how the judging works and its limits.
