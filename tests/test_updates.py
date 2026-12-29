"""Manual release discovery without any live requests."""

import json
from unittest.mock import Mock, patch

import pytest
from PySide6.QtCore import QByteArray, QUrl
from PySide6.QtGui import QAction, QDesktopServices
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply
from pytestqt.qtbot import QtBot

from loudspeakerstudio import diagnostics
from loudspeakerstudio.application.updates import (
    API,
    TAGS,
    available_release,
    version_key,
)
from loudspeakerstudio.ui.main_window import MainWindow
from loudspeakerstudio.ui.updates import UpdateDialog


def entry(tag: str) -> dict[str, object]:
    return dict(
        tag_name=tag,
        draft=False,
        prerelease=True,
        published_at="2026-12-21T00:00:00Z",
        html_url=TAGS + tag,
        body="<b>Plain text</b>",
    )


def test_alpha_five_discovers_schematic_maintenance_release() -> None:
    tag = "v0.1.0-alpha.6"
    data = json.dumps([entry(tag), entry("v0.1.0-alpha.5")]).encode()
    update = available_release(data, "0.1.0a5")
    assert update and update.tag == tag and update.url == TAGS + tag
    assert available_release(data, "0.1.0a6") is None


def test_alpha_six_discovers_enclosure_release() -> None:
    tag = "v0.1.0-alpha.7"
    data = json.dumps([entry(tag), entry("v0.1.0-alpha.6")]).encode()
    update = available_release(data, "0.1.0a6")
    assert update and update.tag == tag and update.url == TAGS + tag
    assert available_release(data, "0.1.0a7") is None


def test_alpha_seven_discovers_passive_radiator_release() -> None:
    tag = "v0.1.0-alpha.8"
    data = json.dumps([entry(tag), entry("v0.1.0-alpha.7")]).encode()
    update = available_release(data, "0.1.0a7")
    assert update and update.tag == tag and update.url == TAGS + tag
    assert available_release(data, "0.1.0a8") is None


def test_alpha_eight_discovers_alpha_nine() -> None:
    tag = "v0.1.0-alpha.9"
    data = json.dumps([entry(tag), entry("v0.1.0-alpha.8")]).encode()
    update = available_release(data, "0.1.0a8")
    assert update and update.tag == tag and update.url == TAGS + tag
    assert available_release(data, "0.1.0a9") is None


def test_published_alphas_and_final() -> None:
    ten = "v0.1.0-alpha.10"
    assert version_key("0.1.0a10") == version_key(ten)
    data = json.dumps(
        [entry("v0.1.0-alpha.9"), entry(ten), dict(entry("v2.0.0"), draft=True)]
    ).encode()
    for current in ("0.1.0a4", "0.1.0a9"):
        latest = available_release(data, current)
        assert latest and latest.tag == ten
    assert available_release(data, "0.1.0a10") is None
    assert available_release(data, "0.1.0") is None
    assert version_key(ten) < version_key("v0.1.0") < version_key("0.1.1a1")


@pytest.mark.parametrize(
    "record",
    [
        None,
        {},
        dict(entry("v1.0.0"), html_url="https://github.com.evil.example/"),
        entry("v1.0.0/../other"),
        dict(entry("v1.0.0"), body=42),
    ],
)
def test_invalid_release(record: object) -> None:
    with pytest.raises(ValueError):
        available_release(json.dumps([record]).encode(), "0.1.0a5")


def test_only_help_action_requests_and_only_button_browses(qtbot: QtBot) -> None:
    tag = "v1.0.0-alpha.10"
    reply = Mock()
    reply.attribute.return_value = 200
    reply.error.return_value = QNetworkReply.NetworkError.NoError
    reply.readAll.return_value = QByteArray(json.dumps([entry(tag)]).encode())
    with (
        patch.object(QNetworkAccessManager, "get", return_value=reply) as get,
        patch.object(QDesktopServices, "openUrl", return_value=True) as browse,
    ):
        window = MainWindow()
        qtbot.addWidget(window)
        action = next(
            a for a in window.findChildren(QAction) if a.text() == "Check for Updates…"
        )
        get.assert_not_called()
        action.trigger()
        get.assert_called_once()
        assert get.call_args.args[0].url() == QUrl(API)
        dialog = window.findChild(UpdateDialog)
        assert dialog and dialog.timer.isActive()
        reply.finished.connect.call_args.args[0]()
        assert not dialog.timer.isActive()
        assert (
            diagnostics.DISPLAY_VERSION in dialog.status.text()
            and tag in dialog.status.text()
        )
        assert dialog.notes.toPlainText() == "<b>Plain text</b>"
        browse.assert_not_called()
        dialog.browse.click()
        browse.assert_called_once_with(QUrl(TAGS + tag))
        dialog.reject()


@pytest.mark.parametrize(
    ("code", "data", "message"),
    [
        (None, b"", "connection"),
        (403, b"", "limiting"),
        (429, b"", "limiting"),
        (200, b"{", "Could not read"),
        (200, json.dumps([entry("v0.1.0-alpha.1")]).encode(), "up to date"),
    ],
)
def test_check_feedback(
    qtbot: QtBot, code: int | None, data: bytes, message: str
) -> None:
    reply = Mock()
    reply.attribute.return_value = code
    reply.error.return_value = (
        QNetworkReply.NetworkError.NoError
        if code
        else QNetworkReply.NetworkError.HostNotFoundError
    )
    reply.readAll.return_value = QByteArray(data)
    parent = MainWindow()
    qtbot.addWidget(parent)
    with patch.object(QNetworkAccessManager, "get", return_value=reply):
        dialog = UpdateDialog(parent)
        reply.finished.connect.call_args.args[0]()
        assert message in dialog.status.text()
        assert dialog.browse.isHidden() and dialog.notes.isHidden()


@pytest.mark.parametrize(
    ("installed", "tag", "newer"),
    [
        ("0.1.0a8", "v0.1.0-alpha.9", True),
        ("0.1.0a9", "v0.1.0-alpha.10", True),
        ("0.1.0a10", "v0.1.0-alpha.11", True),
        ("0.1.0a11", "v0.1.0-alpha.12", True),
        ("0.1.0a12", "v0.1.0-alpha.12", False),
        ("0.1.0a10", "v0.1.0-alpha.9", False),
        ("0.1.0a10", "v0.1.0-alpha.10", False),
        ("0.1.0a10", "v0.1.0-beta.1", True),
        ("0.1.0b1", "v0.1.0-alpha.11", False),
        ("0.1.0b1", "v0.1.0-beta.1", False),
        ("0.1.0b1", "v0.1.0", True),
        ("0.1.0a10", "v0.1.0", True),
    ],
)
def test_release_transitions(installed: str, tag: str, newer: bool) -> None:
    data = json.dumps([dict(entry(tag), prerelease="-" in tag)]).encode()
    result = available_release(data, installed)
    if newer:
        assert result is not None and result.tag == tag
    else:
        assert result is None
