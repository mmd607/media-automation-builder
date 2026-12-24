"""End to end in the installed browser and FFmpeg."""
import json
import os
import subprocess

import pytest
from PIL import Image

from mediakit import verify
from mediakit.media import picture, probe

FAST = "video: {fps: 10, seconds: 4%s}\noutputs: [{template: intro, formats: [square]}]\n"


def manifest(project):
    return json.loads((project.root / "out" / "manifest.json").read_text(encoding="utf-8"))


def test_images_in_every_format_and_language(project):
    project.recipe("""brand: {label: LAB, handle: example.org}
outputs:
  - {template: poster, formats: [square, portrait, vertical, landscape, github, link]}
  - {template: carousel, formats: [portrait]}
""").items("id,title,subtitle,points,stat,stat_label,image,cta,language\n"
           "en,Vector *search*,From scratch,HNSW :: a graph | LSH :: planes,\"100,000\",vectors,assets/chart.png,Read,en\n"
           "fa,چه کسی *حرف می‌زند؟*,تطبیق دهان با صدا,روش :: شبکه یاد می‌گیرد,۴٬۰۰۰,صحنه,assets/photo.jpg,ببین,fa\n")
    assert project.run("render") == 0
    out = project.root / "out"
    assert Image.open(out / "en" / "en-poster-github.png").size == (1280, 640)
    assert len(list((out / "en").glob("en-carousel-portrait-*.png"))) == 6
    assert (out / "fa" / "fa-carousel-portrait.pdf").read_bytes().startswith(b"%PDF")
    assert not list(out.rglob("*.part.*"))
    assert project.run("verify") == 0
    assert project.run("sheet") == 0 and list((out / "_sheets").glob("*.jpg"))


def test_too_much_text_fails_and_the_rest_continues(project, capsys):
    project.recipe("outputs: [{template: poster, formats: [github]}]\n").items(
        "id,title,subtitle\nbad,Title," + "far too many words " * 60 + "\ngood,Title,Short\n")
    assert project.run("render") == 1
    assert "too much text" in capsys.readouterr().out
    out = project.root / "out"
    assert not (out / "bad" / "bad-poster-github.png").exists() and (out / "good" / "good-poster-github.png").exists()
    assert project.run("verify") == 1


def test_one_very_long_word_fails(project):
    project.recipe("outputs: [{template: poster, formats: [square]}]\n").items("id,title\na," + "W" * 60 + "\n")
    assert project.run("render") == 1


def test_rerun_does_only_what_changed(project, capsys):
    head = "id,title,image\n"
    project.recipe("outputs: [{template: poster, formats: [square]}]\n")
    project.items(head + "a,One,assets/photo.jpg\nb,Two,\n")
    assert project.run("render") == 0
    capsys.readouterr()
    assert project.run("render") == 0
    assert capsys.readouterr().out.count("unchanged") == 2
    Image.effect_noise((900, 600), 90).convert("RGB").save(project.root / "assets" / "photo.jpg")  # same name, new picture
    project.run("render")
    text = capsys.readouterr().out
    assert "ok         a-poster" in text and "unchanged  b-poster" in text
    (project.root / "out" / "b" / "b-poster-square.png").unlink()
    project.run("render")
    assert "ok         b-poster" in capsys.readouterr().out


def test_shorter_carousel_leaves_no_old_slides_and_keeps_foreign_files(project):
    project.recipe("outputs: [{template: carousel, formats: [square]}]\n")
    project.items("id,title,points\na,T,x | y | z\n").run("render")
    folder = project.root / "out" / "a"
    (folder / "mine.txt").write_text("keep")
    project.items("id,title,points\na,T,x\n").run("render")
    assert len(list(folder.glob("*.png"))) == 2 and (folder / "mine.txt").exists()


def test_silent_video(project):
    project.recipe(FAST % "").items("id,title,stat,cta\na,Hello *there*,42,Bye\n")
    assert project.run("render") == 0
    f = project.root / "out" / "a" / "a-intro-square.mp4"
    info = probe(f)
    assert info["audio"] is None and int(info["video"]["nb_frames"]) == round(info["seconds"] * 10)
    # The background colour must survive the conversion to video.
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "1.5", "-i", str(f), "-frames:v", "1", "-vf", "crop=4:4:500:1060,scale=1:1:in_color_matrix=bt709",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    assert all(abs(a - b) <= 6 for a, b in zip(raw, (0x0B, 0x11, 0x1E)))


