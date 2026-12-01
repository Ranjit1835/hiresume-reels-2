from engine_iso import *

HOME = (0, 0); RES = (0, -9); ROOT = (-14, -12); TLD = (-10, -16); AUTH = (-6, -20)

def world(d, cam, T, st):
    # far to near (painter's order): top tier, resolver, home
    for (cx, cy), col in ((ROOT, PURPLE), (TLD, ORANGE), (AUTH, (40, 160, 110))):
        island(d, cam, cx - 1.8, cy - 1.8, 3.6, 3.6)
        rack(d, cam, cx - .6, cy - .9, 0, col, 2.4, T)
    island(d, cam, RES[0] - 2.5, RES[1] - 2.5, 5, 5)
    plank(d, cam, 0, -3, 0, -6.5)
    rack(d, cam, RES[0] - 1.6, RES[1] - 1.2, 0, BLUE, 2.8, T); rack(d, cam, RES[0] + .2, RES[1] - 1.2, 0, BLUE, 2.8, T + 1)
    island(d, cam, -3, -3, 6, 6)
    laptop(d, cam, -1, -1, 0, err=st.get("err", False))
    pawn(d, cam, -.1, 1.3)

LAP = (-.1, -.4, 1.6); RESP = (0, -9, 3.2)
OVER = (-6, -12, 0)

