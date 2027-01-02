"""Icons as character grids. Each letter is a palette colour; '.' is off."""

PALETTE = {
    "W": (255, 255, 255), "G": (110, 120, 135), "B": (40, 120, 255), "Y": (255, 190, 0),
    "R": (230, 20, 20), "O": (255, 100, 0), "P": (200, 60, 180), "K": (0, 0, 0),
    "C": (0, 200, 220), "N": (0, 210, 70),
}

ICONS = {
    # Clothing, 14x14
    "coat": """
.....RRRR.....
....RRWWRR....
..RRRRYYRRRR..
.RRRRRYYRRRRR.
.RRRRRYYRRRRR.
RRRRRRYYRRRRRR
RRR.RRYYRR.RRR
RRR.RRYYRR.RRR
RRR.RRYYRR.RRR
WWW.RRYYRR.WWW
....RRYYRR....
....RRYYRR....
....RRYYRR....
....RRYYRR....""",
    "jumper": """
.....N..N.....
....NNNNNN....
..NNNNNNNNNN..
.NNNNNNNNNNNN.
.NNWNWNWNWNNN.
NNNNWNWNWNNNNN
NNN.NNNNNN.NNN
NNN.NNNNNN.NNN
NNN.NNNNNN.NNN
NNN.NNNNNN.NNN
WWW.NNNNNN.WWW
....NNNNNN....
....NNNNNN....
....WWWWWW....""",
    "tshirt": """
..............
...CC....CC...
..CCCCCCCCCC..
.CCCCCCCCCCCC.
CCCCCCCCCCCCCC
CCCCCCCCCCCCCC
.CC.CCCCCC.CC.
....CCCCCC....
....CCCCCC....
....CCCCCC....
....CCCCCC....
....CCCCCC....
....CCCCCC....
..............""",
    "hat": """
......WW......
.....WWWW.....
......WW......
....PPPPPP....
...PPPPPPPP...
..PPPPPPPPPP..
..PWPWPWPWPP..
..PPWPWPWPWP..
..PPPPPPPPPP..
.WWWWWWWWWWWW.
.WWWWWWWWWWWW.
.WWWWWWWWWWWW.
..............
..............""",
    "umbrella": """
......W.......
....BBBBBB....
..BBBBBBBBBB..
.BBBBBBBBBBBB.
BBBBBBBBBBBBBB
BBBBBBBBBBBBBB
B..BB.WW.BB..B
......W.......
......W.......
......W.......
......W.......
......W..W....
......W..W....
.......WW.....""",
    "sun_care": """
Y..Y.YY.Y..Y..
.Y..YYYY..Y...
...YYYYYY.....
YYYYYYYYYYYY..
...YYYYYY.....
..............
.GGGGGGGGGGGG.
.GBBBBGGBBBBG.
.GBWBBGGBWBBG.
.GBBBBGGBBBBG.
..GBBG..GBBG..
...GG....GG...
..............
..............""",
    "windy": """
.......CCC....
......C...C...
..........C...
CCCCCCCCCC....
..............
CCCCCCCCCCCC..
............C.
............C.
CCCCCCC...CC..
.......C......
.......C......
.....CC.......
..............
..............""",
    # Transport
    "bus": """
.RRRRRRR.
RWRWRWRWR
RRRRRRRRR
RWRWRWRWR
RRRRRRRRY
.RGRRRGR.
..G...G..""",
    "home": """
....W....
...WWW...
..WWWWW..
.WWWWWWW.
WWWWWWWWW
.WWWWWWW.
.WWYYYWW.
.WWYYYWW.
.WWYYYWW.""",
    "train": """
BBBBBBBBBB....
BBBBBBBBBBBB..
BWWBWWBWWBWWB.
BWWBWWBWWBWWWB
BBBBBBBBBBBBBB
BBBBBBBBBBBBBB
YYYYYYYYYYYYYY
BBBBBBBBBBBBBB
.GG.GG..GG.GG.
..............
GGGGGGGGGGGGGG""",
    "tick": """
......N
.....NN
N...NN.
NN.NN..
.NNN...
..N....""",
}


def icon(d, x, y, name, flip=False):
    for j, row in enumerate(ICONS[name].strip().split("\n")):
        for i, c in enumerate(reversed(row) if flip else row):
            if c != ".":
                d.point((x + i, y + j), fill=PALETTE[c])


def weather_icon(d, x, y, code, is_day=True):
    """20x18 icon for a WMO weather code."""
    sun, moon, grey, dark = PALETTE["Y"], (190, 200, 255), (170, 180, 195), (90, 100, 120)

    def orb(cx, cy, r, rays=True):
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=sun if is_day else moon)
        if not is_day:
            d.ellipse((cx - r + 4, cy - r - 1, cx + r + 3, cy + r - 3), fill=(0, 0, 0))
        elif rays:
            for dx, dy in ((0, 1), (1, 0), (0, -1), (-1, 0)):
                d.line((cx + dx * (r + 2), cy + dy * (r + 2), cx + dx * (r + 3), cy + dy * (r + 3)), fill=sun)
            for dx, dy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
                d.point((cx + dx * (r + 1), cy + dy * (r + 1)), fill=sun)

    def cloud(cy, color):
        d.ellipse((x + 1, cy + 3, x + 8, cy + 9), fill=color)
        d.ellipse((x + 5, cy, x + 14, cy + 9), fill=color)
        d.ellipse((x + 11, cy + 3, x + 18, cy + 9), fill=color)

    if code in (0, 1):
        orb(x + 9, y + 8, 5)
    elif code == 2:
        orb(x + 13, y + 5, 4, rays=False)
        cloud(y + 6, grey)
    elif code == 3:
        cloud(y + 4, grey)
    elif code in (45, 48):
        for i in range(4):
            d.line((x + 2 + i % 2 * 2, y + 3 + i * 4, x + 15 + i % 2 * 2, y + 3 + i * 4), fill=grey)
    elif code in (71, 73, 75, 77, 85, 86):
        cloud(y, grey)
        for px, py in ((4, 12), (9, 14), (14, 12), (6, 16), (12, 16)):
            d.point((x + px, y + py), fill=(255, 255, 255))
    elif code >= 95:
        cloud(y, dark)
        d.line((x + 10, y + 10, x + 7, y + 13, x + 11, y + 13, x + 8, y + 17), fill=sun)
    else:  # drizzle, rain, showers
        cloud(y, dark)
        for px in (4, 9, 14):
            d.line((x + px, y + 12, x + px - 2, y + 16), fill=PALETTE["B"])
