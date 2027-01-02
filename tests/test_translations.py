"""Tests for the translation files."""

import json
import re
from pathlib import Path

import pytest

FOLDER = Path(__file__).parents[1] / "custom_components/yamaha_soundbar/translations"


def _placeholders(data, path=""):
    """Return the placeholders of every text by its path."""
    if isinstance(data, str):
        return {path: sorted(re.findall(r"{\w+}", data))}
    result = {}
    for key, value in data.items():
        result.update(_placeholders(value, f"{path}/{key}"))
    return result


@pytest.mark.parametrize("language", ["de"])
def test_translation_matches_english(language):
    """Translate every English text and keep its placeholders."""
    english, translated = (
        _placeholders(json.loads((FOLDER / f"{name}.json").read_text("utf-8")))
        for name in ("en", language)
    )
    assert translated == english
