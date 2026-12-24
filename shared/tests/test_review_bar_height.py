"""The bottom bar is measured again once a question's Show Answer button is in
it: the FSRS-7/RWKV fork adds it after Anki has measured the bar."""

from __future__ import annotations

from types import SimpleNamespace

import aqt
from aqt import gui_hooks

from kioku import patches


def test_bottom_bar_is_measured_with_its_buttons(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    measured: list[bool] = []
    bar = SimpleNamespace(hidden=False, adjustHeightToFit=lambda: measured.append(True))
    monkeypatch.setattr(aqt, "mw", SimpleNamespace(bottomWeb=bar))
    monkeypatch.setattr(gui_hooks.reviewer_did_show_question, "_hooks", [])
    patches._patch_review_bar_height()

    gui_hooks.reviewer_did_show_question(None)
    assert measured == [True]

    # hidden during review (a preference): Anki keeps it 1 px tall
    bar.hidden = True
    gui_hooks.reviewer_did_show_question(None)
    assert measured == [True]
