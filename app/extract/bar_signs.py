"""Signs on the bar lines of an engraved staff: time signatures, repeats and voltas.

Editors print them with SMuFL music-font glyphs (MuseScore: time signature digits, repeat dots)
and plain text (repeat counts "x3", volta numbers "1." over a bracket line).
"""

from __future__ import annotations

import re
from itertools import pairwise

from .common import repeat_count
from .metadata import COMMON_TIME, CUT_TIME, TIME_SIGNATURE_DIGITS, line_text, tempo_from_text
from .pdf_reader import Char, Page, TextLine, group_lines
from .rhythm_marks import glyph_ys

REPEAT_DOT = ""
# Whole repeat bar lines drawn as one glyph: start ("|:"), end (":|") and both (":|:").
_REPEAT_GLYPHS = {"": (True, False), "": (False, True), "": (True, True)}
_VOLTA = re.compile(r"^(?P<n>\d(?:\s*[.,]\s*\d)*)\s*\.$")  # "1.", "2.", "1., 2."
DENOMINATORS = (1, 2, 4, 8, 16, 32)


def _drawn_y(char: Char) -> float:
    return glyph_ys(char)[1]  # music-font glyphs sit about one em above their text box


def time_signatures(
    chars: list[Char], top: float, bottom: float, x0: float, x1: float, spacing: float
) -> list[tuple[float, int, int]]:
    """Time signatures on the staff as (x, numerator, denominator).

    Only two stacked rows of digits count: a single row of the same glyphs is the bar count
    printed over a multi-bar rest.
    """
    signs: list[tuple[float, int, int]] = []
    on_staff = [c for c in chars if x0 - spacing <= c.xc <= x1 and top - spacing <= _drawn_y(c) <= bottom + spacing]
    for char in on_staff:
        if char.text == COMMON_TIME:
            signs.append((char.x0, 4, 4))
        elif char.text == CUT_TIME:
            signs.append((char.x0, 2, 2))
    digits = sorted((c for c in on_staff if c.text in TIME_SIGNATURE_DIGITS), key=lambda c: c.x0)
    groups: list[list[Char]] = []
    for char in digits:
        if groups and char.x0 <= max(c.x1 for c in groups[-1]) + 0.2 * (char.x1 - char.x0):
            groups[-1].append(char)
        else:
            groups.append([char])
    for group in groups:
        size = group[0].bottom - group[0].top
        rows: list[list[Char]] = []
        for char in sorted(group, key=_drawn_y):
            if rows and abs(_drawn_y(char) - _drawn_y(rows[-1][0])) <= 0.2 * size:
                rows[-1].append(char)
            else:
                rows.append([char])
        if len(rows) != 2:
            continue
        numerator, denominator = (
            int("".join(str(TIME_SIGNATURE_DIGITS[c.text]) for c in sorted(row, key=lambda c: c.x0))) for row in rows
        )
        if 1 <= numerator <= 32 and denominator in DENOMINATORS:
            signs.append((min(c.x0 for c in group), numerator, denominator))
    return sorted(signs)


def _nearest(bars: list[float], x: float, limit: float) -> float | None:
    best = min(bars, key=lambda b: abs(b - x), default=None)
    return best if best is not None and abs(best - x) <= limit else None


def repeat_signs(
    chars: list[Char], top: float, bottom: float, spacing: float, bars: list[float]
) -> tuple[list[float], list[float]]:
    """Bar lines opening and closing a repeat (x of the bar line in ``bars``).

    Repeat dots right of a bar line open a repeat, dots left of it close one; at least two dots
    (one per staff space pair) must line up, so a stray dot is not a repeat.
    """
    starts: list[float] = []
    ends: list[float] = []
    dots = sorted(
        (
            c
            for c in chars
            if c.text == REPEAT_DOT and any(top - 0.5 * spacing <= y <= bottom + 0.5 * spacing for y in glyph_ys(c))
        ),
        key=lambda c: c.xc,
    )
    columns: list[list[Char]] = []
    for dot in dots:
        if columns and dot.xc - columns[-1][0].xc <= 0.5 * spacing:
            columns[-1].append(dot)
        else:
            columns.append([dot])
    for column in columns:
        if len(column) < 2:
            continue
        x = column[0].xc
        bar = _nearest(bars, x, 2 * spacing)
        if bar is not None:
            (starts if x > bar else ends).append(bar)
    for char in chars:
        kind = _REPEAT_GLYPHS.get(char.text)
        if kind and any(top - spacing <= y <= bottom + spacing for y in glyph_ys(char)):
            bar = _nearest(bars, char.xc, 2 * spacing)
            if bar is not None:
                if kind[0]:
                    starts.append(bar)
                if kind[1]:
                    ends.append(bar)
    return sorted(set(starts)), sorted(set(ends))


