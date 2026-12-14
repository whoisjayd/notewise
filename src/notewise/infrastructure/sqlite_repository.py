"""Cache and job state in one SQLite file."""

import json
from collections.abc import Generator
from contextlib import closing, contextmanager, suppress
from dataclasses import asdict
from pathlib import Path
from typing import TYPE_CHECKING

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


# sqlean is the same interface over a current SQLite. It has no Windows ARM build.
if TYPE_CHECKING:
    import sqlite3
else:
    try:
        import sqlean as sqlite3
    except ImportError:
        import sqlite3


_BUSY_TIMEOUT_MS = 5000

# Append only. Position + 1 is the schema version the entry produces.
_MIGRATIONS: tuple[tuple[str, ...], ...] = (
    (
        "CREATE TABLE videos (video_id TEXT PRIMARY KEY, data TEXT NOT NULL)",
        """CREATE TABLE transcripts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            video_id TEXT NOT NULL,
            language TEXT NOT NULL,
            data TEXT NOT NULL,
            UNIQUE (video_id, language)
        )""",
        """CREATE TABLE jobs (
            job_id TEXT PRIMARY KEY,
            source TEXT NOT NULL,
            title TEXT NOT NULL
        )""",
        "CREATE INDEX jobs_source ON jobs (source)",
        """CREATE TABLE job_items (
            job_id TEXT NOT NULL REFERENCES jobs (job_id) ON DELETE CASCADE,
            position INTEGER NOT NULL,
            video_id TEXT NOT NULL,
            title TEXT NOT NULL,
            status TEXT NOT NULL,
            error TEXT NOT NULL,
            PRIMARY KEY (job_id, position)
        )""",
    ),
)


class SqliteRepository:
    """Repository backed by SQLite, one connection per operation."""

    def __init__(self, db_path: Path) -> None:
        self._path = db_path
        with _state_errors():
            db_path.parent.mkdir(parents=True, exist_ok=True)
            self._prepare()

    def save_video(self, video: VideoInfo) -> None:
        with self._transaction(write=True) as db:
            db.execute(
                "INSERT OR REPLACE INTO videos (video_id, data) VALUES (?, ?)",
                (video.video_id, json.dumps(asdict(video))),
            )

    def load_video(self, video_id: str) -> VideoInfo | None:
        with self._transaction() as db:
            row = db.execute(
                "SELECT data FROM videos WHERE video_id = ?", (video_id,)
            ).fetchone()
            return _video_from(row[0]) if row else None

    def save_transcript(self, transcript: Transcript) -> None:
        with self._transaction(write=True) as db:
            # REPLACE assigns a new id, which is what orders "most recently saved".
            db.execute(
                "INSERT OR REPLACE INTO transcripts (video_id, language, data) "
                "VALUES (?, ?, ?)",
                (
                    transcript.video_id,
                    transcript.language,
                    json.dumps(asdict(transcript)),
                ),
            )

    def load_transcript(
        self, video_id: str, language: str | None = None
    ) -> Transcript | None:
        """Return the requested language, else the most recently saved one."""
        with self._transaction() as db:
            row = db.execute(
                "SELECT data FROM transcripts "
                "WHERE video_id = ?1 AND (?2 IS NULL OR language = ?2) "
                "ORDER BY id DESC LIMIT 1",
                (video_id, language),
            ).fetchone()
            return _transcript_from(row[0]) if row else None

    def save_job(self, job: Job) -> None:
        with self._transaction(write=True) as db:
            db.execute(
                "INSERT INTO jobs (job_id, source, title) VALUES (?, ?, ?) "
                "ON CONFLICT (job_id) DO UPDATE "
                "SET source = excluded.source, title = excluded.title",
                (job.job_id, job.source, job.title),
            )
            db.execute("DELETE FROM job_items WHERE job_id = ?", (job.job_id,))
            db.executemany(
                "INSERT INTO job_items VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (job.job_id, position, i.video_id, i.title, i.status, i.error)
                    for position, i in enumerate(job.items)
                ],
            )

    def load_job(self, job_id: str) -> Job | None:
        with self._transaction() as db:
            return _read_job(db, job_id)

    def find_job(self, source: str) -> Job | None:
        """Return the newest job made from ``source``."""
        with self._transaction() as db:
            row = db.execute(
                "SELECT job_id FROM jobs WHERE source = ? ORDER BY rowid DESC LIMIT 1",
                (source,),
            ).fetchone()
            return _read_job(db, row[0]) if row else None

    def set_item_status(
        self, job_id: str, video_id: str, status: ItemStatus, error: str = ""
    ) -> None:
        with self._transaction(write=True) as db:
            changed = db.execute(
                "UPDATE job_items SET status = ?, error = ? "
                "WHERE job_id = ? AND video_id = ?",
                (status, error, job_id, video_id),
            ).rowcount
            if not changed:
                raise AppError(
                    ErrorCode.NOT_FOUND, f"No video {video_id} in job {job_id}."
                )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._path, isolation_level=None)
        try:
            connection.execute(f"PRAGMA busy_timeout = {_BUSY_TIMEOUT_MS}")
            connection.execute("PRAGMA foreign_keys = ON")
        except sqlite3.Error:
            connection.close()
            raise
        return connection

    def _prepare(self) -> None:
        """Choose the journal mode and bring the schema up to date."""
        with closing(self._connect()) as db:
            _checked_version(db)
            mode = "WAL" if _wal_is_safe(sqlite3.sqlite_version_info) else "DELETE"
            # Changing mode needs sole access; if busy, the current mode stays.
            with suppress(sqlite3.OperationalError):
                db.execute(f"PRAGMA journal_mode = {mode}")
            db.execute("BEGIN IMMEDIATE")
            # Read under the write lock so two processes cannot both migrate.
            version = _checked_version(db)
            for statements in _MIGRATIONS[version:]:
                for statement in statements:
                    db.execute(statement)
            db.execute(f"PRAGMA user_version = {len(_MIGRATIONS)}")
            db.execute("COMMIT")

    @contextmanager
    def _transaction(self, *, write: bool = False) -> Generator[sqlite3.Connection]:
        # Closing without COMMIT rolls back.
        with _state_errors(), closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            _checked_version(db)
            yield db
            db.execute("COMMIT")


