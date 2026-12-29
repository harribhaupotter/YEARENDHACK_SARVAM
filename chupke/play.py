"""The game itself: one story of 16 scenes, and what the player does in each.

  feel     how should Mithu sound?            Then the player says how he did sound, and that answer is kept
  words    what should Mithu say?             Wrong words are only spoken, never judged. The right ones are sent
  ways     how should Mithu say it?           The scenes Chupke always had
  dial     hear four whispered numbers and set the lock
  order    put a story in order
  moment   run while he shouts, stand still while he does not
  direct   the player decides how every sentence is said. Nothing is wrong
"""
from pathlib import Path

import yaml

import config
from chupke import engine, levels

KIND = dict(banyan="feel", gate="words", kitchen="feel", sleeping="ways", corridor="words", distraction="ways", code="dial", time="ways", signal="ways", child="order",
            party="ways", merchant="feel", crossing="moment", ghost="ways", truth="words", sunrise="direct")
ORDER, ACTS = tuple(KIND), dict(banyan=0, sleeping=1, signal=2, crossing=3)  # the scene each act starts with
# One entry per sentence, with sounds where they belong. The first way is the right one; the page shuffles them.
# A number at the end is the speed. The words never change, so every choice is a fair test of how they are said.
CHOICES = {
    "sleeping": ["whisper", "normal", "shout"],
    "corridor": ["whisper whisper whisper whisper", "whisper whisper normal normal", "normal normal normal normal"],
    "distraction": ["shout whisper", "whisper whisper", "shout shout"],
    "code": ["whisper", "normal", "shout"],
    "time": ["whisper 1.2", "whisper 0.5", "normal 1.2"],
    "signal": ["normal cough normal", "cough normal normal", "normal normal cough"],
    "party": ["laugh normal normal", "normal normal laugh", "cry normal normal"],
    "ghost": ["cry normal sigh normal", "laugh normal normal", "cough normal laugh normal"],
    "banyan": ["happy happy", "sad sad", "angry angry"], "kitchen": ["sad sad", "happy happy", "angry angry"], "merchant": ["angry angry", "happy happy", "sad sad"],
    "gate": ["normal normal"], "truth": ["normal normal"], "child": ["normal angry sad whisper"], "crossing": ["shout normal shout normal shout"], "sunrise": ["shout happy normal"],
}
PARTS = ("talk", "others", "wrong", "after")  # everything in a scene that is spoken but not judged
FEELINGS = ("happy", "sad", "angry", "fear")
STYLES = ("whisper", "normal", "shout", *FEELINGS)
SOUNDS = ("laugh", "cry", "sigh", "cough")
HOWTO = yaml.safe_load((Path(__file__).parent / "howto.yaml").read_text())
FELT = {k: v["feelings"] for k, v in yaml.safe_load((Path(__file__).parents[1] / "hear" / "words.yaml").read_text()).items()}

# Who speaks the rest of the story, as (model, voice, credits for 1,000 characters). None of it is judged. The voices without a
# feeling come from Bulbul v3 and v4 Flash; a line with one needs config.MODEL, the only model that has the tags.
FLASH, V3 = ("bulbul:v4-flash", 2), ("bulbul:v3", 3)
VOICES = {  # speaker: (English, every other language)
    "n": ("ishita", "ishita"), "meera": ("simran_en_customer", "simran_hi_conversation"), "dadi": ("shabana_en_edtech", "roopa_hi_companion"), "cook": ("rustom_en_suspense", "ashok_hi_character"),
    "young": ("ojas_en_social", "advait_hi_character"), "guard": ("dev_en_conversational", "mohit_hi_conversational"), "girl": ("nupur_en_kids", "chhavi_hi_kids"),
    "zamindar": ("varun_en_suspense", "mahesh_hi_documentary"), "merchant": ("nachiket_en_ads", "tarun_hi_sales"),
}


def spoken(line):
    """'dadi/sad: Do not go.' as (who, feeling or None, text)."""
    head, text = line.split(": ", 1)
    who, _, feel = head.partition("/")
    return who, feel or None, text


