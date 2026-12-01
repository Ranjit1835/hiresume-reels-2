from engine_iso2 import *

HOME = (0, 0); RES = (0, -9); ROOT = (-14, -12); TLD = (-10, -16); AUTH = (-6, -20)
LAP = (-.1, -.4, 1.6); RESP = (0, -9, 3.2)
ROOTP = (-14, -12, 3); TLDP = (-10, -16, 3); AUTHP = (-6, -20, 3)

def world(d, cam, T, st):
    for (cx, cy), col in ((ROOT, PLUM), (TLD, AMBER), (AUTH, MINT)):
        platform(d, cam, cx - 1.8, cy - 1.8, 3.6, 3.6, accent=col)
    cable(d, cam, (0, -3), (0, -6.5), T)
    for (cx, cy) in (ROOT, TLD, AUTH):
        cable(d, cam, (RES[0] - 1.5, RES[1] - 1.5), (cx + 1.2, cy + 1.2), T, col=(150, 150, 230))
    for (cx, cy), col in ((ROOT, PLUM), (TLD, AMBER), (AUTH, MINT)):
        rack(d, cam, cx - .6, cy - .9, 0, col, 2.4, T)
    platform(d, cam, RES[0] - 2.5, RES[1] - 2.5, 5, 5, accent=INDIGO)
    rack(d, cam, RES[0] - 1.6, RES[1] - 1.2, 0, INDIGO, 2.8, T); rack(d, cam, RES[0] + .2, RES[1] - 1.2, 0, INDIGO, 2.8, T + 1)
    platform(d, cam, -3, -3, 6, 6, accent=CORAL)
    laptop(d, cam, -1, -1, 0, T, err=st.get("err", False))
    pawn(d, cam, -.1, 1.4, T)
