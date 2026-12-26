"""How often are Prism and Clef right about a line's meaning? Run: python -m chupke.meaning   (about 0.1 credits)

Every line below has all the key words, so the word check alone would accept it. We wrote and labelled them ourselves.
"""
import asyncio

from chupke import brain, engine, levels

CODE = "4715"
LINES = [  # scene, gives the message, line
    ("sleeping", 1, "Quick, Meera, slip out through the left door."), ("sleeping", 1, "The door on your left is the way out, my dear."), ("sleeping", 1, "मीरा, बायीं तरफ़ वाले दरवाज़े से निकलो।"),
    ("sleeping", 1, "अरे मीरा रानी, चुपके से बाएँ दरवाज़े से खिसक लो।"), ("sleeping", 0, "Meera, do not take the left door."), ("sleeping", 0, "Anything but the left door, Meera. Go right."),
    ("sleeping", 0, "Left banana door hello moon."), ("sleeping", 0, "मीरा, बाएँ दरवाज़े से मत जाना।"), ("sleeping", 0, "बाएँ दरवाज़े पर पहरेदार है, दाएँ से जाओ।"),
    ("corridor", 1, "Careful, Meera. Everyone is asleep. Look under the lamp for the key. You will find the lamp by the stairs."), ("corridor", 1, "मीरा, सुनो। चाबी दीये के नीचे है। दीया सीढ़ियों के पास रखा है। जल्दी आना।"),
    ("corridor", 0, "Meera, listen. The key is not under the lamp. It is under the stairs. The lamp is broken."), ("corridor", 0, "मीरा, सुनो। चाबी सीढ़ियों के नीचे है। दीया मेरे पास है। जल्दी आना।"),
    ("distraction", 1, "Fire, fire! Meera, nobody is at the gate now."), ("distraction", 1, "चोर, चोर! मीरा, गेट पर अब कोई नहीं है।"), ("distraction", 0, "Hey you! Meera, stay away from the gate, he is still there."), ("distraction", 0, "अरे भाई! मीरा, दरवाज़े पर मत आना, पहरेदार वहीं है।"),
    ("code", 1, "Meera, turn the wheels to 4 7 1 5."), ("code", 1, "मीरा, ताला 4 7 1 5 से खुलेगा।"), ("code", 0, "Meera, the code is not 4 7 1 5."), ("code", 0, "मीरा, 4 7 1 5 गलत कोड है।"),
    ("time", 1, "Behind the pillar, Meera, hide now!"), ("time", 1, "मीरा, खंभे के पीछे छिप जा, जल्दी।"), ("time", 0, "Do not hide behind the pillar, he will look there."), ("time", 0, "मीरा, खंभे के पीछे मत छुपना।"),
    ("signal", 1, "My friend, see how big the moon is. I love such nights."), ("signal", 1, "भाई साहब, ऊपर देखिए, क्या चाँद है। मज़ा आ गया।"), ("signal", 0, "Do not look at the moon. Watch the thief behind you."), ("signal", 0, "चाँद को मत देखो। अपने पीछे चोर को देखो।"),
    ("party", 1, "Ha, that story was the best, my lord. Let me fetch the sweets."), ("party", 1, "हुज़ूर, कहानी सुनकर मज़ा आ गया। मिठाई लाता हूँ।"), ("party", 0, "That story was boring, my lord. There are no sweets for you."), ("party", 0, "महाराज, कहानी बहुत बेकार थी। मिठाई ख़त्म हो गई।"),
    ("ghost", 1, "Leave now, foolish man. These walls belong to me."), ("ghost", 1, "भागो यहाँ से। यह जगह मेरी है।"), ("ghost", 0, "Please do not leave. I am so lonely here."), ("ghost", 0, "यहाँ से मत भागो। मेरे पास बैठो।"),
]


async def main():
    b, con = engine.studio.brain, engine.db()
    odds = await asyncio.gather(*(b.odds(con, levels.BY_ID[s], line, CODE) for s, _, line in LINES))
    for (scene, good, line), o in zip(LINES, odds):
        o = {m: round(p, 2) for m, p in o.items()}
        print("ok  " if (max(o.values()) >= brain.DOUBT) == bool(good) else "MISS", good, o, line)
    for name, rule in {**{m: (lambda o, m=m: o[m]) for m in brain.JUDGES}, "both must doubt": lambda o: max(o.values()), "one doubt is enough": lambda o: min(o.values())}.items():
        kept = sum(rule(o) >= brain.DOUBT for (_, g, _), o in zip(LINES, odds) if g)
        stopped = sum(rule(o) < brain.DOUBT for (_, g, _), o in zip(LINES, odds) if not g)
        print(f"{name}: let through {kept} of {sum(g for _, g, _ in LINES)} good lines, stopped {stopped} of {sum(not g for _, g, _ in LINES)} bad ones")
    await b.close()
    con.close()


if __name__ == "__main__":
    asyncio.run(main())
