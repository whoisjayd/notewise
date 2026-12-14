import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.filenames import sanitize_filename, utf16_length
from notewise.domain.models import NoteKind, Part, VideoInfo
from notewise.infrastructure import note_store
from notewise.infrastructure.note_store import MANIFEST_NAME, FileNoteStore


FIRST = VideoInfo("aaaaaaaaaaa", "Sorting")
SECOND = VideoInfo("bbbbbbbbbbb", "Sorting")


def part(index=1, title="Intro"):
    return Part(index=index, title=title, start=0, end=1, text="")


@pytest.fixture
def root(tmp_path):
    return tmp_path.resolve() / "notes"


@pytest.fixture
def store(root):
    return FileNoteStore(root)


def test_layout_and_manifest(store, root):
    section = store.save_part(FIRST, part(), "# Intro\n")
    notes = store.save_document(FIRST, NoteKind.NOTES, "all")
    quiz = store.save_document(FIRST, NoteKind.QUIZ, "quiz")

    assert section == root / "Sorting" / "01_Intro.md"
    assert notes == root / "Sorting.md"
    assert quiz == root / "Sorting_quiz.md"
    assert json.loads((root / "Sorting" / MANIFEST_NAME).read_text()) == {
        "video_id": FIRST.video_id,
        "chapter_files": ["01_Intro.md"],
        "schema_version": 2,
    }
    assert store.read_parts(FIRST) == {1: "# Intro\n"}
    assert store.read_document(FIRST, NoteKind.QUIZ) == "quiz"
    assert store.export_stem(FIRST, NoteKind.QUIZ) == root / "Sorting_quiz"


def test_reading_creates_nothing(store, root):
    assert store.read_parts(FIRST) == {}
    assert store.read_document(FIRST, NoteKind.NOTES) is None
    assert not root.exists()


def test_same_title_gets_the_video_id(store, root):
    store.save_part(FIRST, part(), "one")

    path = store.save_part(SECOND, part(), "two")

    assert path.parent == root / "Sorting (bbbbbbbbbbb)"
    assert store.read_parts(FIRST) == {1: "one"}
    assert store.read_parts(SECOND) == {1: "two"}


@pytest.mark.parametrize("name", ["Sorting.md", "Sorting_quiz.md"])
def test_note_without_manifest_is_left_alone(store, root, name):
    root.mkdir()
    (root / name).write_text("from 1.x")

    path = store.save_document(FIRST, NoteKind.NOTES, "new")

    assert path == root / "Sorting (aaaaaaaaaaa).md"
    assert (root / name).read_text() == "from 1.x"


def test_suffixed_1x_note_is_recognised(store, root):
    root.mkdir()
    (root / "Sorting.md").write_text("other")
    (root / "Sorting (aaaaaaaaaaa).md").write_text("mine")

    assert store.read_document(FIRST, NoteKind.NOTES) == "mine"
    with pytest.raises(AppError) as caught:
        store.save_document(FIRST, NoteKind.NOTES, "changed")
    assert caught.value.code is ErrorCode.OUTPUT_EXISTS


def test_1x_chapter_folder_is_recognised(store, root):
    folder = root / "Sorting"
    folder.mkdir(parents=True)
    (folder / MANIFEST_NAME).write_text(json.dumps({"video_id": FIRST.video_id}))
    (folder / "01_Old title.md").write_bytes(b"old\r\nnotes")
    (folder / "Sorting_quiz.md").write_text("quiz")

    assert store.read_parts(FIRST) == {1: "old\nnotes"}
    assert store.save_part(FIRST, part(), "old\nnotes") == folder / "01_Old title.md"


@pytest.mark.parametrize("content", ["not json", "[]", '{"video_id": 3}'])
def test_unreadable_manifest_owns_nothing(store, root, content):
    (root / "Sorting").mkdir(parents=True)
    (root / "Sorting" / MANIFEST_NAME).write_text(content)

    assert store.save_part(FIRST, part(), "x").parent.name != "Sorting"


def test_tagged_name_owned_by_another_video_is_refused(store, root):
    for name in ("Sorting", "Sorting (aaaaaaaaaaa)"):
        (root / name).mkdir(parents=True)
        (root / name / MANIFEST_NAME).write_text('{"video_id": "other"}')

    with pytest.raises(AppError) as caught:
        store.save_part(FIRST, part(), "x")

    assert caught.value.code is ErrorCode.OUTPUT_EXISTS


