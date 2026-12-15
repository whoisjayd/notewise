import json
import os
import subprocess
import sys
from pathlib import Path

import anyio
import pytest
from mcp import Client

from notewise.container import build_container
from notewise.infrastructure.settings import load_settings
from notewise.mcp_server.server import create_server


SNAPSHOT = Path(__file__).with_name("tools.json")


@pytest.fixture
def environment(tmp_path):
    return {
        "NOTEWISE_HOME": str(tmp_path / "home"),
        "NOTEWISE_OUTPUT_DIR": str(tmp_path / "notes"),
    }


@pytest.fixture
def server(environment):
    return create_server(build_container(load_settings(environment)))


def run(server, *calls):
    """Call tools over one in-memory session and return the results."""

    async def session():
        async with Client(server) as client:
            return [await client.call_tool(name, args) for name, args in calls]

    return anyio.run(session)


def test_tools_match_the_snapshot(server):
    async def listing():
        async with Client(server) as client:
            return (await client.list_tools()).tools

    tools = [
        {
            "name": tool.name,
            "description": tool.description,
            "annotations": tool.annotations.model_dump(exclude_none=True),
            "input": tool.input_schema,
            "output": tool.output_schema,
        }
        for tool in anyio.run(listing)
    ]
    # Tool names and schemas are public. Set UPDATE_SNAPSHOTS=1 to accept a change.
    if os.environ.get("UPDATE_SNAPSHOTS"):
        SNAPSHOT.write_text(
            json.dumps(tools, indent=2) + "\n", encoding="utf-8", newline="\n"
        )

    assert tools == json.loads(SNAPSHOT.read_text(encoding="utf-8"))


def test_import_to_exported_document(server):
    imported = run(server, ("import_transcript", {"title": "T", "text": "hello"}))[0]
    video_id = imported.structured_content["video_id"]

    results = run(
        server,
        ("get_transcript", {"video_id": video_id}),
        ("save_note", {"video_id": video_id, "markdown": "body", "part": 1}),
        ("finalize_note", {"video_id": video_id}),
        ("export_note", {"video_id": video_id, "formats": ["html"]}),
    )

    assert not any(result.is_error for result in results)
    assert Path(results[-1].structured_content["exports"][0]["path"]).is_file()


def test_long_video_tools_outline_read_and_batch_save(server):
    text = "line one\nline two"
    imported = run(server, ("import_transcript", {"title": "T", "text": text}))[0]
    video_id = imported.structured_content["video_id"]

    outline, page, saved = run(
        server,
        ("get_outline", {"video_id": video_id}),
        ("get_transcript", {"video_id": video_id, "count": 3}),
        (
            "save_note",
            {"video_id": video_id, "sections": [{"part": 1, "markdown": "body"}]},
        ),
    )

    assert outline.structured_content["total_parts"] == 1
    assert page.structured_content["last_part"] == 1
    assert saved.structured_content["saved_parts"] == [1]


@pytest.mark.parametrize(
    "arguments",
    [
        {"sections": [{"part": 1, "markdown": "x"}], "markdown": "y"},
        {"sections": [{"part": 1, "markdown": "x"}], "part": 1},
        {},
    ],
)
def test_save_note_needs_markdown_or_sections(server, arguments):
    video_id = run(server, ("import_transcript", {"title": "T", "text": "hi"}))[0]
    video_id = video_id.structured_content["video_id"]

    result = run(server, ("save_note", {"video_id": video_id, **arguments}))[0]

    assert result.is_error
    assert "invalid_input" in result.content[0].text


@pytest.mark.parametrize(
    ("name", "arguments", "expected"),
    [
        ("get_job", {"job_id": "job-none"}, "not_found: Unknown job"),
        ("get_video", {"url": "x", "langauge": "en"}, "Unknown argument: langauge."),
        ("get_video", {"url": "not a url"}, "invalid_input:"),
    ],
)
def test_errors_carry_code_and_hint(server, name, arguments, expected):
    result = run(server, (name, arguments))[0]

    text = result.content[0].text
    assert result.is_error
    assert expected in text
    assert "Hint:" in text
    assert "retryable: false" in text


def test_stdout_is_only_json_rpc(environment):
    messages = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "test", "version": "0"},
            },
        },
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "get_job",
                "arguments": {"job_id": "job-none"},
            },
        },
    ]
    with subprocess.Popen(
        [sys.executable, "-m", "notewise", "mcp"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env={**os.environ, **environment},
        encoding="utf-8",
    ) as process:
        try:
            for message in messages:
                process.stdin.write(json.dumps(message) + "\n")
            process.stdin.flush()
            replies = [json.loads(process.stdout.readline()) for _ in range(2)]
            process.stdin.close()
            rest = process.stdout.read()
            process.wait(timeout=30)
        finally:
            process.kill()

    assert [reply["id"] for reply in replies] == [1, 2]
    assert "not_found" in replies[1]["result"]["content"][0]["text"]
    assert rest == ""
