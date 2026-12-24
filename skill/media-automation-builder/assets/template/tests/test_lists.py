import pytest

from mediakit.config import STYLES, Problems, contrast, load_recipe

POSTER = "outputs: [{template: poster, formats: [square]}]\n"
INTRO = "outputs: [{template: intro, formats: [square]}]\n"


def faults(project):
    with pytest.raises(Problems) as e:
        project.load()
    return "\n".join(e.value.items)


@pytest.mark.parametrize("encoding,text", [
    ("utf-8-sig", "id,title\na,سلام\n"), ("utf-8", "id;title\r\na;سلام\r\n"), ("utf-8", "id\ttitle\na\tسلام\n")])
def test_excel_variants(project, encoding, text):
    _, items = project.recipe(POSTER).items(text, encoding).load()
    assert [(i["id"], i["title"]) for i in items] == [("a", "سلام")]


def test_legacy_encoding_is_explained(project):
    project.recipe(POSTER).items("id,title\na,سلام\n", "cp1256")
    assert "CSV UTF-8" in faults(project)


def test_all_faults_are_reported_together(project):
    project.recipe(POSTER).items("id,title,image,colour\na,One,missing.png,\nA,Two,,\nx/y,,,\n")
    text = faults(project)
    for part in ("unknown column colour", "image not found", "used twice", "letters, digits", "title is empty"):
        assert part in text


def test_unquoted_comma_is_not_lost(project):
    project.recipe(POSTER).items("id,title\na,One, two\n")
    assert "row 2 has more cells" in faults(project)


@pytest.mark.parametrize("name", ["con", "../a", "a b", "a.b", ""])
def test_unsafe_ids(project, name):
    project.recipe(POSTER).items(f"id,title\n{name},T\n")
    assert "id is used in file names" in faults(project)


@pytest.mark.parametrize("extra,message", [
    ("tehme: {style: night}\n", "unknown setting 'tehme'"), ("theme: {stile: night}\n", "unknown setting 'theme.stile'"),
    ("theme: {style: neon}\n", "theme.style"), ("theme: {text: '#0B111E'}\n", "contrast"), ("theme: {accent: red}\n", "quoted colour"),
    ("video: {fps: 500}\n", "video.fps"), ("video: {fps: true}\n", "video.fps"), ("video: {fps: 29.5}\n", "whole number"),
    ("video: {voice: piper}\n", "voice_model"), ("video: {music: no.mp3}\n", "file not found"), ("out: .\n", "inside the project"), ("out: ..\n", "inside the project"),
    ("brand: {logo: no.png}\n", "file not found")])
def test_recipe_faults(project, extra, message):
    project.recipe(POSTER + extra)
    with pytest.raises(Problems, match=message):
        load_recipe(project.root / "recipe.yaml")


def test_outputs_faults(project):
    project.recipe("outputs: [{template: poster, formats: [square, square, a4]}, {template: film, formats: [square]}]\n")
    with pytest.raises(Problems) as e:
        load_recipe(project.root / "recipe.yaml")
    text = str(e.value)
    assert "listed twice" in text and "unknown format 'a4'" in text and "template must be" in text


def test_built_in_styles_are_readable():
    assert contrast("#000000", "#FFFFFF") == pytest.approx(21)
    for s in STYLES.values():
        assert contrast(s["text"], s["background"]) >= 7 and contrast(s["accent"], s["background"]) >= 4.5


def test_narration_must_match_scenes(project):
    project.recipe(INTRO).items("id,title,stat,narration\na,T,5,only one\n")
    assert "narration has 1 parts, but the video has 2 scenes: title, stat" in faults(project)


def test_carousel_needs_points(project):
    project.recipe("outputs: [{template: carousel, formats: [square]}]\n").items("id,title\na,T\n")
    assert "carousel needs points" in faults(project)
