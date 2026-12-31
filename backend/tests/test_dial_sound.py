"""The switch for the sound of the telephone's dial."""

import pytest
from starlette.testclient import TestClient

from app import main
from app.config import _dial_sound


@pytest.mark.parametrize("written, means", [("", ""), (" Computers ", "computers"), ("off", "off"), ("0", "off"), ("no phones", "off")])
def test_what_is_not_understood_turns_it_off(written, means):
    assert _dial_sound(written) == means


def test_the_page_is_told(monkeypatch):
    page = TestClient(main.app)
    monkeypatch.setattr(main, "DIAL_SOUND", "")
    assert page.get("/api/dial").json() == {"heard": ""}
    monkeypatch.setattr(main, "DIAL_SOUND", "computers")
    answer = page.get("/api/dial")
    assert answer.json() == {"heard": "computers"} and answer.headers["cache-control"] == "no-store"
