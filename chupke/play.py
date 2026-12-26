"""The game itself: three ways to say each line. The player taps one and Mithu flies."""
from chupke import engine, levels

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
}
STYLES = ("whisper", "normal", "shout")


def steps(lang, level, choice, code=None):
    """([{way, text}], pace). text is None for a laugh, cry, sigh or cough."""
    words = CHOICES[level][choice].split()
    pace = float(words.pop()) if words[-1][0].isdigit() else 1.0
    line = levels.LINES[lang]["scenes"][level]["line"].replace("{code}", " ".join(code or "") or "{code}")
    said = iter(p["text"] for p in levels.read(line)[0])
    return [dict(way=w, text=next(said) if w in STYLES else None) for w in words], pace


def script(lang, level, choice, code=None):
    """(the text Sarvam gets, pace). A style lasts until it is changed, so a tag is only written where the style changes."""
    out, now = [], "normal"
    todo, pace = steps(lang, level, choice, code)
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
        scenes = []
        for level in levels.LEVELS:
            scene, ways, tale = x["scenes"][level["id"]], [], levels.STORY[lang]
            for i in range(len(CHOICES[level["id"]])):
                todo, pace = steps(lang, level["id"], i)
                ways.append(dict(id=i, steps=todo, pace="fast" if pace > 1 else "slow" if pace < 1 else None))
            scenes.append(dict(id=level["id"], story=tale["beats"][level["id"]], see=scene["see"], do=scene["do"], limit=level.get("limit"), choices=ways))
        out[lang] = dict(name=x["name"], code=engine.CODES[lang], ui=x["ui"], ways=x["ways"], scenes=scenes, **{k: tale[k] for k in ("intro", "ending", "uses", "report")})
    return out


def voice(lang):
    """The voice that has played least in this language, so the findings cover all of them."""
    con = engine.db()
    try:
        used = dict(con.execute("SELECT voice, COUNT(*) FROM chupke_turns WHERE mode='sarvam' AND source='game' AND lang=? GROUP BY 1", [lang]).fetchall())
    finally:
        con.close()
    return min(engine.CAST["sarvam"][lang], key=lambda v: used.get(v, 0))