SPEC = {
    "title": "Day 01/30 · How DNS works", "tag": "Software Engineer",
    "chapters": ["Cache", "Resolver", "Root", "TLD", "Answer"],
    "voice": "am_michael", "speed": 1.05, "music_seed": 6, "world": world,
    "beats": [
        {"vo": "You type google.com and a page loads in under a second. But your computer has no idea where google.com is.",
         "tts": "You type google dot com, and a page loads in under a second. But your computer has no idea where google dot com is.",
         "cam": (0, 0, 0, 1.3),
         "chips": [{"xy": (540, 330), "text": "DAY 01 / 30", "at": 0, "size": 30},
                   {"world": (-.1, -.4, 3.4), "text": "HOW DNS WORKS ?", "at": .4, "size": 46}]},
        {"vo": "Computers don't find each other by name. They need an IP address, a number like 142.250 dot something.",
         "tts": "Computers don't find each other by name. They need an I.P. address. A number, like one forty two, two fifty, dot something.",
         "cam": (0, 0, 0, 1.3),
         "chips": [{"world": (-.1, -.4, 3.2), "text": "google.com ?", "at": .1},
                   {"world": (-.1, -.4, 4.4), "text": "NEEDS AN IP ADDRESS", "style": "red", "at": 1.6}]},
        {"vo": "Step one. Your laptop checks its own cache. Visited recently? Done. If not, it has to ask.",
         "cam": (0, 0, 0, 1.45), "chapter": 0,
         "chips": [{"world": (-.1, -.4, 3.4), "text": "CACHE CHECK", "at": .2},
                   {"world": (-.1, -.4, 4.6), "text": "NOT FOUND", "style": "red", "at": 1.9}],
         "marks": [{"world": (1.2, -.6, 2.2), "ok": False, "at": 1.9}]},
        {"vo": "It asks a DNS resolver, usually run by your internet provider, or a public one like 8.8.8.8.",
         "tts": "It asks a D.N.S. resolver. Usually run by your internet provider, or a public one, like eight dot eight dot eight dot eight.",
         "cam": (0, -4.5, 0, .95), "chapter": 1,
         "packet": {"path": [LAP, RESP], "at": .3, "dur": 1.3, "label": "google.com ?"},
         "chips": [{"world": (0, -9, 4.6), "text": "DNS RESOLVER", "at": 1.5}]},
        {"vo": "The resolver asks a root server: who handles dot com? The root points it to the dot com servers.",
         "cam": (-7, -10.5, 0, .8), "chapter": 2,
         "packet": {"path": [RESP, (-14, -12, 3)], "at": .2, "dur": 1.4, "label": "who has .com ?", "arc": 4},
         "chips": [{"world": (-14, -12, 4.4), "text": "ROOT SERVER", "at": 1.4},
                   {"world": (-14, -12, 5.7), "text": "ASK .COM SERVERS", "style": "green", "at": 2.8}]},
        {"vo": "The dot com server says: ask Google's own name servers.",
         "cam": (-6, -13, 0, .8), "chapter": 3,
         "packet": {"path": [RESP, (-10, -16, 3)], "at": .1, "dur": 1.2, "label": "google.com ?", "arc": 4},
         "chips": [{"world": (-10, -16, 4.4), "text": ".COM TLD", "at": 1.2},
                   {"world": (-10, -16, 5.7), "text": "ASK GOOGLE'S NS", "style": "green", "at": 2.0}]},
        {"vo": "And Google's name server finally answers with the IP address.",
         "cam": (-3.5, -14, 0, .8), "chapter": 4,
         "packet": {"path": [(-6, -20, 3), RESP], "at": .5, "dur": 1.4, "label": "142.250.x.x", "style": "green", "arc": 4},
         "chips": [{"world": (-6, -20, 4.4), "text": "GOOGLE NAME SERVER", "at": .1}]},
        {"vo": "The resolver caches it, hands it back, and your browser connects. All in milliseconds.",
         "cam": (0, -4.5, 0, .95), "chapter": 4,
         "packet": {"path": [RESP, LAP], "at": .2, "dur": 1.2, "label": "142.250.x.x", "style": "green"},
         "chips": [{"world": (0, -9, 4.6), "text": "CACHED", "style": "green", "at": .2}],
         "marks": [{"world": (1.3, -.5, 2.4), "ok": True, "at": 1.5}]},
        {"vo": "Try it yourself. dig google.com gives you the IP. Add plus trace to watch every hop.",
         "tts": "Try it yourself. dig google dot com, gives you the I.P. Add, plus trace, to watch every hop.",
         "mode": "board", "chapter": 4, "pad": 1.0,
         "flow": [("CACHE", "laptop"), ("RESOLVER", "ISP"), ("ROOT", "."), ("TLD", ".com"), ("NS", "google")], "flow_active": 4,
         "windows": [{"box": (60, 470, 1020, 1060), "title": "TERMINAL", "dark": True, "speed": 34, "start": .2,
                      "lines": [("$ dig google.com +short", YELLOW), ("142.250.183.14", (110, 230, 150)), "",
                                ("$ dig google.com +trace", YELLOW), ".           -> root servers", "com.        -> gtld servers",
                                "google.com. -> ns1.google.com", ("google.com. -> 142.250.183.14", (110, 230, 150))]}]},
        {"vo": "Interview trick question. You changed your DNS record. Why do some users still see the old site for hours?",
         "tts": "Interview trick question. You changed your D.N.S. record. Why do some users still see the old site, for hours?",
         "mode": "board", "chapter": 4, "big": ["You changed", "the record.", "Why the old site?"], "big_size": 96,
         "chips": [{"xy": (540, 420), "text": "INTERVIEW TRICK QUESTION", "style": "yellow", "at": 0}]},
        {"vo": "Because of TTL, time to live. Resolvers keep the cached answer until its TTL runs out.",
         "tts": "Because of T.T.L. Time to live. Resolvers keep the cached answer, until its T.T.L. runs out.",
         "mode": "board", "chapter": 4, "big": ["TTL."], "big_size": 220,
         "chips": [{"xy": (540, 420), "text": "INTERVIEW TRICK QUESTION", "style": "yellow", "at": 0},
                   {"xy": (540, 1010), "text": "TIME TO LIVE", "at": .6},
                   {"xy": (540, 1130), "text": "CACHE EXPIRES -> NEW IP", "style": "green", "at": 1.8}]},
        {"vo": "Tomorrow, day two: what happens after you get the IP. TCP and HTTPS. Follow so you don't miss it.",
         "tts": "Tomorrow, day two. What happens after you get the I.P. T.C.P. and H.T.T.P.S. Follow, so you don't miss it.",
         "cam": (OVER[0], OVER[1], 0, .55), "chapter": 4, "pad": .8,
         "chips": [{"xy": (540, 400), "text": "NEXT: DAY 02 · TCP + HTTPS", "at": .2, "size": 36},
                   {"xy": (540, 1420), "text": "FOLLOW FOR DAY 2", "style": "green", "at": 1.2, "size": 40}]},
    ],
}
