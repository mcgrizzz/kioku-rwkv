"""kioku.windows: desktop dialogs fitted to a phone's screen. What is too wide
wraps or goes on rows of its own, what is too tall scrolls."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from types import SimpleNamespace

import aqt
import pytest
from PyQt6.QtCore import QRect
from PyQt6.QtWidgets import (
    QApplication,
    QBoxLayout,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from kioku import windows

app = QApplication.instance() or QApplication([])
PORTRAIT = QRect(0, 0, 390, 763)
LANDSCAPE = QRect(0, 0, 763, 369)
LONG = "Show fuzz delta next to answer button intervals, and a little more text"


@pytest.fixture
def show(monkeypatch):  # type: ignore[no-untyped-def]
    monkeypatch.setattr(aqt, "mw", SimpleNamespace(rect=lambda: PORTRAIT, contentsRect=lambda: PORTRAIT))
    monkeypatch.setattr(windows, "_rest", None)
    monkeypatch.setattr(windows, "_screen_available", lambda: PORTRAIT)
    manager = windows.WindowManager(app)
    shown: list[QWidget] = []

    def show(dialog: QWidget, screen: QRect = PORTRAIT) -> None:
        monkeypatch.setattr(windows, "_screen_available", lambda: screen)
        if dialog.isVisible():
            manager._adopt(dialog)
        else:
            shown.append(dialog)
            dialog.show()
        for _ in range(5):
            app.processEvents()

    yield show
    for dialog in shown:
        dialog.close()
    app.removeEventFilter(manager)


class Filler(QScrollArea):
    """Makes a dialog fill the screen instead of showing as a card."""


def dialog_of(*rows: QWidget | QBoxLayout | QGridLayout) -> QDialog:
    dialog = QDialog()
    layout = QVBoxLayout(dialog)
    for row in rows:
        layout.addWidget(row) if isinstance(row, QWidget) else layout.addLayout(row)
    layout.addWidget(Filler())
    return dialog


def test_check_box_text_wraps_to_the_screen(show) -> None:  # type: ignore[no-untyped-def]
    text = "\U0001f600 " + LONG  # an emoji: two of Qt's characters, one of Python's
    box = QCheckBox(text)
    dialog = dialog_of(box)
    show(dialog)
    assert box.text().count("\n") == 1 and box.text().replace("\n", " ") == text
    assert box.sizeHint().width() <= dialog.width()
    show(dialog, LANDSCAPE)
    assert box.text() == text


def test_check_box_text_changed_later_is_kept(show) -> None:  # type: ignore[no-untyped-def]
    box = QCheckBox(LONG)
    dialog = dialog_of(box)
    show(dialog)
    box.setText("Short")
    show(dialog, LANDSCAPE)
    assert box.text() == "Short"


def field(width: int) -> QPushButton:
    button = QPushButton()
    button.setFixedWidth(width)
    return button


def test_row_wraps_its_labels_before_it_stacks(show) -> None:  # type: ignore[no-untyped-def]
    rows = []
    for width in (100, 290, 360):
        row = QHBoxLayout()
        row.addWidget(QLabel("Answer times over"))
        row.addWidget(field(width))
        rows.append(row)
    show(dialog_of(*rows))
    down = QBoxLayout.Direction.TopToBottom
    assert [row.itemAt(0).widget().wordWrap() for row in rows] == [False, True, True]
    assert [row.direction() == down for row in rows] == [False, False, True]


def test_grid_too_wide_puts_labels_above_their_fields(show) -> None:  # type: ignore[no-untyped-def]
    grid = QGridLayout()
    cells = [QLabel("Sort"), field(360), QLabel("Limit"), field(80)]
    for i, cell in enumerate(cells):
        grid.addWidget(cell, i // 2, i % 2)
    show(dialog_of(grid))
    assert [grid.getItemPosition(grid.indexOf(c))[:2] for c in cells] == [(i, 0) for i in range(4)]


def test_combo_box_can_get_narrower_than_its_longest_entry(show) -> None:  # type: ignore[no-untyped-def]
    combo = QComboBox()
    combo.addItem(LONG)
    combo.minimumSizeHint()  # Qt keeps this one
    row = QHBoxLayout()
    row.addWidget(QLabel("Format"))
    row.addWidget(combo)
    show(dialog_of(row))
    assert row.direction() == QBoxLayout.Direction.LeftToRight


def test_box_with_a_fixed_height_grows_with_its_text(show) -> None:  # type: ignore[no-untyped-def]
    group = QGroupBox("AnkiHub")
    group.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
    text = QLabel(LONG * 8)
    text.setWordWrap(True)
    row = QHBoxLayout(group)
    row.addWidget(text)
    row.addWidget(QPushButton("Log In"))
    show(dialog_of(group))
    assert text.height() >= text.heightForWidth(text.width())


def test_dialog_too_tall_scrolls_above_its_buttons(show) -> None:  # type: ignore[no-untyped-def]
    dialog = QDialog()
    layout = QVBoxLayout(dialog)
    fields = [QLineEdit() for _ in range(12)]
    for field in fields:
        layout.addWidget(field)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
    layout.addWidget(buttons)
    show(dialog)
    assert dialog.findChild(QScrollArea, windows.SCROLL_BODY) is None  # it fits
    fields[3].setFocus()

    show(dialog, LANDSCAPE)
    scroll = dialog.findChild(QScrollArea, windows.SCROLL_BODY)
    assert dialog.size() == LANDSCAPE.size()
    assert scroll.isAncestorOf(fields[0]) and scroll.verticalScrollBar().maximum() > 0
    assert not scroll.isAncestorOf(buttons)
    assert buttons.geometry().bottom() < dialog.height()
    assert dialog.focusWidget() is fields[3]


def test_window_that_resizes_itself_fills_the_screen_again(show) -> None:  # type: ignore[no-untyped-def]
    # the RWKV fork's research invitation, when its details open
    dialog = dialog_of(QLabel("text"))
    show(dialog)
    dialog.adjustSize()
    assert dialog.size() != PORTRAIT.size()
    app.processEvents()
    assert dialog.size() == PORTRAIT.size()
