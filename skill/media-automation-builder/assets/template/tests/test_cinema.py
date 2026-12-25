"""Film look, cinematic layouts and the edit."""
import json
import wave

import numpy as np
import pytest
from PIL import Image, ImageDraw

from mediakit import cinema, cut, film
from mediakit.config import GRADE_NAMES, LOOKS, Problems
from mediakit.media import probe


def scene(path, size=(1000, 1250)):
    """A bright sky, a dark hill and a dark round subject standing in front of the sky."""
    w, h = size
    y = np.linspace(0, 1, h)[:, None, None]
    a = np.array([150, 185, 215]) * (1 - y * 0.25) * np.ones((h, w, 1))
    im = Image.fromarray(a.astype(np.uint8))
    d = ImageDraw.Draw(im)
    d.ellipse((w * .25, h * .3, w * .75, h * .7), fill=(120, 40, 30))
    d.rectangle((0, h * .8, w, h), fill=(40, 50, 30))
    im.save(path)


@pytest.mark.parametrize("grade", GRADE_NAMES)
def test_grade_keeps_order_and_range(grade):
    ramp = np.repeat(np.linspace(0, 1, 200, dtype=np.float32)[None, :, None], 3, axis=2)
    out = film.encoded(film.colour(film.linear(ramp), grade)) @ film.LUMA
    assert np.all(np.diff(out[0]) >= -1e-4) and out.min() >= 0
    assert 0.35 < out[0, 100] < 0.60 and 0.78 < out[0, -1] <= 1.0      # middle stays in the middle; faded has the dullest white


def test_silver_is_without_colour_and_grain_repeats():
    a = np.random.default_rng(0).random((60, 60, 3)).astype(np.float32)
    one, two = film.develop(a, "silver", 1, 5), film.develop(a, "silver", 1, 5)
    assert np.array_equal(one, two) and not np.array_equal(one, film.develop(a, "silver", 1, 6))
    assert np.ptp(film.develop(a, "silver", 0), axis=2).max() < 0.05


def test_grain_tiles_have_no_seam():
    g = film.grain((200, 200), 3, 10.8, tile=True).mean(axis=2)
    assert np.abs(g[0] - g[-1]).mean() < 1.3 * np.abs(g[100] - g[101]).mean()


def test_cube_matches_the_picture_look(tmp_path):
    lines = film.write_cube("dusk", tmp_path / "x.cube", 5).read_text().splitlines()
    assert lines[0] == "LUT_3D_SIZE 5" and len(lines) == 126
    red = np.array([[[1, 0, 0]]], np.float32)                           # red is the fastest index
    want = film.GRADES["dusk"]["black"] + film.encoded(film.colour(film.linear(red), "dusk")) * (1 - film.GRADES["dusk"]["black"])
    assert np.allclose([float(x) for x in lines[5].split()], want[0, 0], atol=1e-4)


def test_burn_makes_light_letters_readable_and_leaves_the_rest():
    bright = np.full((400, 300, 3), 0.75, np.float32)
    bright[300:, ::2] = 0.1                                             # busy: dark letters are no option
    out, ink = cinema.burn(bright, "bottom", 0.25)
    lum = film.linear(out[300:]) @ film.LUMA
    assert ink == "light" and 1.0 / (np.percentile(lum, 94) + 0.05) >= 4.5
    assert np.allclose(out[:100], bright[:100], atol=2e-3)
    assert cinema.burn(np.full((400, 300, 3), 0.9, np.float32), "top", 0.3)[1] == "dark"


def test_cutout_finds_the_subject(tmp_path):
    scene(tmp_path / "a.png")
    a, _ = film.crop(tmp_path / "a.png", (400, 500))
    m = cinema.cutout(a, "15 22 85 78")
    assert m[250, 200] > 0.9 and m[60, 200] < 0.1 and m[250, 30] < 0.1


def test_cutout_refuses_what_would_look_wrong(tmp_path):
    scene(tmp_path / "a.png")
    a, _ = film.crop(tmp_path / "a.png", (400, 500))
    with pytest.raises(cinema.MediaError, match="upper edge"):          # only sky in the box
        cinema.cutout(a, "5 5 95 25")
    tall = np.concatenate([a[200:300], a[200:]])                        # the subject touches the top
    with pytest.raises(cinema.MediaError, match="no room for a title"):
        cinema.cutout(tall, "15 10 85 78")


def test_crop_survives_rounding(tmp_path):
    for w, h in ((594, 594), (774, 581), (1000, 1249), (333, 777)):
        Image.new("RGB", (w, h)).save(tmp_path / "a.png")
        for size in ((1080, 1920), (1280, 640), (1920, 1080)):
            for focus in ((0, 0), (1, 1), (0.5, 0.37)):
                assert film.crop(tmp_path / "a.png", size, focus)[0].shape == (size[1], size[0], 3)


