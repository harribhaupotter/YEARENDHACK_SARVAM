"""Faryaad, "the plea": a farmer brings a moneylender before the king.

Each scene has one saying that fits and two that do not. The player reads what the words literally say and has to work
out what they mean. Whatever is chosen is spoken by the model, so every choice, right or wrong, is a test.
"""
MOODS = {
    "plain": dict(label="Plainly", tag=""), "sad": dict(label="With sorrow", tag="<sad>"), "angry": dict(label="With anger", tag="<angry>"),
    "fear": dict(label="In fear", tag="<fear>"), "whisper": dict(label="In a whisper", tag="<whisper>"), "shout": dict(label="Shouting", tag="<shout>"),
    "happy": dict(label="With joy", tag="<happy>"),
}
INTRO = [
    dict(who="", text="Raghu borrowed ten sacks of grain from Dhanraj, the moneylender. He cannot read, so he pressed his thumb where he was told."),
    dict(who="", text="A year later Dhanraj owned his field. Tonight the king hears pleas, and Raghu has walked two days to be here."),
    dict(who="King", text="You say you have no papers and no witness. Then all you have is your voice. Speak well, Raghu."),
]
SCENES = [
    dict(id="field", title="The field", meaning="might", others=["excuse", "reap"], moods=["plain", "sad", "angry"],
         lines=[dict(who="King", text="You owed ten sacks of grain. How does Dhanraj come to hold a whole field?"),
                dict(who="Raghu", text="He came with six men and six sticks. The village watched, and nobody dared to stop him.")],
         ask="Tell the king how things work in your village.",
         right="So in your village the stick is the law. Go on.", wrong="A fine saying, but it does not tell me how he took your field."),
    dict(id="flood", title="The flood", meaning="salt", others=["guilty", "excuse"], moods=["sad", "whisper", "angry"],
         lines=[dict(who="King", text="The river flooded that same month. Surely he gave you time?"),
                dict(who="Raghu", text="We lost the crop and the house. The next morning he came to say the interest had doubled.")],
         ask="Tell the king what that felt like.",
         right="You were already hurt, and he hurt you again. I understand.", wrong="I do not see what that has to do with the flood."),
    dict(id="ledger", title="The ledger", meaning="excuse", others=["salt", "reap"], moods=["plain", "angry", "happy"],
         lines=[dict(who="King", text="Dhanraj, the sums in your ledger do not add up."),
                dict(who="Dhanraj", text="The ink was bad, Majesty! The lamp was dim! And this pen, this pen has never been able to count!")],
         ask="Answer Dhanraj.",
         right="Ha! So it is the pen's fault. The whole court sees it now.", wrong="Is that about the ledger? I had hoped for a better answer."),
    dict(id="page", title="Page nine", meaning="guilty", others=["might", "salt"], moods=["whisper", "plain", "shout"],
         lines=[dict(who="King", text="One page in this book was changed. I have not said which page, or by whom."),
                dict(who="Dhanraj", text="I never touched page nine!")],
         ask="Point out what just happened.",
         right="Nobody had mentioned page nine. Dhanraj, you have answered for yourself.", wrong="Listen again, Raghu. He just told us something."),
    dict(id="verdict", title="The verdict", meaning="reap", others=["excuse", "guilty"], moods=["plain", "sad", "shout"],
         lines=[dict(who="King", text="The field goes back to Raghu, and Dhanraj will pay him double what he took."),
                dict(who="Dhanraj", text="Mercy, Majesty! What did I do to deserve this?")],
         ask="You have the last word.",
         right="Let it be written exactly so. This court is closed.", wrong="That is not quite the last word this deserves, but the judgment stands."),
]
BY_ID = {s["id"]: s for s in SCENES}
