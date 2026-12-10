"""Rhythm notation under an engraved tab staff, on synthetic page geometry."""

from app.extract.pdf_reader import Char, Page, Segment
from app.extract.rhythm_marks import read_rhythm
from app.model import RhythmMark, TabEvent, TabSystem
from app.rhythm import RhythmOptions, RhythmStats, build_measures

SPACING = 10.0
TOP, BOTTOM = 100.0, 150.0  # 6 strings, 10pt apart
STEM_TOP, STEM_BOTTOM = BOTTOM + 5, BOTTOM + 25


def _stem(x: float, top: float = STEM_TOP) -> Segment:
    return Segment(x, x, top, STEM_BOTTOM)  # stems share their far end; half notes start lower


def _beam(x0: float, x1: float, level: int = 0) -> Segment:
    top = STEM_BOTTOM - 3 - level * 5
    return Segment(x0, x1, top, top + 3)


def _read(segments=(), curves=(), chars=()) -> list[RhythmMark]:
    page = Page(1, 600, 800, list(chars), list(segments), list(curves))
    return read_rhythm(page, TOP, BOTTOM, 0, 500, SPACING)


def test_beams_quarter_half_and_dotted():
    marks = _read(
        segments=[_stem(20), _stem(40), _stem(60), _stem(80), _stem(100), _stem(120, STEM_BOTTOM - 9)],
        curves=[
            _beam(20, 40),
            _beam(60, 80),
            _beam(60, 80, level=1),
            Segment(83, 85.5, STEM_BOTTOM - 1, STEM_BOTTOM + 1.5),
        ],
    )
    assert [m.units for m in marks] == [4, 4, 2, 3, 8, 16]  # 8th, 8th, 16th, dotted 16th, quarter, half


def test_rest_glyph_and_tuplet_number():
    rest = Char("", 200, 210, BOTTOM + 10, BOTTOM + 50)  # glyph box offset below the staff
    tuplet = Char("3", 30, 35, STEM_BOTTOM + 2, STEM_BOTTOM + 8)
    marks = _read(segments=[_stem(20), _stem(40)], curves=[_beam(20, 40)], chars=[rest, tuplet])
    assert [(m.units, m.is_rest) for m in marks] == [(None, False), (None, False), (8, True)]


def test_bracketed_three_makes_a_triplet():
    """ "3" between the arms of a bracket under three beamed eighths: written eighths, played as a
    triplet; the quarter after it is not part of it."""
    three = Char("3", 38, 43, STEM_BOTTOM + 3, STEM_BOTTOM + 9)
    arms = [Segment(18, 36, STEM_BOTTOM + 6, STEM_BOTTOM + 6), Segment(45, 62, STEM_BOTTOM + 6, STEM_BOTTOM + 6)]
    marks = _read(segments=[_stem(20), _stem(40), _stem(60), _stem(80), *arms], curves=[_beam(20, 60)], chars=[three])
    assert [(m.units, m.tuplet) for m in marks] == [(4, 3), (4, 3), (4, 3), (8, 0)]


def test_bracketed_five_and_seven_make_quintuplets_and_septuplets():
    """Five sixteenths under a bracketed "5" and seven under a "7": each fills a quarter (5 and 7
    in the time of 4)."""
    line = STEM_BOTTOM + 6
    arms = [
        Segment(18, 36, line, line),
        Segment(45, 62, line, line),
        Segment(128, 156, line, line),
        Segment(165, 192, line, line),
    ]
    five = Char("5", 38, 43, STEM_BOTTOM + 3, STEM_BOTTOM + 9)
    seven = Char("7", 158, 163, STEM_BOTTOM + 3, STEM_BOTTOM + 9)
    quintuplet = [_stem(x) for x in (20, 30, 40, 50, 60)]
    septuplet = [_stem(x) for x in (130, 140, 150, 160, 170, 180, 190)]
    marks = _read(
        segments=[*quintuplet, *septuplet, *arms],
        curves=[_beam(20, 60), _beam(20, 60, level=1), _beam(130, 190), _beam(130, 190, level=1)],
        chars=[five, seven],
    )
    assert [(m.units, m.tuplet) for m in marks] == [(2, 5)] * 5 + [(2, 7)] * 7


