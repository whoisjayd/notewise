"""The wheel carries its own copy of the plugin's skill."""

import os
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugin" / "skills" / "video-notes"
BUNDLED = ROOT / "src" / "notewise" / "bundled_skill" / "video-notes"


def contents(folder):
    return {
        path.relative_to(folder).as_posix(): path.read_bytes().replace(b"\r\n", b"\n")
        for path in folder.rglob("*")
        if path.is_file()
    }


def test_bundled_skill_matches_the_plugin():
    # plugin/ is the source. Set UPDATE_SNAPSHOTS=1 to copy it into the package.
    if os.environ.get("UPDATE_SNAPSHOTS"):
        shutil.rmtree(BUNDLED, ignore_errors=True)
        shutil.copytree(PLUGIN, BUNDLED)

    assert contents(BUNDLED) == contents(PLUGIN)


def test_every_code_block_in_the_skill_is_closed():
    # An open fence turns the rules after it into part of an example.
    for document in BUNDLED.rglob("*.md"):
        lines = document.read_text(encoding="utf-8").splitlines()
        fences = [line for line in lines if line.lstrip().startswith("```")]

        assert len(fences) % 2 == 0, document.name