@contextmanager
def _state_errors() -> Generator[None]:
    try:
        yield
    except (sqlite3.Error, OSError) as error:
        raise AppError(
            ErrorCode.STATE,
            f"State database error: {error}",
            hint="Retry; if it persists, check the NoteWise home folder.",
            retryable="locked" in str(error),
        ) from error


def _checked_version(db: sqlite3.Connection) -> int:
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version > len(_MIGRATIONS):
        raise AppError(
            ErrorCode.STATE,
            f"The state database is from a newer NoteWise (schema {version}).",
            hint="Upgrade NoteWise.",
        )
    return version


def _wal_is_safe(version: tuple[int, ...]) -> bool:
    """Return False for SQLite releases that have the WAL-reset corruption bug."""
    return (
        version >= (3, 51, 3)
        or (3, 50, 7) <= version < (3, 51)
        or (3, 44, 6) <= version < (3, 45)
    )


def _video_from(data: str) -> VideoInfo:
    fields = json.loads(data)
    fields["chapters"] = tuple(Chapter(**chapter) for chapter in fields["chapters"])
    fields["languages"] = tuple(fields["languages"])
    return VideoInfo(**fields)


def _transcript_from(data: str) -> Transcript:
    fields = json.loads(data)
    fields["source"] = CaptionSource(fields["source"])
    fields["segments"] = tuple(Segment(**segment) for segment in fields["segments"])
    return Transcript(**fields)


def _read_job(db: sqlite3.Connection, job_id: str) -> Job | None:
    job = db.execute(
        "SELECT source, title FROM jobs WHERE job_id = ?", (job_id,)
    ).fetchone()
    if job is None:
        return None
    rows = db.execute(
        "SELECT video_id, title, status, error FROM job_items "
        "WHERE job_id = ? ORDER BY position",
        (job_id,),
    )
    items = tuple(
        JobItem(video_id, title, ItemStatus(status), error)
        for video_id, title, status, error in rows
    )
    return Job(job_id=job_id, source=job[0], title=job[1], items=items)
