from engine_cards import *

# 15-20 s TEST of the skit format (student asks, Byte answers), SWE Day 02 topic. Not scheduled.
SPEC = {
    "title": "DAY 02/30 · TCP + TLS", "tag": "SOFTWARE ENGINEER", "speed": 1.08, "music_seed": 3,
    "voices": {"student": "am_puck", "bot": "af_heart"}, "names": {"student": "YOU", "bot": "BYTE"},
    "hearts_from": 6,
    "cards": [
        {"id": "tcp", "type": "hops",
         "p": {"label": "STEP 1 · /tcp", "title": "TCP handshake",
               "nodes": [("SYN", "browser → server"), ("SYN-ACK", "server → browser"), ("ACK", "browser → server"), ("Connected", "port 443")],
               "seq": [(0, 0, 0), (0, 1.3, 1), (0, 2.3, 2), (0, 3.1, 3)], "badge": "1 round trip", "badge_beat": 1}},
        {"id": "tls", "type": "list",
         "p": {"label": "STEP 2 · /tls", "title": "TLS 1.3", "at": 1.0, "gap": 1.0,
               "rows": [("HELLO", "browser shares a key"), ("CERT", "server proves identity"), ("KEY", "same secret, both sides")]}},
    ],
    "beats": [
        {"who": "student", "shot": "wide", "vo": "Byte, why does my site take so long to load?", "brow": 1, "pad": .15},
        {"who": "bot", "shot": "bot", "vo": "Your browser shakes hands twice before it sends anything.", "pad": .1},
        {"who": "student", "shot": "student", "vo": "Twice?", "brow": 1.4, "pad": .1},
        {"who": "bot", "shot": "bot", "card": "tcp", "vo": "First TCP. SYN, SYN-ACK, ACK.", "tts": "First, T.C.P. S Y N. S Y N, ACK. ACK.", "pad": .1},
        {"who": "bot", "shot": "bot", "card": "tcp", "vo": "One round trip.", "pad": .1},
        {"who": "bot", "shot": "bot", "card": "tls", "vo": "Then TLS: hello, certificate, shared secret. One more trip.",
         "tts": "Then T.L.S. Hello. Certificate. Shared secret. One more trip.", "pad": .2},
        {"who": "student", "shot": "student", "vo": "So far away servers feel slow!", "brow": .8, "pad": .3},
    ],
}