def _texts_above(page: Page, top: float, x0: float, x1: float, spacing: float, height: float) -> list[tuple[Char, str]]:
    """Words printed above the staff (up to ``height`` staff spaces) as (first char, text)."""
    chars = [
        c
        for c in page.chars
        if not ("" <= c.text <= "") and x0 - spacing <= c.x0 <= x1 and top - height * spacing <= c.yc < top
    ]
    words: list[tuple[Char, str]] = []
    for line in group_lines(chars):
        run: list[Char] = []
        for char in [*line.chars, None]:
            if char is not None and run and char.x0 - run[-1].x1 <= 0.6 * (char.bottom - char.top):
                run.append(char)
                continue
            if run:
                words.append((run[0], "".join(c.text for c in run)))
            run = [char] if char is not None else []
    return words


def _counts_above(page: Page, top: float, x0: float, x1: float, spacing: float) -> list[tuple[float, int]]:
    """Counts ("x3", "3x"…) printed above the staff, as (x of the first char, count)."""
    return [
        (first.x0, count)
        for first, text in _texts_above(page, top, x0, x1, spacing, 6)
        if (count := repeat_count(text)) is not None
    ]


def rest_counts(
    page: Page,
    top: float,
    x0: float,
    x1: float,
    spacing: float,
    bars: list[float],
    note_xs: list[float],
    ends: list[float],
) -> list[tuple[float, int]]:
    """Empty bars with "xN" printed over them, as (x of the bar's first line, N).

    A long silence printed as one bar holding a whole rest and "x19" above it stands for 19
    bars; read as one, every bar after it came that many bars early. A count over a bar that
    ends in a repeat sign is that repeat's count (``repeat_counts``), not this."""
    counts = _counts_above(page, top, x0, x1, spacing)
    found: list[tuple[float, int]] = []
    edges = sorted(bars)
    for start, end in pairwise(edges):
        if any(start <= x < end for x in note_xs) or any(abs(end - e) <= spacing for e in ends):
            continue
        inside = [count for x, count in counts if start <= x < end]
        if len(inside) == 1:
            found.append((start, inside[0]))
    return found


def repeat_counts(
    page: Page, top: float, x0: float, x1: float, spacing: float, ends: list[float]
) -> list[tuple[float, int]]:
    """Each repeat end with how many times it is played: "x3" printed near it, else twice."""
    counts = _counts_above(page, top, x0, x1, spacing)
    result: list[tuple[float, int]] = []
    for end in ends:
        near = [count for x, count in counts if end - 8 * spacing <= x <= end + 2 * spacing]
        result.append((end, near[-1] if near else 2))
    return result


def voltas(
    page: Page, top: float, x0: float, x1: float, spacing: float, bars: list[float]
) -> list[tuple[float, float, tuple[int, ...]]]:
    """Volta brackets ("1.", "2." over a line) as (x0, x1, passes)."""
    lines = [s for s in page.segments if s.is_horizontal and top - 9 * spacing <= s.top < top]
    found: list[tuple[float, float, tuple[int, ...]]] = []
    for first, text in _texts_above(page, top, x0, x1, spacing, 8):
        match = _VOLTA.match(text.replace(" ", ""))
        if not match:
            continue
        passes = tuple(sorted({int(n) for n in re.findall(r"\d", match.group("n"))}))
        bracket = next(
            (
                s
                for s in lines
                if first.x0 - 1.5 * spacing <= s.x0 <= first.x0 + 0.5 * spacing
                and abs(s.top - first.top) <= 1.5 * spacing
                and s.x1 - s.x0 >= 2 * spacing
            ),
            None,
        )
        if bracket is not None:
            found.append((bracket.x0, bracket.x1, passes))
        else:  # no line found: the bar the number is printed in
            end = next((b for b in bars if b > first.x0 + spacing), x1)
            found.append((first.x0 - spacing, end, passes))
    return found


