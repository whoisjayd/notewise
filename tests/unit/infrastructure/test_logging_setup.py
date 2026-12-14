import logging

import pytest

from notewise.infrastructure.logging_setup import configure_logging, redact


@pytest.fixture(autouse=True)
def restore_root_logger():
    root = logging.getLogger()
    handlers, level = list(root.handlers), root.level
    yield
    for handler in root.handlers:
        if handler not in handlers:
            handler.close()
    root.handlers = handlers
    root.setLevel(level)


@pytest.mark.parametrize(
    "text",
    [
        "proxy http://user:hunter2@host:8080 failed",
        "socks5://hunter2@host:1080",
        "proxy=user:hunter2@10.0.0.1:3128",
        "Cookie: PREF=1; token=hunter2",
        "{'Set-Cookie': 'a=hunter2'}",
        "Proxy-Authorization: Basic hunter2",
        "sent SAPISID=hunter2; __Secure-3PSID=hunter2",
    ],
)
def test_redacts_credentials(text):
    assert "hunter2" not in redact(text)


def test_keeps_ordinary_text():
    text = "Cookie file not found: C:/c.txt https://www.youtube.com/watch?v=a@b"

    assert redact(text) == text


def test_logs_to_stderr_and_file_but_not_stdout(tmp_path, capsys):
    configure_logging(tmp_path)
    configure_logging(tmp_path)
    logger = logging.getLogger("notewise.test")
    logger.info("quiet detail")
    error = ValueError("http://u:hunter2@h:1")
    logger.error("boom", exc_info=error)

    out, err = capsys.readouterr()
    log = (tmp_path / "logs" / "notewise.log").read_text(encoding="utf-8")

    assert out == ""
    assert err.count("boom") == 1
    assert "quiet detail" not in err
    assert "quiet detail" in log
    assert "hunter2" not in err + log


def test_verbose_shows_debug(tmp_path, capsys):
    configure_logging(tmp_path, verbose=True)

    logging.getLogger("notewise.test").debug("detail")

    assert "detail" in capsys.readouterr().err


def test_unwritable_home_keeps_stderr(tmp_path, capsys):
    (tmp_path / "file").write_text("")

    configure_logging(tmp_path / "file")

    assert "No log file" in capsys.readouterr().err
