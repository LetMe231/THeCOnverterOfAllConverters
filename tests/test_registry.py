"""Tests for app/converters/registry.py"""

import pytest
from app.converters import registry as reg_module
from app.converters.registry import (
    Conversion,
    all_conversions,
    get_conversion,
    outputs_for_input_ext,
    register,
)


def _noop(inp, out, opts):
    pass


def _make(key, label, input_exts=("txt",), output_ext="out", engine="test", category="test"):
    return Conversion(key=key, label=label, input_exts=input_exts,
                      output_ext=output_ext, engine=engine, category=category, run=_noop)


@pytest.fixture(autouse=True)
def clean_registry(monkeypatch):
    """Give every test an isolated empty registry, restored after."""
    monkeypatch.setattr(reg_module, "_registry", {})


class TestRegister:
    def test_registered_conversion_is_retrievable(self):
        conv = _make("my_key", "My Label")
        register(conv)
        assert get_conversion("my_key") is conv

    def test_register_overwrites_duplicate_key(self):
        conv1 = _make("k", "First")
        conv2 = _make("k", "Second")
        register(conv1)
        register(conv2)
        assert get_conversion("k").label == "Second"

    def test_multiple_conversions_stored_independently(self):
        a = _make("a", "Alpha")
        b = _make("b", "Beta")
        register(a)
        register(b)
        assert get_conversion("a") is a
        assert get_conversion("b") is b


class TestGetConversion:
    def test_unknown_key_raises_key_error(self):
        with pytest.raises(KeyError):
            get_conversion("does_not_exist")

    def test_returns_exact_conversion_object(self):
        conv = _make("exact", "Exact")
        register(conv)
        assert get_conversion("exact") is conv


class TestAllConversions:
    def test_empty_registry_returns_empty_list(self):
        assert all_conversions() == []

    def test_sorted_alphabetically_by_label(self):
        for label in ("Zebra", "Apple", "Mango"):
            register(_make(label.lower(), label))
        labels = [c.label for c in all_conversions()]
        assert labels == ["Apple", "Mango", "Zebra"]

    def test_sort_is_case_insensitive(self):
        for label in ("zebra", "Apple", "mango"):
            register(_make(label + "_k", label))
        labels = [c.label for c in all_conversions()]
        assert labels == sorted(labels, key=str.lower)

    def test_single_entry(self):
        conv = _make("solo", "Solo")
        register(conv)
        assert all_conversions() == [conv]


class TestOutputsForInputExt:
    def test_returns_matching_conversions(self):
        conv = _make("a2b", "A to B", input_exts=("mp3", "flac"))
        register(conv)
        assert conv in outputs_for_input_ext("mp3")
        assert conv in outputs_for_input_ext("flac")

    def test_strips_leading_dot(self):
        conv = _make("wav_out", "To WAV", input_exts=("mp3",))
        register(conv)
        assert conv in outputs_for_input_ext(".mp3")

    def test_case_insensitive(self):
        conv = _make("mp3_out", "To MP3", input_exts=("mp3",))
        register(conv)
        assert conv in outputs_for_input_ext("MP3")
        assert conv in outputs_for_input_ext("Mp3")

    def test_no_match_returns_empty_list(self):
        register(_make("pdf_out", "To PDF", input_exts=("docx",)))
        assert outputs_for_input_ext("xyz") == []

    def test_empty_registry_returns_empty_list(self):
        assert outputs_for_input_ext("mp3") == []

    def test_excludes_non_matching_conversions(self):
        mp3_conv = _make("to_wav", "To WAV", input_exts=("mp3",))
        img_conv = _make("to_png", "To PNG", input_exts=("jpg",))
        register(mp3_conv)
        register(img_conv)
        results = outputs_for_input_ext("mp3")
        assert mp3_conv in results
        assert img_conv not in results
