"""Tests for the chunking helpers, on short made-up text."""

import pytest

from scripts.chunking import (
    MAX_CHARS,
    Correction,
    EditorNote,
    Line,
    Skip,
    add_editor_notes,
    correct,
    join_hyphenated,
    make_chunks,
    remove_page_number,
    remove_skipped,
    spans_to_lines,
)

BODY, SMALL, MARKER, TITLE = 11.5, 9.1, 7.0, 18.0


def texts(lines):
    return [line.text for line in lines]


def test_fused_footnote_marker_is_separated():
    spans = [("Paid in cakes", BODY, False), ("b", MARKER, False), (" on Mondays\n", BODY, False)]
    assert texts(spans_to_lines(spans, 20)) == ["Paid in cakes [note b] on Mondays"]


def test_ordinal_is_not_a_footnote_marker():
    spans = [("The 13", BODY, False), ("th", MARKER, False), (" cake", BODY, False)]
    assert texts(spans_to_lines(spans, 20)) == ["The 13th cake"]


def test_marker_in_a_chapter_title_is_separated():
    spans = [("CAKE", TITLE, True), ("b", 10.1, True), ("\n", TITLE, True)]
    assert texts(spans_to_lines(spans, 20)) == ["CAKE [note b]"]


def test_single_letter_in_footnote_text_is_not_a_marker():
    spans = [("Cut ", SMALL, False), ("i", SMALL, False), ("nto slices", SMALL, False)]
    assert texts(spans_to_lines(spans, 20)) == ["Cut into slices"]


def test_page_number_line_is_removed():
    assert texts(remove_page_number([Line("10", 20), Line("10", 20), Line("Cakes", 20)])) == [
        "10", "Cakes"]


def test_missing_page_number_stops_the_build():
    with pytest.raises(ValueError, match="page"):
        remove_page_number([Line("99", 20)])


def test_word_split_at_a_hyphen_is_joined_across_pages():
    lines = join_hyphenated([Line("the tea-", 20), Line("time rule applies", 21)])
    assert lines == [Line("the tea-time", 20), Line("rule applies", 21)]


def test_skipped_lines_are_removed():
    skips = [Skip(20, "Flavour", "Lemon", "table")]
    lines = [Line("Keep", 20), Line("Flavour Price", 20), Line("Lemon 5", 20), Line("End", 20)]
    assert texts(remove_skipped(lines, skips)) == ["Keep", "End"]


def test_skip_that_matches_nothing_stops_the_build():
    with pytest.raises(ValueError, match="Flavour"):
        remove_skipped([Line("Keep", 20)], [Skip(20, "Flavour", "Lemon", "table")])


def test_missing_multiplication_sign_is_restored_even_across_lines():
    lines = [Line("(cakes x 130%", 20), Line("130% x number)", 20), Line("130% 130%", 21)]
    fixed = correct(lines, [Correction(20, "130%", "130% x number", "sign lost")])
    assert texts(fixed) == ["(cakes x 130% x", "130% x number)", "130% 130%"]


@pytest.mark.parametrize("text", ["150% x 130%", "150% 130% and 150% 130%", "1150% 130%"])
def test_correction_that_does_not_match_exactly_once_stops_the_build(text):
    with pytest.raises(ValueError, match="150%"):
        correct([Line(text, 20)], [Correction(20, "150%", "130%", "sign lost")])


def chapter(*body):
    return [Line("7", 20, TITLE, True), Line("CAKE", 20, TITLE, True),
            Line("(Rule 1)", 20, BODY, True), *body]


def test_chunks_carry_chapter_section_and_pages():
    chunks = make_chunks(chapter(
        Line("A. Slices", 20, BODY, True), Line("One each.", 20),
        Line("B. Seconds", 20, BODY, True), Line("None.", 21)))
    assert [(c.heading, c.text) for c in chunks] == [
        ("7. CAKE > A. Slices", "(Rule 1)\nOne each."), ("7. CAKE > B. Seconds", "None.")]
    assert chunks[0].pages == [{"printed_page": 10, "pdf_page": 20}]


def test_rule_that_crosses_a_page_stays_whole():
    chunks = make_chunks(chapter(
        Line("A. Slices", 20, BODY, True), Line("Each person gets", 20), Line("one slice.", 21)))
    assert len(chunks) == 1
    assert chunks[0].text.endswith("Each person gets\none slice.")
    assert [page["pdf_page"] for page in chunks[0].pages] == [20, 21]


def test_pages_include_the_page_of_the_heading_and_its_footnote():
    chunks = make_chunks(chapter(
        Line("A. Slices", 20, BODY, True), Line("One each.", 20),
        Line("B. Seconds [note b]", 20, BODY, True), Line("[note b] Rarely.", 20, SMALL),
        Line("None.", 21), Line("Ask again tomorrow.", 22)))
    pages = [[page["pdf_page"] for page in chunk.pages] for chunk in chunks]
    assert pages == [[20], [20, 21], [22]]
    assert chunks[1].text == "None.\nNote b: Rarely."


def test_footnote_goes_with_the_text_that_uses_it():
    chunks = make_chunks(chapter(
        Line("A. Slices [note b]", 20, BODY, True), Line("Slices = cakes [note c] x 8", 20),
        Line("[note b] Small ones", 20, SMALL), Line("only.", 20, SMALL),
        Line("[note c] Not pies.", 20, SMALL),
        Line("B. Seconds", 21, BODY, True), Line("None.", 21)))
    assert chunks[0].heading == "7. CAKE > A. Slices"
    assert chunks[0].text == (
        "(Rule 1)\nSlices = cakes x 8\nNote b: Small ones only.\nNote c: Not pies.")
    assert "Note" not in chunks[1].text


def test_long_section_splits_between_numbered_items_and_two_pages_at_most():
    items = [Line(f"{n}. " + "x" * 400, 20 + n // 4) for n in range(1, 13)]
    chunks = make_chunks(chapter(Line("A. Slices", 20, BODY, True), *items))
    assert len(chunks) > 1
    for chunk in chunks:
        assert len(chunk.text) <= MAX_CHARS
        assert len(chunk.pages) <= 2
    assert all(chunk.text[0].isdigit() for chunk in chunks[1:])


def test_editor_note_goes_after_its_line():
    lines = [Line("Cake is free.", 20), Line("(cake x 2)", 20), Line("Tea is free.", 20)]
    noted = add_editor_notes(lines, [EditorNote(20, "(cake x 2)", "Free, or double?")])
    assert [line.text for line in noted] == [
        "Cake is free.", "(cake x 2)", "[editor: Free, or double?]", "Tea is free."]


def test_editor_note_without_its_line_stops_the_build():
    with pytest.raises(ValueError, match="cake"):
        add_editor_notes([Line("Tea", 20)], [EditorNote(20, "(cake x 2)", "Free?")])
