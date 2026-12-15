import pytest

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.models import CaptionSource, Segment, Transcript, VideoInfo
from notewise.services import video_service
from notewise.services.video_service import VideoService


VIDEO_ID = "abcdefghijk"
URL = f"https://www.youtube.com/watch?v={VIDEO_ID}"


class Reader:
    def read(self, path):
        return f"content of {path}"


@pytest.fixture
def service(provider, repository, notes):
    return VideoService(provider, repository, notes, Reader())


@pytest.fixture
def parsed(monkeypatch):
    """Parse each line of the input as one timed segment."""

    def parse(text):
        lines = text.splitlines()
        return tuple(Segment(i * 10, 5, line) for i, line in enumerate(lines) if line)

    monkeypatch.setattr(video_service, "parse_subtitles", parse)


def save_section(notes):
    notes.parts[VIDEO_ID] = {1: "done"}


def test_get_video_fetches_once_and_reports_progress(service, provider, notes):
    first = service.get_video(URL)
    notes.parts[VIDEO_ID] = {2: "b", 9: "stale"}

    again = service.get_video(URL)

    assert (first.part_count, first.language, first.saved_parts) == (2, "en", ())
    assert again.saved_parts == (2,)
    assert len(provider.calls) == 2


def test_get_video_rejects_a_playlist(service):
    with pytest.raises(AppError, match="playlist"):
        service.get_video("https://www.youtube.com/playlist?list=PL0123456789AB")


def test_get_transcript_pages_with_timestamp_links(service, cached):
    first = service.get_transcript(VIDEO_ID)
    last = service.get_transcript(VIDEO_ID, part=2)

    assert (first.next_part, first.total_parts) == (2, 2)
    assert first.text == "[0:00] hello en"
    assert last.next_part is None
    assert last.url == f"{URL}&t=75s"


@pytest.mark.parametrize("part", [0, 3])
def test_get_transcript_rejects_unknown_part(service, cached, part):
    with pytest.raises(AppError) as error:
        service.get_transcript(VIDEO_ID, part=part)

    assert error.value.hint == "Pass a part from 1 to 2."


def test_get_transcript_of_unknown_video_says_what_to_call(service):
    with pytest.raises(AppError) as error:
        service.get_transcript(VIDEO_ID)

    assert error.value.code is ErrorCode.NOT_FOUND
    assert "get_video" in error.value.hint


def test_empty_transcript_reports_no_captions(service, repository):
    repository.save_video(VideoInfo(VIDEO_ID, "Silent", URL))
    repository.save_transcript(Transcript(VIDEO_ID, "en", CaptionSource.MANUAL, ()))

    with pytest.raises(AppError) as error:
        service.get_transcript(VIDEO_ID)

    assert error.value.code is ErrorCode.NO_CAPTIONS


def test_the_last_requested_language_becomes_current(service, cached):
    service.get_transcript(VIDEO_ID, language="fr")
    service.get_transcript(VIDEO_ID, language="en")

    assert cached.load_transcript(VIDEO_ID).language == "en"


def test_saved_sections_pin_the_language(service, cached, notes, provider):
    save_section(notes)

    with pytest.raises(AppError, match="'en' transcript"):
        service.get_transcript(VIDEO_ID, language="fr")

    assert service.get_transcript(VIDEO_ID, language="en").language == "en"
    assert provider.calls == []


def test_import_text_without_url_gets_a_local_id(service, parsed):
    overview = service.import_transcript("  My   talk ", text="one\ntwo")
    page = service.get_transcript(overview.video_id)

    assert overview.video_id.startswith("local-")
    assert len(overview.video_id) == 17
    assert (overview.title, overview.url, overview.duration) == ("My talk", "", 15)
    assert page.url == ""


def test_import_file_with_url_uses_the_video_id(service, parsed):
    overview = service.import_transcript("Talk", path="a.srt", url=URL)

    assert (overview.video_id, overview.url) == (VIDEO_ID, URL)