def test_video_with_recording_music_clip_and_captions(project):
    a = project.root / "assets"
    project.ffmpeg("-f", "lavfi", "-i", "sine=300:d=6", a / "voice.wav")
    project.ffmpeg("-f", "lavfi", "-i", "sine=90:d=2", a / "music.wav")
    project.ffmpeg("-f", "lavfi", "-i", "testsrc=s=640x360:r=25:d=1", "-pix_fmt", "yuv420p", a / "clip.mp4")
    (a / "c.srt").write_text("1\n00:00:00,500 --> 00:00:02,000\nسلام\n", encoding="utf-8")
    project.recipe(FAST % ", voice: file, music: assets/music.wav").items(
        "id,title,clip,voice_file,captions_file\na,Title,assets/clip.mp4,assets/voice.wav,assets/c.srt\n")
    assert project.run("render") == 0
    f = project.root / "out" / "a" / "a-intro-square.mp4"
    assert probe(f)["seconds"] == pytest.approx(6.5, abs=0.15) and probe(f)["audio"]
    assert "سلام" in f.with_suffix(".srt").read_text(encoding="utf-8")


def test_frames_really_change_over_time(project):
    project.recipe(FAST % "").items("id,title,stat\na,Hello,42\n").run("render")
    f = project.root / "out" / "a" / "a-intro-square.mp4"
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-vf", "scale=60:60", "-f", "framemd5", "-"], capture_output=True, text=True).stdout
    assert len({x.split(",")[-1] for x in r.splitlines() if not x.startswith("#")}) > 8


def test_damaged_picture_is_named(project, capsys):
    (project.root / "assets" / "bad.png").write_bytes(b"not a picture")
    project.recipe("outputs: [{template: poster, formats: [square]}]\n").items("id,title,image\na,T,assets/bad.png\n")
    assert project.run("check") == 2
    assert "bad.png: the picture cannot be read" in capsys.readouterr().err


def test_broken_template_is_explained(project, capsys):
    (project.root / "templates" / "poster.html").write_text("{% if %}")
    project.recipe("outputs: [{template: poster, formats: [square]}]\n").items("id,title\na,T\n")
    assert project.run("render") == 2 and "template" in capsys.readouterr().err


def test_photo_is_cropped_chart_is_not(project):
    a = project.root / "assets"
    assert picture(a / "photo.jpg")["fit"] == "cover" and picture(a / "chart.png")["fit"] == "contain"
    assert picture(a / "photo.jpg", "whole")["fit"] == "contain" and picture(a / "chart.png", "crop")["fit"] == "cover"


def test_verify_finds_bad_files(project):
    r = project.root
    project.ffmpeg("-f", "lavfi", "-i", "color=black:s=320x320:r=10:d=2", "-f", "lavfi", "-i", "anullsrc=d=2", "-pix_fmt", "yuv420p", "-shortest", r / "black.mp4")
    text = " ".join(verify.check_video(r / "black.mp4", (640, 640), 30, 5, True))
    for part in ("size is 320x320", "frame rate", "lasts 2.00s", "black from", "silent"):
        assert part in text
    (r / "cut.mp4").write_bytes((r / "black.mp4").read_bytes()[:900])
    assert verify.check_video(r / "cut.mp4", (320, 320), 10, 2, True)
    Image.new("RGB", (50, 50), "red").save(r / "flat.png")
    assert "flat colour" in " ".join(verify.check_image(r / "flat.png", (50, 50)))


@pytest.mark.skipif(not os.environ.get("PIPER_VOICE"), reason="set PIPER_VOICE to a .onnx voice file")
def test_piper_voice(project):
    project.recipe(FAST % f", voice: piper, voice_model: '{os.environ['PIPER_VOICE']}'").items(
        "id,title,stat,narration\na,Hello,42,This is a test. | The answer is forty two.\n")
    assert project.run("render") == 0
