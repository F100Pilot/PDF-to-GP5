"""rit. / rall. / accel.: read above an engraved tab, played as a tempo change on every beat."""

import io

import guitarpro as gp

from app.converter import _gradual_tempos, _tidy_navigation
from app.extract.bar_signs import gradual_tempo_marks
from app.extract.pdf_reader import Char, Page, Segment
from app.gp5_writer import SongInfo, write_gp5
from app.model import Score, ScoreBeat, ScoreMeasure, ScoreNote, TabEvent, TabSystem
from app.rhythm import RhythmOptions, RhythmStats, build_measures
from app.tunings import TUNINGS

SPACING = 10.0
TOP = 100.0


def _word(text: str, x: float, y: float = TOP - 30) -> list[Char]:
    return [Char(ch, x + 6 * i, x + 6 * i + 5, y, y + 8) for i, ch in enumerate(text) if ch != " "]


def test_rit_reaches_the_end_of_its_dashed_line_and_a_tempo_is_read():
    dashes = [Segment(x, x + 4, TOP - 26, TOP - 26) for x in (130, 140, 150, 160)]
    far = Segment(260, 264, TOP - 26, TOP - 26)  # another line further on: not this one's
    chars = _word("rit.", 100) + _word("a tempo", 300) + _word("accel.", 400) + _word("spirit", 500)
    page = Page(1, 800, 600, chars, [*dashes, far], [])
    marks = gradual_tempo_marks(page, TOP, 0, 700, SPACING)
    assert marks == [(100, 164, "rit"), (300, 341, "a tempo"), (400, 435, "accel")]


def _system(gradual):
    events = [TabEvent(x=x, string=1, fret=3) for x in (10, 110, 210, 310)]
    return TabSystem(
        page=1,
        string_count=6,
        events=events,
        bars=[0.0, 100.0, 200.0, 300.0, 400.0],
        start_x=0,
        end_x=400,
        char_width=6.0,
        source="engraved",
        gradual_tempos=gradual,
    )


def test_the_bars_a_rit_runs_through_are_marked():
    system = _system([(120, 260, "rit"), (305, 305, "a tempo")])
    measures = build_measures([system], RhythmOptions(), [], None, RhythmStats())
    assert [(m.gradual, m.a_tempo) for m in measures] == [(None, False), ("rit", False), ("rit", False), (None, True)]


def _bars(count, **marks):
    measures = [
        ScoreMeasure([ScoreBeat(8, [ScoreNote(1, 3)]) for _ in range(4)], time_signature=(4, 4)) for _ in range(count)
    ]
    for name, bars in marks.items():
        for bar in bars:
            setattr(measures[bar - 1], name, "rit" if name == "gradual" else True)
    return [Score(6, list(TUNINGS["standard"]), measures, 4, 4)]


def test_a_rit_slows_down_beat_by_beat_to_the_tempo_printed_after_it():
    scores = _bars(4, gradual=[2, 3])
    scores[0].measures[3].tempo = 90
    found = _gradual_tempos(scores, 120)
    bars = scores[0].measures
    assert bars[1].tempo is None and bars[1].tempo_steps == [(8, 116), (16, 112), (24, 109)]
    assert bars[2].tempo == 105 and bars[2].tempo_steps == [(8, 101), (16, 98), (24, 94)]
    assert bars[3].tempo == 90
    assert found == [{"bar": 2, "through": 3, "kind": "rit", "start": 120, "end": 90}]


def test_without_a_printed_tempo_a_rit_ends_three_quarters_slower_and_a_tempo_goes_back():
    scores = _bars(4, gradual=[2], a_tempo=[4])
    found = _gradual_tempos(scores, 100)
    bars = scores[0].measures
    assert bars[1].tempo_steps == [(8, 94), (16, 88), (24, 81)]
    assert bars[2].tempo == 75 and bars[3].tempo == 100
    assert found == [{"bar": 2, "through": 3, "kind": "rit", "start": 100, "end": 75}]
    _tidy_navigation(scores, 100)  # the tempo after the steps counts: 75 and 100 are real changes
    assert (bars[2].tempo, bars[3].tempo) == (75, 100)


def test_tempo_steps_are_written_on_the_beat_where_they_fall():
    measure = ScoreMeasure(
        [ScoreBeat(16, [ScoreNote(1, 3)]), ScoreBeat(8, [ScoreNote(1, 5)]), ScoreBeat(8, [ScoreNote(1, 7)])],
        time_signature=(4, 4),
        tempo=120,
        tempo_steps=[(8, 110), (16, 100), (24, 90)],
    )
    data = write_gp5(Score(6, list(TUNINGS["standard"]), [measure], 4, 4), SongInfo(tempo=120))
    beats = gp.parse(io.BytesIO(data)).tracks[0].measures[0].voices[0].beats
    tempos = [b.effect.mixTableChange.tempo.value if b.effect.mixTableChange else None for b in beats]
    # 110 falls inside the half note: on the next beat, where 100 then replaces it.
    assert tempos == [120, 100, 90]


def test_a_repeated_bar_with_a_rit_starts_again_at_its_own_tempo():
    """Written out, the second time through a bar that slows down starts at the tempo it started
    at the first time, not at the slow tempo it ended on."""
    from app.converter import _expand_repeats

    scores = _bars(1)
    scores[0].measures[0].tempo_steps = [(16, 90)]
    _expand_repeats(scores, [{"_lyrics": []}], [0, 0], 120)
    bars = scores[0].measures
    assert [(m.tempo, m.tempo_steps) for m in bars] == [(None, [(16, 90)]), (120, [(16, 90)])]


def test_a_pdf_with_rit_and_a_tempo_plays_them():
    """End to end: "rit." over bar 2 and "a tempo" over bar 4 of a PDF at 100 BPM."""
    from app.converter import ConversionOptions, convert
    from tests.pdf_factory import engraved_tab_pdf

    bars = [[(1, 3), (1, 5), (1, 7), (1, 5)] for _ in range(4)]
    words = [(0, 190, "rit.", "Helvetica-Oblique", 7), (0, 425, "a tempo", "Helvetica-Oblique", 7)]
    result = convert(engraved_tab_pdf([bars], heading=("Song", "Me", 100), words=words), ConversionOptions())
    assert result.report["tempo_changes"] == [{"bar": 2, "tempo": "rit. 100→75"}, {"bar": 4, "tempo": 100}]
    song = gp.parse(io.BytesIO(result.gp5))
    tempos = [
        (number, beat.effect.mixTableChange.tempo.value)
        for number, measure in enumerate(song.tracks[0].measures, start=1)
        for beat in measure.voices[0].beats
        if beat.effect.mixTableChange and beat.effect.mixTableChange.tempo
    ]
    assert tempos == [(2, 94), (2, 88), (2, 81), (3, 75), (4, 100)]