def test_line_of_only_half_notes_reads_them_as_half_notes():
    """Half-note stems are half as long; with no other stem on the line they are still halves."""
    marks = _read(segments=[_stem(20, STEM_BOTTOM - 10), _stem(200, STEM_BOTTOM - 10)])
    assert [m.units for m in marks] == [16, 16]


def test_staff_without_stems_has_no_marks():
    assert _read(segments=[Segment(0, 500, TOP, TOP)]) == []


def _system(events, rhythm):
    return TabSystem(
        page=1,
        string_count=6,
        events=events,
        bars=[0.0, 100.0],
        start_x=0,
        end_x=100,
        char_width=6.0,
        source="engraved",
        rhythm=rhythm,
    )


def test_notated_bar_uses_printed_durations_and_rests():
    events = [TabEvent(x=10, string=1, fret=0), TabEvent(x=20, string=1, fret=2), TabEvent(x=60, string=1, fret=3)]
    rhythm = [RhythmMark(10, 4), RhythmMark(20, 4), RhythmMark(40, 8, is_rest=True), RhythmMark(60, 16)]
    stats = RhythmStats()
    measures = build_measures([_system(events, rhythm)], RhythmOptions(), [], None, stats)
    assert [(b.units, [n.fret for n in b.notes]) for b in measures[0].beats] == [(4, [0]), (4, [2]), (8, []), (16, [3])]
    assert (stats.notated, stats.estimated) == (1, 0)


def test_triplet_bar_sums_to_the_bar_and_keeps_the_written_lengths():
    events = [TabEvent(x=x, string=3, fret=f) for x, f in ((10, 9), (20, 11), (30, 9), (50, 7), (70, 5))]
    rhythm = [*(RhythmMark(x, 4, tuplet=3) for x in (10, 20, 30)), RhythmMark(50, 8), RhythmMark(70, 16)]
    stats = RhythmStats()
    measures = build_measures([_system(events, rhythm)], RhythmOptions(), [], None, stats)
    assert [(b.units, b.tuplet) for b in measures[0].beats] == [(4, 3)] * 3 + [(8, 0), (16, 0)]
    assert measures[0].units == 32 and (stats.notated, stats.estimated) == (1, 0)


def test_quintuplet_and_septuplet_bar_is_read_exactly():
    """A quintuplet and a septuplet of sixteenths (a quarter each) and a half note fill a 4/4 bar:
    the bar keeps the printed rhythm instead of an estimate."""
    xs = [10, 14, 18, 22, 26, 34, 38, 42, 46, 50, 54, 58, 70]
    events = [TabEvent(x=x, string=2, fret=i % 5) for i, x in enumerate(xs)]
    rhythm = [
        *(RhythmMark(x, 2, tuplet=5) for x in xs[:5]),
        *(RhythmMark(x, 2, tuplet=7) for x in xs[5:12]),
        RhythmMark(70, 16),
    ]
    stats = RhythmStats()
    measures = build_measures([_system(events, rhythm)], RhythmOptions(), [], None, stats)
    assert [(b.units, b.tuplet) for b in measures[0].beats] == [(2, 5)] * 5 + [(2, 7)] * 7 + [(16, 0)]
    assert measures[0].units == 32 and (stats.notated, stats.estimated) == (1, 0)


def test_tie_into_an_empty_bar_holds_the_notes_through_it():
    system = _system([TabEvent(x=10, string=1, fret=9)], [RhythmMark(10, 32)])
    system.bars, system.end_x, system.tied_bars = [0.0, 100.0, 200.0], 200, [100.0]
    measures = build_measures([system], RhythmOptions(), [])
    assert [(b.units, [(n.fret, n.tie) for n in b.notes]) for b in measures[1].beats] == [(32, [(9, True)])]


