"""kioku.windows: Anki's progress window (sync, Check Media) gets a Cancel
button, so it shows as a small card instead of filling the screen; Cancel
asks the task to stop as the desktop window's close button does. The card
follows what the task shows in it later."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from types import SimpleNamespace

import aqt
import pytest
from PyQt6.QtCore import QPoint, QRect, Qt
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from kioku import windows
from kioku.windows import _add_cancel, _is_small_dialog

app = QApplication.instance() or QApplication([])


class ProgressDialog(QDialog):
    """Anki's aqt.progress.ProgressDialog: a label and a bar; closing it
    only sets wantCancel."""

    def __init__(self) -> None:
        super().__init__()
        self.wantCancel = False
        self.rows = layout = QVBoxLayout(self)
        self.label = QLabel("Syncing...")
        layout.addWidget(self.label)
        layout.addWidget(QProgressBar())

    def closeEvent(self, evt) -> None:  # type: ignore[no-untyped-def]
        self.wantCancel = True
        evt.ignore()


def test_progress_becomes_a_card_with_cancel() -> None:
    avail = QRect(0, 0, 430, 900)
    dialog = ProgressDialog()
    assert not _is_small_dialog(dialog, avail)
    _add_cancel(dialog)
    assert _is_small_dialog(dialog, avail)
    dialog.show()
    box = dialog.findChild(QDialogButtonBox)
    box.button(QDialogButtonBox.StandardButton.Cancel).click()
    assert dialog.wantCancel
    assert dialog.isVisible()  # stays until the task stops


LONG = "Building RWKV state cache: 12,345/367,890 reviews | elapsed: 1m 02s | remaining: 3m 04s"
PORTRAIT = QRect(0, 0, 390, 763)
LANDSCAPE = QRect(0, 0, 763, 369)


def settle() -> None:
    for _ in range(8):
        app.processEvents()


@pytest.fixture
def progress(monkeypatch):  # type: ignore[no-untyped-def]
    monkeypatch.setattr(aqt, "mw", SimpleNamespace(rect=lambda: PORTRAIT, contentsRect=lambda: PORTRAIT))
    monkeypatch.setattr(windows, "_rest", None)
    monkeypatch.setattr(windows, "_screen_available", lambda: PORTRAIT)
    manager = windows.WindowManager(app)
    dialog = ProgressDialog()
    dialog.setMinimumWidth(520)
    dialog.show()
    settle()

    def rotate(screen: QRect) -> None:
        monkeypatch.setattr(windows, "_screen_available", lambda: screen)
        manager._adopt(dialog)
        settle()

    dialog.rotate = rotate
    yield dialog
    dialog.hide()
    app.removeEventFilter(manager)


def add_bars(dialog: ProgressDialog, count: int) -> list[QProgressBar]:
    bars = [QProgressBar() for _ in range(count)]
    for bar in bars:
        bar.setFixedHeight(40)
        dialog.rows.insertWidget(2, bar)
    settle()
    return bars


def assert_card(dialog: ProgressDialog, screen: QRect = PORTRAIT) -> None:
    assert screen.contains(dialog.geometry())
    assert abs(dialog.geometry().center().x() - screen.center().x()) <= 1
    cancel = dialog.findChild(QDialogButtonBox)
    assert dialog.rect().contains(QRect(cancel.mapTo(dialog, QPoint()), cancel.size()))
    assert dialog.label.height() >= dialog.label.heightForWidth(dialog.label.width())


def test_longer_text_wraps_and_the_card_grows(progress) -> None:  # type: ignore[no-untyped-def]
    height = progress.height()
    progress.label.setText(LONG)
    settle()
    assert_card(progress)
    grown = progress.height()
    assert grown > height
    progress.label.setText("Saving...")
    settle()
    assert progress.height() == grown  # doesn't jump as the texts change


def test_open_card_is_not_fitted_over_and_over(progress, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    progress.label.setText(LONG)
    settle()
    fitted: list[object] = []
    monkeypatch.setattr(windows, "_fit_children", lambda w, _avail: fitted.append(w))
    settle()
    assert not fitted


def test_log_wraps_to_the_screen(progress) -> None:  # type: ignore[no-untyped-def]
    log = QPlainTextEdit()
    log.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
    log.setFixedHeight(100)
    log.setMinimumWidth(553)
    progress.setMinimumWidth(553)
    progress.rows.insertWidget(2, log)
    settle()
    assert_card(progress)
    assert log.lineWrapMode() == QPlainTextEdit.LineWrapMode.WidgetWidth
    progress.rotate(LANDSCAPE)
    assert_card(progress, LANDSCAPE)  # doesn't fill the screen for its log


def test_more_bars_than_fit_scroll_above_cancel(progress) -> None:  # type: ignore[no-untyped-def]
    progress.rotate(LANDSCAPE)
    add_bars(progress, 9)
    assert_card(progress, LANDSCAPE)
    assert progress.findChild(QScrollArea).verticalScrollBar().maximum() > 0


def test_card_follows_a_text_that_wraps_already(progress) -> None:  # type: ignore[no-untyped-def]
    for text in (LONG, LONG + LONG):
        progress.label.setText(text)
        settle()
        assert_card(progress)


def test_open_card_scrolls_after_a_rotation(progress) -> None:  # type: ignore[no-untyped-def]
    add_bars(progress, 9)
    assert progress.findChild(QScrollArea) is None
    progress.rotate(LANDSCAPE)
    assert_card(progress, LANDSCAPE)


def test_card_is_centred_after_it_resizes_itself(progress) -> None:  # type: ignore[no-untyped-def]
    progress.resize(200, 100)
    settle()
    assert_card(progress)


def test_popups_stay_where_they_are(progress) -> None:  # type: ignore[no-untyped-def]
    popup = QWidget(None, Qt.WindowType.Popup)
    row = QVBoxLayout(popup)
    popup.setGeometry(20, 30, 100, 50)
    popup.show()
    row.addWidget(QLabel("More"))
    settle()
    assert popup.pos() == QPoint(20, 30)
    popup.close()