def test_identical_is_noop_and_overwrite_keeps_one_backup(store):
    path = store.save_part(FIRST, part(), "v1")
    assert store.save_part(FIRST, part(title="Renamed"), "v1") == path

    with pytest.raises(AppError) as caught:
        store.save_part(FIRST, part(), "v2")
    assert caught.value.code is ErrorCode.OUTPUT_EXISTS

    store.save_part(FIRST, part(), "v2", overwrite=True)
    store.save_part(FIRST, part(), "v3", overwrite=True)

    assert path.read_text() == "v3"
    assert path.with_name("01_Intro.md.bak").read_text() == "v2"
    assert sorted(p.name for p in path.parent.iterdir()) == [
        MANIFEST_NAME,
        "01_Intro.md",
        "01_Intro.md.bak",
    ]


def test_title_ending_in_quiz_does_not_share_the_quiz_file(store):
    other = VideoInfo("ccccccccccc", "Sorting_quiz")
    store.save_part(FIRST, part(), "x")
    quiz = store.save_document(FIRST, NoteKind.QUIZ, "quiz")
    assert store.save_document(other, NoteKind.NOTES, "notes") != quiz

    reverse = FileNoteStore(quiz.parent / "reverse")
    reverse.save_part(other, part(), "x")
    assert reverse.save_part(FIRST, part(), "x").parent.name != "Sorting"


@pytest.mark.parametrize("title", ["CON", "nul.txt", "..", "a/../b", "  ", "LPT1"])
def test_reserved_and_hostile_names(store, root, title):
    video = VideoInfo("aaaaaaaaaaa", title)

    path = store.save_part(video, part(title=title), "x")

    assert path.parent.parent == root
    assert store.read_parts(video) == {1: "x"}


@pytest.mark.parametrize("title", ["x" * 100, "\U0001f600" * 100, "漢" * 100])
def test_long_names_fit_the_windows_limit(tmp_path, title):
    root = tmp_path / ("d" * max(1, 180 - utf16_length(str(tmp_path))))
    store = FileNoteStore(root)
    video = VideoInfo("aaaaaaaaaaa", title)

    paths = [
        store.save_part(video, part(7, title), "x"),
        store.save_part(video, part(7, title), "y", overwrite=True),
        store.save_document(video, NoteKind.QUIZ, "q"),
    ]

    assert paths[0].name.startswith("07_")
    assert all(utf16_length(f"{path}.bak") <= 259 for path in paths)


def test_root_too_long(tmp_path):
    store = FileNoteStore(tmp_path / ("d" * 100) / ("e" * 100) / ("f" * 30))

    with pytest.raises(AppError) as caught:
        store.save_part(FIRST, part(), "x")

    assert caught.value.code is ErrorCode.PATH_UNSAFE


def test_invalid_unicode_is_rejected(store):
    with pytest.raises(AppError) as caught:
        store.save_part(FIRST, part(), "\udcff")

    assert caught.value.code is ErrorCode.INVALID_INPUT


def test_os_errors_become_state_errors(tmp_path):
    (tmp_path / "file").write_text("")

    with pytest.raises(AppError) as caught:
        FileNoteStore(tmp_path / "file").save_part(FIRST, part(), "x")

    assert caught.value.code is ErrorCode.STATE


def test_concurrent_videos_with_one_title_never_share_a_name(store):
    videos = [VideoInfo(f"video{n:06d}", "Same") for n in range(8)]

    with ThreadPoolExecutor(8) as pool:
        paths = list(pool.map(lambda v: store.save_part(v, part(), v.video_id), videos))

    assert len({path.parent for path in paths}) == len(videos)
    assert [store.read_parts(v) for v in videos] == [{1: v.video_id} for v in videos]


def test_concurrent_parts_of_one_video_share_a_folder(store, root):
    with ThreadPoolExecutor(8) as pool:
        paths = list(
            pool.map(lambda n: store.save_part(FIRST, part(n), str(n)), range(1, 9))
        )

    assert {path.parent for path in paths} == {root / "Sorting"}
    assert len(store.read_parts(FIRST)) == 8


@settings(deadline=None, max_examples=60)
@given(title=st.text(max_size=150), section=st.text(max_size=150))
def test_any_title_stays_inside_the_root(title, section):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        store = FileNoteStore(root)
        video = VideoInfo("aaaaaaaaaaa", title)

        path = store.save_part(video, part(title=section), "x")

        assert path.parent.parent == root
        assert store.read_parts(video) == {1: "x"}


def test_reading_waits_out_a_brief_lock(tmp_path, monkeypatch):
    path = tmp_path / "note.md"
    path.write_bytes(b"text")
    real = Path.read_bytes
    failures = iter([PermissionError, PermissionError])

    def locked_twice(self):
        if error := next(failures, None):
            raise error
        return real(self)

    monkeypatch.setattr(Path, "read_bytes", locked_twice)

    assert note_store._read_text(path) == "text"


def test_unassigned_characters_are_left_out_of_names():
    # macOS refuses to create a file whose name holds one.
    assert sanitize_filename("a\U00018cd6b￾") == "ab"
    assert sanitize_filename("\U00018cd6") == "untitled"
