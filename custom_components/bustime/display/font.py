"""Pixel fonts. Text is upper-cased; unknown characters draw as blanks."""

_SMALL = {  # 3x5, one octal digit per row
    "0": "75557", "1": "26227", "2": "71747", "3": "71717", "4": "55711", "5": "74717",
    "6": "74757", "7": "71122", "8": "75757", "9": "75717", "A": "25755", "B": "65656",
    "C": "34443", "D": "65556", "E": "74647", "F": "74644", "G": "34553", "H": "55755",
    "I": "72227", "J": "11152", "K": "55655", "L": "44447", "M": "57755", "N": "65555",
    "O": "25552", "P": "65644", "Q": "25573", "R": "65655", "S": "34216", "T": "72222",
    "U": "55557", "V": "55552", "W": "55775", "X": "55255", "Y": "55222", "Z": "71247",
    ":": "02020", ".": "00002", "-": "00700", "%": "51245", "?": "71202", "/": "11244",
    "+": "02720", "°": "77700", "!": "22202",
}

_LARGE = {  # 5x7, two hex digits per column, bit 0 at the top
    "0": "3E5149453E", "1": "00427F4000", "2": "4261514946", "3": "2141454B31",
    "4": "1814127F10", "5": "2745454539", "6": "3C4A494930", "7": "0171090503",
    "8": "3649494936", "9": "064949291E", "A": "7E1111117E", "B": "7F49494936",
    "C": "3E41414122", "D": "7F4141221C", "E": "7F49494941", "F": "7F09090901",
    "G": "3E4149497A", "H": "7F0808087F", "I": "00417F4100", "J": "2040413F01",
    "K": "7F08142241", "L": "7F40404040", "M": "7F020C027F", "N": "7F0408107F",
    "O": "3E4141413E", "P": "7F09090906", "Q": "3E4151215E", "R": "7F09192946",
    "S": "4649494931", "T": "01017F0101", "U": "3F4040403F", "V": "1F2040201F",
    "W": "3F4038403F", "X": "6314081463", "Y": "0708700807", "Z": "6151494543",
    ":": "0036360000", ".": "0060600000", "-": "0808080808", "?": "0201510906",
    "!": "00005F0000", "/": "2010080402", "+": "08083E0808", "°": "0006090906",
}


def _pixels(ch, small):
    if small:
        rows = _SMALL.get(ch, "00000")
        return [(x, y) for y, r in enumerate(rows) for x in range(3) if int(r, 8) >> (2 - x) & 1]
    cols = bytes.fromhex(_LARGE.get(ch, "0000000000"))
    return [(x, y) for x, c in enumerate(cols) for y in range(7) if c >> y & 1]


def width(s, small=False, scale=1):
    return max(0, len(str(s)) * ((3 if small else 5) + 1) - 1) * scale


def text(d, x, y, s, color, small=False, scale=1):
    """Draw s with its top left at x, y and return the x just past it."""
    step = ((3 if small else 5) + 1) * scale
    for ch in str(s).upper():
        for px, py in _pixels(ch, small):
            a, b = x + px * scale, y + py * scale
            d.rectangle((a, b, a + scale - 1, b + scale - 1), fill=color)
        x += step
    return x


_SEGMENTS = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc",
             "5": "afgcd", "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abcdfg"}


def big_digit(d, x, y, ch, color, w=12, h=30, t=3):
    m = y + (h - t) // 2
    boxes = {"a": (x, y, x + w - 1, y + t - 1), "d": (x, y + h - t, x + w - 1, y + h - 1),
             "g": (x, m, x + w - 1, m + t - 1),
             "f": (x, y, x + t - 1, m + t - 1), "e": (x, m, x + t - 1, y + h - 1),
             "b": (x + w - t, y, x + w - 1, m + t - 1), "c": (x + w - t, m, x + w - 1, y + h - 1)}
    for s in _SEGMENTS[ch]:
        d.rectangle(boxes[s], fill=color)
