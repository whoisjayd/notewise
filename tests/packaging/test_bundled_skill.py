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
