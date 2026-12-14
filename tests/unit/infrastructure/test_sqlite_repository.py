import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import pytest

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.models import (
    CaptionSource,
    Chapter,
    ItemStatus,
    Job,
    JobItem,
    Segment,
    Transcript,
    VideoInfo,
)
from notewise.infrastructure import sqlite_repository
from notewise.infrastructure.sqlite_repository import SqliteRepository


def pragma(path, name):
    with closing(sqlite3.connect(path)) as db:
        return db.execute(f"PRAGMA {name}").fetchone()[0]


def transcript(language, text="hi"):
    return Transcript("vid", language, CaptionSource.MANUAL, (Segment(0, 1, text),))


def job(job_id="j1", title="Course"):
    items = (JobItem("a", "A"), JobItem("b", "B"))
    return Job(job_id, "url", title, items)


@pytest.fixture
def path(tmp_path):
    return tmp_path / "home" / "state.db"


@pytest.fixture
def repository(path):
    return SqliteRepository(path)


def test_migrates_a_new_database_once(path, repository):
    SqliteRepository(path)

    assert pragma(path, "user_version") == 1


def test_refuses_a_newer_schema(path, repository):
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA user_version = 99")

    for action in (lambda: SqliteRepository(path), lambda: repository.load_job("x")):
        with pytest.raises(AppError) as caught:
            action()
        assert caught.value.code is ErrorCode.STATE
    assert pragma(path, "user_version") == 99


def test_failed_migration_rolls_back(path, monkeypatch):
    broken = (("CREATE TABLE one (a)", "NOT SQL"),)
    monkeypatch.setattr(sqlite_repository, "_MIGRATIONS", broken)

    with pytest.raises(AppError):
        SqliteRepository(path)

    assert pragma(path, "user_version") == 0
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT * FROM sqlite_master").fetchall() == []


def test_upgrades_keep_data(path, repository, monkeypatch):
    repository.save_job(job())
    added = (*sqlite_repository._MIGRATIONS, ("CREATE TABLE extra (a)",))
    monkeypatch.setattr(sqlite_repository, "_MIGRATIONS", added)

    assert SqliteRepository(path).load_job("j1") == job()
    assert pragma(path, "user_version") == 2


def test_concurrent_first_open(path):
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda _: SqliteRepository(path), range(8)))

    assert pragma(path, "user_version") == 1


def test_corrupt_file(tmp_path):
    (tmp_path / "state.db").write_bytes(b"not a database" * 100)

    with pytest.raises(AppError) as caught:
        SqliteRepository(tmp_path / "state.db")

    assert caught.value.code is ErrorCode.STATE


@pytest.mark.parametrize(
    ("version", "safe"),
    [
        ((3, 44, 5), False),
        ((3, 44, 6), True),
        ((3, 45, 0), False),
        ((3, 50, 4), False),
        ((3, 50, 7), True),
        ((3, 51, 2), False),
        ((3, 51, 3), True),
        ((3, 52, 0), True),
    ],
)
def test_journal_mode_follows_the_sqlite_version(path, monkeypatch, version, safe):
    monkeypatch.setattr(sqlite_repository.sqlite3, "sqlite_version_info", version)

    SqliteRepository(path)

    assert pragma(path, "journal_mode") == ("wal" if safe else "delete")


def test_video_round_trip(repository):
    video = VideoInfo(
        "vid", "T", chapters=(Chapter("c", 0, 5), Chapter("d", 5)), languages=("en",)
    )
    repository.save_video(video)

    assert repository.load_video("vid") == video
    assert repository.load_video("none") is None


def test_latest_transcript_unless_a_language_is_named(repository):
    repository.save_transcript(transcript("en"))
    repository.save_transcript(transcript("de"))
    assert repository.load_transcript("vid") == transcript("de")

    repository.save_transcript(transcript("en", "new"))

    assert repository.load_transcript("vid") == transcript("en", "new")
    assert repository.load_transcript("vid", "de") == transcript("de")
    assert repository.load_transcript("vid", "fr") is None


def test_jobs(repository):
    repository.save_job(job())
    repository.save_job(job("j2"))
    repository.save_job(job(title="Renamed"))
    repository.set_item_status("j1", "b", ItemStatus.FAILED, "blocked")

    saved = repository.load_job("j1")

    assert saved is not None
    assert saved.title == "Renamed"
    assert saved.items[1] == JobItem("b", "B", ItemStatus.FAILED, "blocked")
    assert repository.find_job("url") == job("j2")
    assert repository.find_job("other") is None
    assert repository.load_job("other") is None


def test_status_of_an_unknown_item(repository):
    with pytest.raises(AppError) as caught:
        repository.set_item_status("j1", "a", ItemStatus.DONE)

    assert caught.value.code is ErrorCode.NOT_FOUND


def test_state_uses_a_current_sqlite():
    # Python bundles whatever it was built with.
    assert sqlite_repository.sqlite3.sqlite_version_info >= (3, 51, 3)