# Navigation marks. Text is compared without spaces, dots and case ("D.S. al Coda" -> "dsalcoda").
_JUMP_TEXTS = {
    "dsalcoda": "Da Segno al Coda",
    "dalsegnoalcoda": "Da Segno al Coda",
    "dsalfine": "Da Segno al Fine",
    "dalsegnoalfine": "Da Segno al Fine",
    "ds": "Da Segno",
    "dalsegno": "Da Segno",
    "dcalcoda": "Da Capo al Coda",
    "dacapoalcoda": "Da Capo al Coda",
    "dcalfine": "Da Capo al Fine",
    "dacapoalfine": "Da Capo al Fine",
    "dc": "Da Capo",
    "dacapo": "Da Capo",
    "tocoda": "Da Coda",
}
_SIGN_GLYPHS = {"\ue047": "Segno", "\ue048": "Coda", "\ue049": "Coda"}  # segno, coda, square coda


def navigation(text: str) -> tuple[str, str] | None:
    """("jump", Guitar Pro name) for "D.S. al Coda", "D.C.", "To Coda"…, ("sign", "Fine") for
    "Fine"; None for any other text."""
    key = re.sub(r"[\s.,:;()\[\]]", "", text).lower()
    if key in _JUMP_TEXTS:
        return "jump", _JUMP_TEXTS[key]
    if key in ("fine", "segno", "coda"):
        return "sign", key.title()  # "Coda" as a heading marks where the Coda starts
    return None


def _runs_above(page: Page, top: float, x0: float, x1: float, spacing: float, height: float) -> list[list[Char]]:
    """Phrases (words closer than a character height) above the staff, up to ``height`` staff
    spaces, as their characters, music glyphs included."""
    chars = [c for c in page.chars if x0 - spacing <= c.x0 <= x1 + spacing and top - height * spacing <= c.yc < top]
    runs: list[list[Char]] = []
    for line in group_lines(chars):
        run: list[Char] = []
        for char in [*line.chars, None]:
            if char is not None and run and char.x0 - run[-1].x1 <= char.bottom - char.top:
                run.append(char)
                continue
            if run:
                runs.append(run)
            run = [char] if char is not None else []
    return runs


def _phrases_above(
    page: Page, top: float, x0: float, x1: float, spacing: float, height: float
) -> list[tuple[float, float, str]]:
    """Phrases above the staff as (x0, x1, text)."""
    return [
        (run[0].x0, run[-1].x1, line_text(TextLine(run))) for run in _runs_above(page, top, x0, x1, spacing, height)
    ]


def navigation_marks(
    page: Page, top: float, x0: float, x1: float, spacing: float
) -> tuple[list[tuple[float, str]], list[tuple[float, str]]]:
    """Segno / Coda / Fine (x where printed) and D.C. / D.S. / To Coda jumps (x where the text
    ends: the jump comes after that bar) above the staff."""
    signs: list[tuple[float, str]] = []
    jumps: list[tuple[float, str]] = []
    for char in page.chars:
        name = _SIGN_GLYPHS.get(char.text)
        if name and x0 - spacing <= char.xc <= x1 and top - 8 * spacing <= glyph_ys(char)[1] < top:
            signs.append((char.x0, name))
    for start, end, text in _phrases_above(page, top, x0, x1, spacing, 8):
        found = navigation("".join(ch for ch in text if not "\ue000" <= ch <= "\uf8ff"))
        if found and found[0] == "jump":
            jumps.append((end, found[1]))
        elif found:
            signs.append((end, found[1]))
    return sorted(signs), sorted(jumps)


