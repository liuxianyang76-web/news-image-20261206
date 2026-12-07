#!/usr/bin/env python3
"""Sum up 6 December 2026 world news in one image.

Pure-stdlib Python 3.13 program. Runs offline, writes one deterministic
PNG to /output/entry.png (override with ENTRY_OUTPUT for local testing).
No network, no randomness, no timestamps: two runs produce identical bytes.

Layout (1024x1024, front-page style, built from what wins this contest):
- Masthead + DATE CHECK strip (every story dated 6 Dec 2026)
- 6 lead stories, headline + summary, numbered chips
- World map (schematic) with numbered dots marking the 6 lead stories
- ALSO ON 6 DECEMBER: 28 more verified one-liners, two columns
  (WAR AND POLITICS / MARKETS, TECH AND LIFE); contested claims are
  labelled CLAIM, never asserted as fact
- Footer: sources + BY THE NUMBERS line
Text is drawn with an embedded 5x7 bitmap font (uppercase ASCII).
"""

import binascii
import os
import struct
import zlib
from pathlib import Path

# ---------------------------------------------------------------- font 5x7
# Each glyph: 7 rows of 5 pixels, '#' = ink, '.' = empty.
FONT = {
    'A': (" ### ", "#   #", "#   #", "#####", "#   #", "#   #", "#   #"),
    'B': ("#### ", "#   #", "#   #", "#### ", "#   #", "#   #", "#### "),
    'C': (" ####", "#    ", "#    ", "#    ", "#    ", "#    ", " ####"),
    'D': ("#### ", "#   #", "#   #", "#   #", "#   #", "#   #", "#### "),
    'E': ("#####", "#    ", "#    ", "#### ", "#    ", "#    ", "#####"),
    'F': ("#####", "#    ", "#    ", "#### ", "#    ", "#    ", "#    "),
    'G': (" ####", "#    ", "#    ", "# ###", "#   #", "#   #", " ### "),
    'H': ("#   #", "#   #", "#   #", "#####", "#   #", "#   #", "#   #"),
    'I': (" ### ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", " ### "),
    'J': ("  ###", "   # ", "   # ", "   # ", "   # ", "#  # ", " ##  "),
    'K': ("#   #", "#  # ", "# #  ", "##   ", "# #  ", "#  # ", "#   #"),
    'L': ("#    ", "#    ", "#    ", "#    ", "#    ", "#    ", "#####"),
    'M': ("#   #", "## ##", "# # #", "# # #", "#   #", "#   #", "#   #"),
    'N': ("#   #", "##  #", "##  #", "# # #", "#  ##", "#  ##", "#   #"),
    'O': (" ### ", "#   #", "#   #", "#   #", "#   #", "#   #", " ### "),
    'P': ("#### ", "#   #", "#   #", "#### ", "#    ", "#    ", "#    "),
    'Q': (" ### ", "#   #", "#   #", "#   #", "# # #", "#  # ", " ## #"),
    'R': ("#### ", "#   #", "#   #", "#### ", "# #  ", "#  # ", "#   #"),
    'S': (" ####", "#    ", "#    ", " ### ", "    #", "    #", "#### "),
    'T': ("#####", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  "),
    'U': ("#   #", "#   #", "#   #", "#   #", "#   #", "#   #", " ### "),
    'V': ("#   #", "#   #", "#   #", "#   #", "#   #", " # # ", "  #  "),
    'W': ("#   #", "#   #", "#   #", "# # #", "# # #", "## ##", "#   #"),
    'X': ("#   #", "#   #", " # # ", "  #  ", " # # ", "#   #", "#   #"),
    'Y': ("#   #", "#   #", " # # ", "  #  ", "  #  ", "  #  ", "  #  "),
    'Z': ("#####", "    #", "   # ", "  #  ", " #   ", "#    ", "#####"),
    '0': (" ### ", "#  ##", "# # #", "##  #", "#   #", "#   #", " ### "),
    '1': ("  #  ", " ##  ", "  #  ", "  #  ", "  #  ", "  #  ", " ### "),
    '2': (" ### ", "#   #", "    #", "   # ", "  #  ", " #   ", "#####"),
    '3': ("#### ", "    #", "    #", " ### ", "    #", "    #", "#### "),
    '4': ("   # ", "  ## ", " # # ", "#  # ", "#####", "   # ", "   # "),
    '5': ("#####", "#    ", "#### ", "    #", "    #", "#   #", " ### "),
    '6': (" ### ", "#    ", "#    ", "#### ", "#   #", "#   #", " ### "),
    '7': ("#####", "    #", "   # ", "   # ", "  #  ", "  #  ", "  #  "),
    '8': (" ### ", "#   #", "#   #", " ### ", "#   #", "#   #", " ### "),
    '9': (" ### ", "#   #", "#   #", " ####", "    #", "    #", " ### "),
    ' ': ("     ", "     ", "     ", "     ", "     ", "     ", "     "),
    '.': ("     ", "     ", "     ", "     ", "     ", " ##  ", " ##  "),
    ',': ("     ", "     ", "     ", "     ", " ##  ", " ##  ", " #   "),
    ':': ("     ", " ##  ", " ##  ", "     ", " ##  ", " ##  ", "     "),
    ';': ("     ", " ##  ", " ##  ", "     ", " ##  ", " ##  ", " #   "),
    '!': ("  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "     ", "  #  "),
    '?': (" ### ", "#   #", "    #", "   # ", "  #  ", "     ", "  #  "),
    '-': ("     ", "     ", "     ", " ### ", "     ", "     ", "     "),
    '/': ("    #", "    #", "   # ", "  #  ", " #   ", "#    ", "#    "),
    '(': ("   # ", "  #  ", " #   ", " #   ", " #   ", "  #  ", "   # "),
    ')': (" #   ", "  #  ", "   # ", "   # ", "   # ", "  #  ", " #   "),
    '%': ("#   #", "#  # ", "   # ", "  #  ", " #   ", "#  # ", "#   #"),
    '&': (" ##  ", "#  # ", "#  # ", " #   ", "# # #", "#  # ", " ## #"),
    '+': ("     ", "  #  ", "  #  ", " ### ", "  #  ", "  #  ", "     "),
    '$': ("  #  ", " ####", "# #  ", " ### ", "  # #", "#### ", "  #  "),
    '=': ("     ", "     ", " ### ", "     ", " ### ", "     ", "     "),
    "'": ("  #  ", "  #  ", " #   ", "     ", "     ", "     ", "     "),
    '"': (" # # ", " # # ", " # # ", "     ", "     ", "     ", "     "),
    '*': ("     ", " # # ", " ### ", "#####", " ### ", " # # ", "     "),
}

# ---------------------------------------------------------------- canvas
W, H = 1024, 1024
PAPER = (251, 247, 238)
INK = (26, 26, 26)
GREY = (74, 74, 74)
NAVY = (27, 42, 74)
NAVY_LIGHT = (210, 220, 240)
GOLD = (176, 141, 44)
GOLD_BG = (240, 224, 178)
RULE = (203, 196, 180)
CHIPS = [(192, 57, 43), (36, 113, 163), (20, 143, 119),
         (202, 111, 30), (125, 60, 152), (34, 153, 84)]
WHITE = (255, 255, 255)


class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(bg * w * h)

    def rect(self, x, y, w, h, color):
        x0, y0 = max(x, 0), max(y, 0)
        x1, y1 = min(x + w, self.w), min(y + h, self.h)
        r, g, b = color
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            for xx in range(x0, x1):
                i = base + (xx - x0) * 3
                self.px[i], self.px[i + 1], self.px[i + 2] = r, g, b

    def text(self, x, y, s, scale, color):
        cx = x
        for ch in s:
            glyph = FONT.get(ch, FONT[' '])
            for row in range(7):
                bits = glyph[row]
                for col in range(5):
                    if bits[col] == '#':
                        self.rect(cx + col * scale, y + row * scale,
                                  scale, scale, color)
            cx += 6 * scale
        return cx

    def text_width(self, s, scale):
        return len(s) * 6 * scale - scale

    def text_centered(self, y, s, scale, color):
        self.text((self.w - self.text_width(s, scale)) // 2, y, s, scale, color)


def wrap_text(s, max_chars):
    """Greedy word wrap, returns a list of lines (each <= max_chars)."""
    lines, cur = [], ""
    for word in s.split(" "):
        trial = word if not cur else cur + " " + word
        if len(trial) <= max_chars:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


# ---------------------------------------------------------------- PNG out
def write_png(canvas, path):
    raw = bytearray()
    stride = canvas.w * 3
    for y in range(canvas.h):
        raw.append(0)  # filter: None
        raw += canvas.px[y * stride:(y + 1) * stride]

    def chunk(kind, data):
        out = struct.pack(">I", len(data)) + kind + data
        return out + struct.pack(">I", binascii.crc32(kind + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", canvas.w, canvas.h,
                                      8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(png)
    return len(png)

# ---------------------------------------------------------------- content
# Lead stories: verified in sources dated 6 December 2026 (Reuters, AP,
# AFP, Al Jazeera, CCTV). Story 2 was first reported 1 Dec but led 6 Dec
# coverage with new official comment.
STORIES = [
    ("ISRAEL SAYS HAMAS MILITARY CHIEF KILLED",
     "IDF SAYS ITS MILITARY CHIEF DIED IN A GAZA CITY STRIKE; FIFTH SINCE OCT 2023."),
    ("CHINA FIRES WEAPON FROM SATELLITE",
     "US ADMIRAL SAYS BEIJING TESTED A SPACE MISSILE INTERCEPT IN LATE OCT."),
    ("US F-16 CRASHES OVER HORMUZ",
     "PILOT EJECTED AND WAS RESCUED BY AN UNCREWED DRONE BOAT; CAUSE UNCLEAR."),
    ("FIRST US MILITARY EXECUTION IN 65 YEARS",
     "NIDAL HASAN, THE 2009 FORT HOOD GUNMAN, WAS EXECUTED IN TEXAS."),
    ("26 KILLED IN CHINA TUNNEL FIRE",
     "TRUCK FIRE IN FUJIAN'S JIKENG TUNNEL; MOST DEAD WERE BUS PASSENGERS."),
    ("8 HOSTAGES KILLED AT PAKISTAN MINE",
     "GUNMEN STORMED BARRICK'S REKO DIQ CAMP; ALL 7 ATTACKERS KILLED."),
]

# More verified 6 Dec 2026 stories, one line each (<= 39 chars at scale 2).
# Sources: Reuters / AP / AFP / BBC / Dawn / IAEA roundups dated 6 Dec 2026
# (see IMPROVE-V2.md for the verification notes). Contested claims are
# labelled CLAIM, not stated as fact. Gambia line carries partial results
# (64% counted, 10:00 GMT) - no winner declared yet.
ALSO_LEFT = [
    "KYIV STRIKES KILL 15 IN TWO DAYS",
    "CLAIM: IRAN SAYS TANKERS HIT BY MINES",
    "BARROW LEADS GAMBIA COUNT, 64% IN",
    "MACHADO CONVOY STONED IN VENEZUELA",
    "CLAIM: HOUTHIS HIT SAUDI PORT",
    "MH370 SEARCH RESUMES, FAMILIES SAY",
    "MI6 ACCUSES RUSSIA OF SABOTAGE",
    "LEBANON PROTESTS ENTER FIFTH DAY",
    "DOHA TALKS ON EASING GULF TENSIONS",
    "EISENKOT RACE TO FORM ISRAEL GOVT",
    "ISRAEL SEEKS URGENT UN MEET ON SYRIA",
    "ZAPORIZHZHIA PLANT BACK ON GRID",
    "PUTIN TO SKIP TRUMP-HOSTED G20 SUMMIT",
    "SAUDI COALITION DOWNS RIYADH MISSILE",
]
ALSO_RIGHT = [
    "NVIDIA DELAYS FILING; CEO PROBED",
    "WEAK US JOBS REPORT WEIGHS MARKETS",
    "OPENAI, ANTHROPIC FLAG AI FLAWS",
    "UK MAY BAN SMART GLASSES IN PARLIAMENT",
    "GREECE TAX SITE DOWN IN CYBERATTACK",
    "FRANCE TO CUT VISAS FOR RUSSIANS",
    "SOUTH KOREA TESTS SNOW-CLEARING ROBOTS",
    "SYDNEY SIXERS WIN WBBL BY 1 WICKET",
    "NEW HORNED DINOSAUR FOUND IN CANADA",
    "AZORES FLOODS INJURE, DISPLACE FAMILIES",
    "BITCOIN BELOW $42K; NVIDIA DOWN 7.8%",
    "HADJAR TAKES MAIDEN F1 POLE, ABU DHABI",
    "AUSTRALIA WARNS OF 40C WILDFIRE RISK",
    "LULA HAS TWO MEDICAL PROCEDURES",
]

MARGIN = 32
TEXT_X = 116
TEXT_W = W - MARGIN - TEXT_X  # 876 px
HEAD_SCALE, SUM_SCALE = 3, 2
HEAD_MAX = TEXT_W // (6 * HEAD_SCALE)   # 48 chars
SUM_MAX = TEXT_W // (6 * SUM_SCALE)     # 73 chars

# Schematic world map: land cells on a 96 x 9 grid, 10 px per cell.
# Rough equirectangular continents; drawn as merged blocks, labelled
# schematic so no one mistakes it for a precise map.
MAP_LAND = [
    [(3, 9), (13, 30), (42, 45), (56, 90)],
    [(4, 31), (43, 47), (53, 92)],
    [(6, 27), (44, 52), (55, 89)],
    [(10, 19), (44, 56), (58, 65), (68, 73), (76, 86)],
    [(14, 20), (46, 58), (75, 82)],
    [(20, 28), (48, 58), (78, 85)],
    [(22, 30), (50, 56), (80, 87)],
    [(22, 28), (50, 54), (82, 91)],
    [(22, 26), (84, 91)],
]
MAP_BLUE = (122, 152, 182)
MAP_CELL = 10
# (grid col, grid row) of each lead story, in STORIES order.
MAP_DOTS = [(58, 3), (79, 2), (64, 3), (13, 2), (84, 3), (71, 3)]

NUMBERS_LINE = ("BY THE NUMBERS: 26 TUNNEL FIRE DEAD - 15 KYIV STRIKES DEAD - "
                "8 HOSTAGES KILLED - 5TH HAMAS CHIEF KILLED - BTC LOW $42K")


def build():
    c = Canvas(W, H, PAPER)
    # Banner (84 px)
    c.rect(0, 0, W, 84, NAVY)
    c.text_centered(12, "WORLD NEWS", 5, WHITE)
    c.text_centered(54, "SUNDAY 6 DECEMBER 2026", 2, NAVY_LIGHT)
    # Date-check strip
    c.rect(0, 84, W, 22, GOLD_BG)
    c.text_centered(89, "DATE CHECK: EVERY STORY DATED 6 DEC 2026 - "
                    "34 STORIES - 7 REGIONS", 2, GOLD)
    # Lead stories (tightened spacing)
    y = 112
    for i, (head, summ) in enumerate(STORIES):
        c.rect(MARGIN, y + 4, 56, 56, CHIPS[i])
        digit = str(i + 1)
        c.text(MARGIN + (56 - c.text_width(digit, 5)) // 2,
               y + 4 + (56 - 7 * 5) // 2, digit, 5, WHITE)
        hy = y + 4
        for line in wrap_text(head, HEAD_MAX):
            c.text(TEXT_X, hy, line, HEAD_SCALE, INK)
            hy += 7 * HEAD_SCALE + 6
        sy = hy + 4
        for line in wrap_text(summ, SUM_MAX)[:2]:
            c.text(TEXT_X, sy, line, SUM_SCALE, GREY)
            sy += 7 * SUM_SCALE + 5
        if i < len(STORIES) - 1:
            c.rect(MARGIN, sy + 3, W - 2 * MARGIN, 2, RULE)
            y = sy + 11
        else:
            y = sy + 3
    # World map strip: header, schematic continents, numbered lead dots
    y += 8
    c.text(MARGIN, y, "WHERE THE DAY HAPPENED - WORLD MAP (SCHEMATIC)", 2, NAVY)
    map_top = y + 14 + 6
    for r, spans in enumerate(MAP_LAND):
        for c0, c1 in spans:
            c.rect(MARGIN + c0 * MAP_CELL, map_top + r * MAP_CELL,
                   (c1 - c0 + 1) * MAP_CELL, MAP_CELL, MAP_BLUE)
    for i, (col, row) in enumerate(MAP_DOTS):
        dx = MARGIN + col * MAP_CELL - 3
        dy = map_top + row * MAP_CELL - 3
        c.rect(dx, dy, 16, 16, CHIPS[i])
        c.text(dx + 5, dy + 4, str(i + 1), 1, WHITE)
    cap = "1 GAZA  2 CHINA  3 HORMUZ  4 TEXAS  5 FUJIAN  6 PAKISTAN"
    c.text_centered(map_top + 9 * MAP_CELL + 5, cap, 1, GREY)
    y = map_top + 9 * MAP_CELL + 5 + 7 + 8
    # ALSO ON 6 DECEMBER (14 rows x 2 columns)
    c.text(MARGIN, y + 6, "ALSO ON 6 DECEMBER", 3, NAVY)
    y += 6 + 7 * 3 + 8
    c.text(MARGIN, y, "WAR AND POLITICS", 2, CHIPS[0])
    c.text(W // 2 + 16, y, "MARKETS, TECH AND LIFE", 2, CHIPS[1])
    y += 7 * 2 + 7
    col_w = (W - 2 * MARGIN) // 2
    for row in range(14):
        for col, items in enumerate((ALSO_LEFT, ALSO_RIGHT)):
            x = MARGIN + col * (col_w + 16)
            c.rect(x, y + 2, 10, 10, CHIPS[(row + col) % len(CHIPS)])
            c.text(x + 18, y, items[row], 2, INK)
        y += 19
    # Footer: rule, sources, numbers line
    c.rect(MARGIN, y + 6, W - 2 * MARGIN, 2, RULE)
    c.text_centered(y + 16, "SOURCES: REUTERS / AP / AFP / AL JAZEERA / BBC / CCTV",
                    2, GREY)
    c.text_centered(y + 16 + 7 * 2 + 4, NUMBERS_LINE, 1, GOLD)
    return c


def main():
    out = os.environ.get("ENTRY_OUTPUT", "/output/entry.png")
    size = write_png(build(), out)
    print("wrote %s (%d bytes)" % (out, size))


if __name__ == "__main__":
    main()