def test_import_keeps_known_title(service, cached, parsed):
    overview = service.import_transcript("Renamed", text="new", url=URL)

    assert overview.title == "Lecture"
    assert cached.load_transcript(VIDEO_ID).language == "und"


def test_imported_local_video_has_no_other_language(service, parsed):
    overview = service.import_transcript("Talk", text="one")

    with pytest.raises(AppError) as error:
        service.get_transcript(overview.video_id, language="fr")

    assert error.value.code is ErrorCode.NO_CAPTIONS


def test_import_cannot_renumber_saved_sections(service, cached, notes, parsed):
    save_section(notes)

    with pytest.raises(AppError, match="splits differently"):
        service.import_transcript("Talk", text="other", url=URL)

    assert cached.load_transcript(VIDEO_ID).language == "en"


def test_reimport_of_the_same_text_is_allowed(service, notes, parsed):
    overview = service.import_transcript("Talk", text="one")
    notes.parts[overview.video_id] = {1: "done"}

    assert service.import_transcript("Talk", text="one").saved_parts == (1,)


@pytest.mark.parametrize(
    "arguments",
    [
        {"title": " ", "text": "a"},
        {"title": "t"},
        {"title": "t", "text": "a", "path": "a.srt"},
        {"title": "t", "text": ""},
        {"title": "t", "text": "a", "url": "https://example.com/x"},
        {"title": "t", "text": "a", "url": "PL0123456789AB"},
    ],
)
def test_import_rejects_bad_input(service, parsed, arguments):
    with pytest.raises(AppError) as error:
        service.import_transcript(**arguments)

    assert error.value.code is ErrorCode.INVALID_INPUT


@pytest.fixture
def cached_service(cached, repository, notes):
    return VideoService(None, repository, notes, Reader())


def test_transcript_count_joins_short_parts(cached_service):
    page = cached_service.get_transcript(VIDEO_ID, 1, count=2)

    assert (page.part, page.last_part, page.next_part) == (1, 2, None)
    assert "--- part 2: End [1:15] ---" in page.text
    assert page.text.endswith("bye") or "bye" in page.text


def test_transcript_count_stops_before_the_size_limit(cached_service, monkeypatch):
    monkeypatch.setattr(video_service, "MAX_READ_BYTES", 5)

    page = cached_service.get_transcript(VIDEO_ID, 1, count=2)

    assert (page.last_part, page.next_part) == (1, 2)


def test_transcript_count_must_be_positive(cached_service):
    with pytest.raises(AppError) as error:
        cached_service.get_transcript(VIDEO_ID, 1, count=0)

    assert error.value.code is ErrorCode.INVALID_INPUT


def test_outline_lists_parts_with_saved_state(cached_service, notes):
    notes.parts[VIDEO_ID] = {2: "done"}

    outline = cached_service.get_outline(VIDEO_ID)

    assert outline.total_parts == 2
    assert outline.saved_count == 1
    assert [(item.part, item.title, item.saved) for item in outline.items] == [
        (1, "Start", False),
        (2, "End", True),
    ]
    assert outline.next_cursor is None


def test_outline_pages(cached_service, monkeypatch):
    monkeypatch.setattr(video_service, "OUTLINE_ITEMS_PER_PAGE", 1)

    first = cached_service.get_outline(VIDEO_ID)
    second = cached_service.get_outline(VIDEO_ID, first.next_cursor)

    assert [item.part for item in first.items] == [1]
    assert [item.part for item in second.items] == [2]
    assert second.next_cursor is None


def test_outline_rejects_a_cursor_past_the_end(cached_service):
    with pytest.raises(AppError) as error:
        cached_service.get_outline(VIDEO_ID, 5)

    assert error.value.code is ErrorCode.INVALID_INPUT


def test_transcript_page_shows_its_neighbours(cached_service):
    first = cached_service.get_transcript(VIDEO_ID, 1)
    second = cached_service.get_transcript(VIDEO_ID, 2)

    assert (first.previous_ending, first.next_beginning) == ("", "[1:15] bye")
    assert (second.previous_ending, second.next_beginning) == ("[0:00] hello en", "")