_GRADUAL_TEMPOS = (
    ("a tempo", re.compile(r"\ba tempo\b", re.IGNORECASE)),
    ("rit", re.compile(r"\b(?:rit|ritard|ritardando|rall|rallentando)\b\.?", re.IGNORECASE)),
    ("accel", re.compile(r"\b(?:accel|accelerando)\b\.?", re.IGNORECASE)),
)


# A chord symbol ("Am", "F#m7b5", "Gsus4", "Bb/D", "C(add9)"): a root, its quality and extensions,
# and a bass note after "/".
_ROOT = r"[A-G](?:#|b)?"
_CHORD_SYMBOL = re.compile(
    rf"^{_ROOT}(?:maj|min|dim|aug|sus|add|m|M|°|ø|\+|-)?"
    r"(?:\d{1,2}|maj\d{0,2}|sus[24]?|add\d{1,2}|[#b+-]\d{1,2}|alt|\((?:[#b+-]?(?:add)?\d{1,2},?)+\))*"
    rf"(?:/{_ROOT})?$"
)


def chord_symbols(page: Page, top: float, x0: float, x1: float, spacing: float) -> list[tuple[float, str]]:
    """Chord symbols above the staff ("Am", "G/B", "C#m7b5") as (x where printed, name). Each word
    of a phrase is tried alone ("Am G" is two chords); a lone bold letter is a rehearsal mark."""
    found: list[tuple[float, str]] = []
    for run in _runs_above(page, top, x0, x1, spacing, 8):
        word: list[Char] = []
        for char in [*run, None]:
            if char is not None and (not word or char.x0 - word[-1].x1 <= 0.25 * (char.bottom - char.top)):
                word.append(char)
                continue
            text = "".join(c.text for c in word).replace("♯", "#").replace("♭", "b")
            if _CHORD_SYMBOL.match(text) and not (len(text) == 1 and word[0].bold):
                found.append((word[0].x0, text))
            word = [char] if char is not None else []
    return sorted(found)


def gradual_tempo_marks(page: Page, top: float, x0: float, x1: float, spacing: float) -> list[tuple[float, float, str]]:
    """Gradual tempo changes above the staff as (x0, x1, kind): "rit." / "rall." ("rit") and "accel."
    ("accel") from the text to the end of the dashed line after it, if any (dashes as short lines at
    the text's height, or typed); "a tempo" where it is printed."""
    marks: list[tuple[float, float, str]] = []
    for run in _runs_above(page, top, x0, x1, spacing, 8):
        text = line_text(TextLine(run))
        kind = next((name for name, pattern in _GRADUAL_TEMPOS if pattern.search(text)), None)
        if kind is None:
            continue
        end = run[-1].x1
        if kind != "a tempo":
            middle = sum((c.top + c.bottom) / 2 for c in run) / len(run)
            height = max(c.bottom - c.top for c in run)
            dashes = sorted(
                (
                    s
                    for s in page.segments
                    if s.is_horizontal
                    and s.x1 - s.x0 <= 1.5 * spacing
                    and abs((s.top + s.bottom) / 2 - middle) <= 0.6 * height
                    and s.x0 >= end - 1
                ),
                key=lambda s: s.x0,
            )
            for dash in dashes:
                if dash.x0 - end > 1.5 * spacing:
                    break
                end = max(end, dash.x1)
        marks.append((run[0].x0, end, kind))
    return sorted(marks)


def tempo_marks(page: Page, top: float, x0: float, x1: float, spacing: float) -> list[tuple[float, int]]:
    """Tempo marks ("♩ = 90") above the staff as (x, BPM)."""
    marks: list[tuple[float, int]] = []
    for start, _, text in _phrases_above(page, top, x0, x1, spacing, 8):
        bpm = tempo_from_text(text)
        if bpm is not None:
            marks.append((start, bpm))
    return sorted(marks)