def test_stemless_single_note_is_a_whole_note():
    events = [TabEvent(x=10, string=2, fret=5)]
    measures = build_measures([_system(events, [RhythmMark(500, 4)])], RhythmOptions(), [])
    assert [(b.units, len(b.notes)) for b in measures[0].beats] == [(32, 1)]


def test_mismatching_notation_falls_back_to_spacing():
    events = [TabEvent(x=10, string=1, fret=0), TabEvent(x=50, string=1, fret=2)]
    stats = RhythmStats()
    measures = build_measures(
        [_system(events, [RhythmMark(10, 4), RhythmMark(50, 4)])], RhythmOptions(), [], None, stats
    )
    assert sum(b.units for b in measures[0].beats) == 32
    assert (stats.notated, stats.estimated) == (0, 1)


def test_stem_without_fret_ties_the_previous_notes():
    events = [TabEvent(x=10, string=2, fret=7), TabEvent(x=10, string=3, fret=5)]
    rhythm = [RhythmMark(10, 16), RhythmMark(50, 16)]  # second stem has no fret above it
    measures = build_measures([_system(events, rhythm)], RhythmOptions(), [])
    second = measures[0].beats[1]
    assert second.units == 16 and [(n.string, n.fret, n.tie) for n in second.notes] == [(2, 7, True), (3, 5, True)]


def test_tied_continuation_keeps_the_dynamic():
    """A stem-only tie is not re-struck: it keeps the note's velocity (else the score shows a
    dynamic change to the default f in the middle of the bar)."""
    events = [TabEvent(x=10, string=2, fret=7, velocity=79)]
    measures = build_measures([_system(events, [RhythmMark(10, 16), RhythmMark(50, 16)])], RhythmOptions(), [])
    assert [n.velocity for n in measures[0].beats[1].notes] == [79]


def _flag(x: float) -> Char:
    # Music-font glyph box reported about one em below the drawn flag (as in MuseScore PDFs).
    return Char("", x, x + 5, STEM_BOTTOM + 8, STEM_BOTTOM + 28)


def _dot(x: float) -> Char:
    return Char("", x, x + 3, STEM_TOP + 18, STEM_TOP + 38)


def test_flags_and_dots_with_offset_glyph_boxes():
    marks = _read(segments=[_stem(20), _stem(60), _stem(100, STEM_BOTTOM - 9)], chars=[_dot(24), _flag(60)])
    assert [m.units for m in marks] == [12, 4, 16]  # dotted quarter, flagged eighth, half


def test_stems_must_share_their_far_end():
    tick = Segment(200, 200, STEM_TOP + 10, STEM_BOTTOM + 12)  # e.g. end of a "P.M." line
    assert [m.x for m in _read(segments=[_stem(20), _stem(40), tick])] == [20, 40]


def test_lone_note_on_stemless_line_is_a_whole_note_when_part_has_rhythm():
    notated = _system([TabEvent(x=10, string=1, fret=0)], [RhythmMark(10, 32)])
    stemless = _system([TabEvent(x=40, string=2, fret=7)], [])
    stats = RhythmStats()
    measures = build_measures([notated, stemless], RhythmOptions(), [], None, stats)
    assert (stats.notated, stats.estimated) == (2, 0)
    assert [b.units for b in measures[1].beats] == [32]


def test_stems_of_the_staff_above_are_not_taken():
    """Staves printed close together: the stems hanging from the staff above end two spaces or
    more over this one. They are more than this staff's own, yet its own (starting 2/3 of a space
    under it) are its rhythm."""
    above = [Segment(x, x, TOP - 45, TOP - 25) for x in (30, 60, 90)]  # their ends 2.5 spaces up
    marks = _read(segments=[*above, _stem(40), _stem(80)])
    assert [m.x for m in marks] == [40, 80]