def test_every_look_in_tall_and_wide(project):
    scene(project.root / "assets" / "scene.png")
    project.recipe("outputs: [{template: cinema, formats: [portrait, landscape, github]}]\n").items(
        "id,title,subtitle,image,look,subject,credits,language\n" + "".join(
            f"{k},Red / Hill,A short line,assets/scene.png,{k},15 22 85 78,Place :: Somewhere,en\n" for k in LOOKS if k != "behind")
        + "fa,تپهٔ سرخ,یک خط کوتاه,assets/scene.png,onesheet,,مکان :: جایی,fa\n")
    assert project.run("render") == 0
    assert Image.open(project.root / "out" / "ink" / "ink-cinema-landscape.png").size == (1920, 1080)


def test_title_goes_behind_the_subject(project):
    scene(project.root / "assets" / "scene.png")
    project.recipe("cinema: {look: behind, grain: 0}\noutputs: [{template: cinema, formats: [portrait]}]\n").items(
        "id,title,image,subject\na,HILLSIDE,assets/scene.png,15 22 85 78\n")
    assert project.run("render") == 0
    a = np.asarray(Image.open(project.root / "out" / "a" / "a-cinema-portrait.png").convert("RGB")).astype(int)
    letters = (a.min(axis=2) > 215) | (a.max(axis=2) < 32)
    rows = np.where(letters[:900].any(axis=1))[0]
    assert len(rows) and rows.max() > 410                               # reaches below the top of the subject
    assert not letters[480:900, 440:640].any()                          # and is covered by it


def test_mistakes_are_explained(project):
    project.recipe("cinema: {look: neon}\noutputs: [{template: cinema, formats: [square]}]\n").items("id,title\na,A\n")
    with pytest.raises(Problems) as e:
        project.load()
    assert "onesheet" in str(e.value)
    project.recipe("outputs: [{template: cinema, formats: [square]}, {template: edit, formats: [square]}]\n").items(
        "id,title,image,look,focus,subject,shots\na,A,assets/photo.jpg,behind,50,80 0 20 100,assets/photo.jpg | nothing.jpg\nb,B,,behind,,,\n")
    with pytest.raises(Problems) as e:
        project.load()
    for part in ("focus must be 2", "subject must be 4", "3 to 40", "nothing.jpg", "needs a photograph", "needs 'subject'"):
        assert part in str(e.value), part


def pulse(path, seconds=16, bpm=100, first=0.3):
    rate = 22050
    t = np.arange(int(rate * seconds)) / rate
    x = 0.05 * np.sin(2 * np.pi * 110 * t)
    for b in np.arange(first, seconds, 60 / bpm):
        k = t - b
        on = (k >= 0) & (k < 0.3)
        x[on] += 0.7 * np.sin(2 * np.pi * 90 * k[on]) * np.exp(-k[on] * 12)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(rate)
        w.writeframes((np.clip(x, -1, 1) * 32000).astype("<i2").tobytes())


@pytest.mark.parametrize("bpm", [84, 100, 128])
def test_beats_are_found(tmp_path, bpm):
    pulse(tmp_path / "p.wav", bpm=bpm)
    found, step = cut.beats(tmp_path / "p.wav", 15), 60 / bpm
    off = [abs((b - 0.3 + step / 2) % step - step / 2) for b in found]
    assert len(found) > 14 and max(off) < 0.05


def test_edit_cuts_on_the_beat(project):
    pulse(project.root / "music.wav")
    project.ffmpeg("-f", "lavfi", "-i", "testsrc=s=320x240:d=2:r=25", "-pix_fmt", "yuv420p", project.root / "assets" / "clip.mp4")
    project.recipe("cinema: {grade: dusk}\nvideo: {fps: 12, seconds: 7, music: music.wav}\noutputs: [{template: edit, formats: [square]}]\n").items(
        "id,title,shots,points,cta\na,Slow / Water,assets/photo.jpg | assets/photo.jpg @ 80 20 | assets/clip.mp4 | assets/chart.png,One line,End\n")
    recipe, items = project.load()
    plan = cut.plan(recipe, items[0])
    grid = np.arange(0.3, 16, 0.3)
    assert all(np.abs(grid - c["end"]).min() < 0.1 for c in plan["cuts"])
    assert items[0]["shots_focus"][1] == "80 20"
    assert project.run("render") == 0
    made = probe(project.root / "out" / "a" / "a-edit-square.mp4")
    assert abs(made["seconds"] - plan["seconds"]) < 0.15 and made["audio"]


def test_empty_music_is_refused(project):
    (project.root / "m.wav").write_bytes(b"RIFF$\0\0\0WAVEfmt \x10\0\0\0\x01\0\x01\0\x44\xac\0\0\x88\x58\x01\0\x02\0\x10\0data\0\0\0\0")
    project.recipe("video: {music: m.wav}\noutputs: [{template: poster, formats: [square]}]\n").items("id,title\na,A\n")
    assert project.run("check") == 2


def test_changed_shot_is_rendered_again(project):
    from mediakit.cli import fingerprint
    project.recipe("outputs: [{template: edit, formats: [square]}]\n").items(
        "id,title,shots\na,A,assets/photo.jpg | assets/chart.png | assets/photo.jpg\n")
    recipe, items = project.load()
    before = fingerprint(recipe, items[0], "edit", "square", {})
    Image.new("RGB", (600, 600), "red").save(project.root / "assets" / "chart.png")
    assert before != fingerprint(recipe, items[0], "edit", "square", {}) and json.dumps(before)
