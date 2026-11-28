"""app.languages must offer exactly the frontend's language list (LanguagePicker.tsx)."""

from __future__ import annotations

import re

import pytest

from app.config import BACKEND_DIR
from app.languages import LANGUAGE_NAMES, base_language, is_supported, language_name

PICKER = BACKEND_DIR.parent / "frontend" / "src" / "components" / "LanguagePicker.tsx"


def frontend_codes() -> list[str]:
    source = PICKER.read_text(encoding="utf-8")
    block = re.search(r"LANGUAGE_CODES\s*:[^=]*=\s*\[(.*?)\]", source, re.S)
    assert block, "LANGUAGE_CODES array not found in LanguagePicker.tsx"
    return re.findall(r"'([^']+)'", block[1])


def test_same_codes_as_the_frontend() -> None:
    if not PICKER.is_file():
        pytest.skip("frontend not checked out")
    codes = frontend_codes()
    assert len(codes) == len(set(codes)) == 141
    assert set(LANGUAGE_NAMES) == set(codes)


def test_names_are_plain_english_names() -> None:
    assert all(name and name != code for code, name in LANGUAGE_NAMES.items())
    assert language_name("uk") == "Ukrainian"
    assert language_name("pt-BR") == "Portuguese"


@pytest.mark.parametrize(
    ("lang", "supported"),
    [
        ("uk", True),
        ("pt-BR", True),
        ("zh-Hant-TW", True),
        ("ckb", True),
        ("fil", True),
        ("xx", False),
        ("tlh", False),
        ("xx-UK", False),
    ],
)
def test_is_supported(lang: str, supported: bool) -> None:
    assert is_supported(lang) is supported


def test_base_language_is_lowercased() -> None:
    assert base_language("PT-br") == "pt"