def test_bars_whose_rhythm_is_estimated_are_named_for_review():
    """A bar whose drawn rhythm cannot be read (three quarters in 4/4) falls back to the spacing of
    its notes: the report names it, so it can be checked before the playback is trusted."""
    from app.converter import ConversionOptions, convert
    from tests.pdf_factory import rhythm_tab_pdf

    def quarters(string, frets):
        return [("4", string, fret) for fret in frets]

    pdf = rhythm_tab_pdf([quarters(1, [0, 3, 5, 7]), quarters(2, [1, 3, 5]), quarters(1, [0, 3, 5, 7])])
    report = convert(pdf, ConversionOptions()).report
    track = report["tracks"][0]
    assert (track["rhythm_from_notation"], track["rhythm_estimated"]) == (2, 1)
    assert track["rhythm_estimated_bars"] == [2]
    assert "estimado pelo espaçamento das notas no compasso 2: confira-o" in " ".join(report["warnings"])


def test_estimated_bars_follow_the_bars_as_played():
    """With the repeats written out, the bars named are the ones the player shows; a tab with no
    printed rhythm lists every bar but warns only once (everything is estimated)."""
    from app.converter import ConversionOptions, convert
    from tests.pdf_factory import ascii_tab_pdf
    from tests.test_repeats import TAB

    report = convert(ascii_tab_pdf([TAB]), ConversionOptions(expand_repeats=True)).report
    assert report["tracks"][0]["rhythm_estimated_bars"] == [1, 2, 3, 4]
    assert not any("confira-o" in w for w in report["warnings"])


def test_an_estimated_bar_in_a_kept_repeat_says_how_often_it_plays():
    """Where the file keeps its repeats, an estimated bar inside one says it comes round again;
    written out, every pass is a bar of its own and there is nothing to add."""
    from app.converter import ConversionOptions, convert
    from tests.pdf_factory import ascii_tab_pdf
    from tests.test_repeats import TAB  # bar 1 played 3 times, then bar 2

    kept = convert(ascii_tab_pdf([TAB]), ConversionOptions()).report["tracks"][0]
    assert kept["rhythm_estimated_passes"] == [{"bar": 1, "plays": 3, "endings": []}]
    written = convert(ascii_tab_pdf([TAB]), ConversionOptions(expand_repeats=True)).report["tracks"][0]
    assert written["rhythm_estimated_passes"] == []


def test_the_warning_names_the_passes_and_the_voltas():
    from collections import Counter

    from app.converter import _flag_estimated_rhythm
    from app.model import Score, ScoreBeat, ScoreMeasure
    from app.repeats import playback_order

    def bar(**kwargs):
        return ScoreMeasure([ScoreBeat(32)], rhythm_estimated=True, **kwargs)

    # |: 1 | 2 |1. 3 :|2. 4 |  →  heard 1 2 3 1 2 4
    measures = [bar(repeat_open=True), bar(), bar(endings=(1,), repeat_times=2), bar(endings=(2,))]
    measures[0].rhythm_estimated = False
    score = Score(6, [64] * 6, measures, 4, 4)
    report = {"rhythm_from_notation": 1, "warnings": []}
    _flag_estimated_rhythm(score, report, Counter(playback_order(measures)), measures)
    assert report["rhythm_estimated_bars"] == [2, 3, 4]
    assert report["rhythm_estimated_passes"] == [
        {"bar": 2, "plays": 2, "endings": []},
        {"bar": 3, "plays": 1, "endings": [1]},
        {"bar": 4, "plays": 1, "endings": [2]},
    ]
    assert report["warnings"][0].endswith(
        "Com as repetições: compasso 2 (toca 2 vezes); compasso 3 (volta 1); compasso 4 (volta 2)."
    )


def test_a_number_under_the_beam_of_as_many_notes_is_their_tuplet():
    """MuseScore prints a beamed tuplet's number without a bracket: a "3" under three beamed
    eighths makes them a triplet; the quarter after them is not part of it."""
    three = Char("3", 38, 43, STEM_BOTTOM + 3, STEM_BOTTOM + 9)
    marks = _read(segments=[_stem(20), _stem(40), _stem(60), _stem(80)], curves=[_beam(20, 60)], chars=[three])
    assert [(m.units, m.tuplet) for m in marks] == [(4, 3), (4, 3), (4, 3), (8, 0)]
