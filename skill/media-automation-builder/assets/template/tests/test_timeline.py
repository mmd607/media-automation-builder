import pytest

from mediakit.config import FIELDS, LISTS
from mediakit.page import mark, slides, words
from mediakit.timeline import build_scenes, caption_times, crowded, read_srt, split_caption, write_srt


def item(**kw):
    return {**{f: [] if f in LISTS else "" for f in FIELDS}, "title": "A short title", "language": "en", **kw}


def test_scenes_fill_the_wanted_time_without_gaps():
    s = build_scenes(item(points=["A :: b", "C :: d"], stat="5", cta="Go"), 20)
    assert [x.kind for x in s] == ["title", "points", "stat", "end"]
    assert s[0].start == 0 and s[-1].end == pytest.approx(20, abs=0.01)
    assert all(a.end == b.start for a, b in zip(s, s[1:]))


def test_long_text_gets_more_time_than_asked():
    s = build_scenes(item(points=["word " * 40]), 5)
    assert s[-1].end > 14 and not crowded(item(points=["word " * 40]), s)


def test_a_picture_stays_long_enough_to_be_looked_at():
    s = build_scenes(item(image="a.png"), 4)
    assert s[1].kind == "media" and s[1].end - s[1].start >= 4


def test_scene_outlasts_its_narration():
    s = build_scenes(item(stat="5"), 4, spoken=[6.0, 1.0])
    assert s[0].end - s[0].start == pytest.approx(6.6) and s[1].end - s[1].start >= 2.2


def test_recording_sets_the_exact_length_and_crowding_is_reported():
    i = item(points=["word " * 40])
    s = build_scenes(i, 20, total=5)
    assert s[-1].end == pytest.approx(5, abs=0.01) and crowded(i, s)


@pytest.mark.parametrize("text", ["Four models are compared on the same held out views.",
                                  "یک شبکه یاد می‌گیرد، دهان و صدا به هم می‌خورند یا نه؛ و همین کافی است.", "one", "x" * 60 + " y"])
def test_caption_split_keeps_every_word(text):
    parts = split_caption(text)
    assert " ".join(parts) == text
    assert all(len(p) <= 42 or " " not in p for p in parts)


def test_caption_split_has_no_orphan():
    assert min(map(len, split_caption("Four models are compared on the same held out views."))) > 18


def test_captions_cover_the_speech(tmp_path):
    c = caption_times("First phrase here, second phrase follows it now, and a third.", 2, 6)
    assert c[0][0] == 2 and c[-1][1] == pytest.approx(8) and all(a[1] == b[0] for a, b in zip(c, c[1:]))
    write_srt(c, tmp_path / "a.srt")
    assert read_srt(tmp_path / "a.srt") == [(pytest.approx(a), pytest.approx(b), t) for a, b, t in c]


def test_srt_from_windows_and_rubbish(tmp_path):
    f = tmp_path / "a.srt"
    f.write_bytes("\ufeff1\r\n00:00:01,5 --> 00:01:02.250\r\n<i>one</i>\r\ntwo\r\n\r\n".encode())
    assert read_srt(f) == [(1.5, 62.25, "one two")]
    f.write_text("hello")
    with pytest.raises(ValueError, match="no captions"):
        read_srt(f)


def test_markup_is_escaped():
    assert mark("a *b* <script>") == 'a <em class="keep">b</em> &lt;script&gt;'
    assert mark("*a long highlighted phrase*").startswith("<em>a")
    assert mark("2 * 3 * 4") == "2 * 3 * 4"
    assert "<b>" not in words("*<b>* x") and words("*می‌زند؟*").count("word") == 1


def test_word_spans_keep_spaces():
    import re
    assert re.sub("<[^>]+>", "", words("Vector *from scratch* now, *x*!")) == "Vector from scratch now, x!"


def test_persian_counter():
    s = slides(item(language="fa", points=["a", "b"], cta="c"))
    assert [x["counter"] for x in s][-1] == "۴ از ۴"