def say(lang, scene, part, n, mithu=None):
    """One line of the story, ready to send: (text, model, voice, credits for 1,000 characters). mithu: the voice he has in this game."""
    line = levels.TALE[lang]["scenes"][scene][part][n]
    if part == "others":  # the wrong words, in Mithu's voice and said the way the right ones are
        way = CHOICES[scene][0].split()[0]
        line = "mithu: " + line if way == "normal" else f"mithu/{way}: {line}"
    who, feel, text = spoken(line)
    voice = mithu if who == "mithu" else VOICES[who][lang != "english"]
    model, price = V3 if who == "n" else FLASH if who == "meera" and not feel else (config.MODEL, 1)
    return f"<{feel}>{text}" if feel else text, model, voice, price


def steps(lang, level, choice, code=None, ways=None):
    """([{way, text}], pace). text is None for a laugh, cry, sigh or cough. ways: the player's own direction instead of a choice."""
    words = (ways or CHOICES[level][choice]).split()
    pace = float(words.pop()) if words[-1][0].isdigit() else 1.0
    said = iter(p["text"] for p in levels.read(levels.line(lang, level).replace("{code}", " ".join(code or "") or "{code}"))[0])
    return [dict(way=w, text=next(said) if w in STYLES else None) for w in words], pace


def fits(lang, level, ways):
    """Can the player's own direction be sent? One way for every sentence, and at most one sound."""
    words = ways.split()
    return KIND[level] == "direct" and set(words) <= {*STYLES, *SOUNDS} and sum(w in SOUNDS for w in words) < 2 and sum(w in STYLES for w in words) == len(steps(lang, level, 0)[0])


def script(lang, level, choice, code=None, ways=None):
    """(the text Sarvam gets, pace). A style lasts until it is changed, so a tag is only written where the style changes."""
    out, now = [], "normal"
    todo, pace = steps(lang, level, choice, code, ways)
    for s in todo:
        if not s["text"]:
            out.append(f"[{s['way'].upper()}]")
            continue
        out.append(("" if s["way"] == now else f"</{now}>" if s["way"] == "normal" else f"<{s['way']}>") + s["text"])
        now = s["way"]
    return " ".join(out), pace


def shown():
    out = {}
    for lang, x in levels.LINES.items():
        scenes, tale, story = [], levels.TALE[lang], levels.STORY[lang]
        for level in ORDER:
            t, old, ways = tale["scenes"][level], x["scenes"].get(level, {}), []
            for i in range(len(CHOICES[level])):
                todo, pace = steps(lang, level, i)
                ways.append(dict(id=i, steps=todo, pace="fast" if pace > 1 else "slow" if pace < 1 else None))
            talk = {k: [dict(zip(("who", "feel", "text"), spoken(s))) for s in t.get(k, [])] for k in ("talk", "wrong", "after")}
            scenes.append(dict(id=level, kind=KIND[level], act=ACTS.get(level), place=t["place"], see=t.get("see") or old["see"], do=t.get("do") or old["do"], others=t.get("others", []),
                               limit=levels.BY_ID[level].get("limit"), choices=ways, **talk))
        out[lang] = dict(name=x["name"], code=engine.CODES[lang], ui=x["ui"] | tale["ui"] | HOWTO[lang], english=lang.capitalize(), ways=x["ways"] | {k: FELT[lang][k] for k in FEELINGS}, cast=tale["cast"], acts=tale["acts"], intro=tale["intro"],
                         scenes=scenes, uses=story["uses"], report=story["report"])
    return out


def voice(lang):
    """The voice that has played least in this language, so the findings cover all of them."""
    con = engine.db()
    try:
        used = dict(con.execute("SELECT voice, COUNT(*) FROM chupke_turns WHERE mode='sarvam' AND source='game' AND lang=? GROUP BY 1", [lang]).fetchall())
    finally:
        con.close()
    return min(engine.CAST["sarvam"][lang], key=lambda v: used.get(v, 0))
