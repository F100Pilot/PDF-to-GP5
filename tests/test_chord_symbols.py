"""Chord symbols printed above an engraved tab ("Am", "G/B"): chord names in the GP5."""

import io

import guitarpro as gp

from app.extract.bar_signs import chord_symbols
from app.extract.pdf_reader import Char, Page
from app.gp5_writer import SongInfo, write_gp5
from app.model import Score, ScoreBeat, ScoreMeasure, ScoreNote
from app.tunings import TUNINGS

TOP = 100.0


def _word(text: str, x: float, font: str = "Helvetica") -> list[Char]:
    return [Char(ch, x + 6 * i, x + 6 * i + 5, TOP - 30, TOP - 22, font) for i, ch in enumerate(text) if ch != " "]


def test_chord_symbols_and_what_is_not_one():
    words = [
        ("Am", 100),
        ("G/B", 150),
        ("C#m7b5", 200),
        ("Gsus4", 260),
        ("Bbmaj7", 320),
        ("F♯m", 380),
        ("D.S.", 430),  # navigation, not a chord
        ("rit.", 480),
        ("Chorus", 520),
        ("E", 580),
    ]
    chars = [c for text, x in words for c in _word(text, x)]
    chars += _word("A", 620, "Helvetica-Bold")  # a rehearsal mark
    chars += _word("Em", 660) + _word("D", 678)  # "Em D": two chords one word apart
    found = chord_symbols(Page(1, 800, 600, chars, [], []), TOP, 0, 760, 10.0)
    assert found == [
        (100, "Am"),
        (150, "G/B"),
        (200, "C#m7b5"),
        (260, "Gsus4"),
        (320, "Bbmaj7"),
        (380, "F#m"),
        (580, "E"),
        (660, "Em"),
        (678, "D"),
    ]


def test_a_chord_name_is_written_with_the_frets_played_as_its_diagram():
    notes = [ScoreNote(s, f, chord="Am") for s, f in ((5, 0), (4, 2), (3, 2), (2, 1), (1, 0))]
    measure = ScoreMeasure([ScoreBeat(32, notes)], time_signature=(4, 4))
    data = write_gp5(Score(6, list(TUNINGS["standard"]), [measure], 4, 4), SongInfo())
    chord = gp.parse(io.BytesIO(data)).tracks[0].measures[0].voices[0].beats[0].effect.chord
    assert (chord.name, chord.strings, chord.firstFret) == ("Am", [0, 1, 2, 2, 0, -1], 1)


def test_a_pdf_with_chord_names_puts_them_on_the_notes_under_them():
    from app.converter import ConversionOptions, convert
    from tests.pdf_factory import engraved_tab_pdf

    bars = [[(5, 0), (4, 2), (3, 2), (2, 1)], [(6, 0), (5, 2), (4, 0), (3, 0)]]
    words = [(0, 86, "Am", "Helvetica", 8), (0, 326, "G/B", "Helvetica", 8)]
    result = convert(engraved_tab_pdf([bars], words=words), ConversionOptions())
    song = gp.parse(io.BytesIO(result.gp5))
    named = [
        (bar, index, beat.effect.chord.name)
        for bar, measure in enumerate(song.tracks[0].measures, start=1)
        for index, beat in enumerate(measure.voices[0].beats)
        if beat.effect.chord
    ]
    assert named == [(1, 0, "Am"), (2, 0, "G/B")]


def test_an_arpeggio_fills_in_the_chord_shape_until_the_next_symbol():
    """ "Am" over the first note of an arpeggio: the diagram has every string the arpeggio plays
    until "G" (and only those: what comes after "G" is G's)."""
    arpeggio = [ScoreBeat(8, [ScoreNote(s, f)]) for s, f in ((5, 0), (4, 2), (3, 2), (2, 1))]
    arpeggio[0].notes[0].chord = "Am"
    arpeggio[3].notes[0].chord = "G"
    data = write_gp5(
        Score(6, list(TUNINGS["standard"]), [ScoreMeasure(arpeggio, time_signature=(4, 4))], 4, 4), SongInfo()
    )
    beats = gp.parse(io.BytesIO(data)).tracks[0].measures[0].voices[0].beats
    assert [(b.effect.chord.name, b.effect.chord.strings) for b in beats if b.effect.chord] == [
        ("Am", [-1, -1, 2, 2, 0, -1]),
        ("G", [-1, 1, -1, -1, -1, -1]),
    ]


def test_a_shape_up_the_neck_is_drawn_from_its_lowest_fret():
    notes = [ScoreNote(s, f, chord="Bm") for s, f in ((5, 7), (4, 9), (3, 9), (2, 8))]
    measure = ScoreMeasure([ScoreBeat(32, notes)], time_signature=(4, 4))
    data = write_gp5(Score(6, list(TUNINGS["standard"]), [measure], 4, 4), SongInfo())
    chord = gp.parse(io.BytesIO(data)).tracks[0].measures[0].voices[0].beats[0].effect.chord
    assert chord.firstFret == 7
