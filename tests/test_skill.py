"""Tests of the skill folder itself: metadata, links, documentation, project creation, installation."""
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parents[1]
SKILL = ROOT / "skill" / "media-automation-builder"
sys.path[:0] = [str(SKILL / "assets" / "template"), str(SKILL / "scripts"), str(ROOT)]

import install
import new_project
from mediakit.config import DEFAULTS, FIELDS, FORMATS, STYLES, TEMPLATES, load_items, load_recipe

DOCS = [SKILL / "SKILL.md", *(SKILL / "references").glob("*.md")]


def test_frontmatter():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    meta = yaml.safe_load(text.split("---")[1])
    assert set(meta) == {"name", "description"} and meta["name"] == SKILL.name
    assert 50 < len(meta["description"]) <= 1024 and text.count("\n") < 200


def test_every_reference_is_linked_and_exists():
    linked = set()
    for f in DOCS:
        for link in re.findall(r"\]\(([^)#]+\.md)\)", f.read_text(encoding="utf-8")):
            assert (f.parent / link).is_file(), f"{f.name} -> {link}"
            linked.add((f.parent / link).resolve())
    assert {p.resolve() for p in (SKILL / "references").glob("*.md")} <= linked


def test_documentation_matches_the_engine():
    text = (SKILL / "references" / "recipe.md").read_text(encoding="utf-8")
    example = yaml.safe_load(re.search(r"```yaml\n(.*?)```", text, re.S)[1])
    assert set(example) <= set(DEFAULTS) and set(example["video"]) == set(DEFAULTS["video"])
    for name, (w, h) in FORMATS.items():
        assert f"| `{name}` | {w} x {h} |" in text
    for name in [*FIELDS, *STYLES, *TEMPLATES]:
        assert name in text, name


@pytest.mark.parametrize("kind", sorted(new_project.OUTPUTS))
def test_created_project_is_valid_and_works_alone(kind, tmp_path):
    out = new_project.create(kind, "demo", tmp_path / "demo project")
    recipe = load_recipe(out / "recipe.yaml")
    assert recipe["name"] == "demo" and len(load_items(recipe)) == 1
    subprocess.run([sys.executable, "-B", "-m", "mediakit", "check"], cwd=out, check=True)
    assert (out / "fonts" / "OFL.txt").is_file() and not list(out.rglob("__pycache__"))
    with pytest.raises(FileExistsError):
        new_project.create(kind, "demo", out)


def test_install_does_not_overwrite_without_force(tmp_path):
    dest = install.destinations("codex", tmp_path)[0]
    assert dest == tmp_path / ".agents" / "skills" / SKILL.name
    assert install.install(dest, False).startswith("installed")
    (dest / "SKILL.md").write_text("mine")
    assert install.install(dest, False).startswith("skipped") and (dest / "SKILL.md").read_text() == "mine"
    assert install.install(dest, True).startswith("installed") and (dest / "SKILL.md").read_text() != "mine"
