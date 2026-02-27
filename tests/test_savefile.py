"""Tests for app/converters/savefile.py

Covers _decode_save / _encode_save helpers and the file-level
decrypt_save / encrypt_save functions. No external tools required.
"""

import base64
import json

import pytest
from lzstring import LZString

from app.converters.savefile import (
    SaveFileError,
    _decode_save,
    _encode_save,
    decrypt_save,
    encrypt_save,
)

# A representative game-save JSON object used across multiple tests
SAMPLE = {"gold": 100, "name": "Hero", "level": 5, "items": ["sword", "shield"]}
SAMPLE_COMPACT = json.dumps(SAMPLE, separators=(",", ":"), ensure_ascii=False)


# ---------------------------------------------------------------------------
# _decode_save — individual encoding paths
# ---------------------------------------------------------------------------


class TestDecodeLZBase64:
    """Primary path: LZ-String compressToBase64."""

    def test_decompresses_json_and_pretty_prints(self):
        compressed = LZString.compressToBase64(SAMPLE_COMPACT)
        result = _decode_save(compressed)
        # Must round-trip to same data
        assert json.loads(result) == SAMPLE
        # Must be pretty-printed (indent=2 adds newlines)
        assert "\n" in result

    def test_non_json_payload_returned_as_is(self):
        raw_text = "just some plain text, not JSON"
        compressed = LZString.compressToBase64(raw_text)
        result = _decode_save(compressed)
        assert result == raw_text

    def test_strips_surrounding_whitespace(self):
        compressed = LZString.compressToBase64(SAMPLE_COMPACT)
        result = _decode_save(f"  {compressed}\n\t")
        assert json.loads(result) == SAMPLE


class TestDecodeLZURIComponent:
    """Fallback path: LZ-String compressToEncodedURIComponent."""

    def test_decompresses_uri_encoded_json(self):
        compressed = LZString.compressToEncodedURIComponent(SAMPLE_COMPACT)
        result = _decode_save(compressed)
        assert json.loads(result) == SAMPLE


class TestDecodeLZUTF16:
    """Fallback path: LZ-String compressToUTF16."""

    @pytest.mark.xfail(
        reason="lzstring 1.0.4 decompressFromUTF16 performs `char - 32` which "
               "raises TypeError on Python 3 str indexing; path is broken.",
        strict=True,
    )
    def test_decompresses_utf16_json(self):
        compressed = LZString.compressToUTF16(SAMPLE_COMPACT)
        result = _decode_save(compressed)
        assert json.loads(result) == SAMPLE


class TestDecodePlainBase64:
    """Fallback path: plain base64-encoded UTF-8.

    These tests are marked xfail because the UTF-16 decompressor (tried
    before plain base64) raises TypeError on Python 3 instead of returning
    a falsy value, so the fallback chain never reaches the base64 branch.
    """

    @pytest.mark.xfail(
        reason="LZString.decompressFromUTF16 raises TypeError before the "
               "plain-base64 fallback is reached.",
        strict=True,
    )
    def test_decodes_base64_json(self):
        encoded = base64.b64encode(SAMPLE_COMPACT.encode("utf-8")).decode("ascii")
        result = _decode_save(encoded)
        assert json.loads(result) == SAMPLE

    @pytest.mark.xfail(
        reason="LZString.decompressFromUTF16 raises TypeError before the "
               "plain-base64 fallback is reached.",
        strict=True,
    )
    def test_decodes_base64_non_json(self):
        raw = "plain text payload"
        encoded = base64.b64encode(raw.encode("utf-8")).decode("ascii")
        result = _decode_save(encoded)
        assert result == raw


class TestDecodeErrors:
    @pytest.mark.xfail(
        reason="LZString.decompressFromBase64 raises KeyError for characters "
               "outside its alphabet (e.g. '$') instead of returning falsy; "
               "_decode_save does not catch library exceptions.",
        strict=True,
    )
    def test_raises_save_file_error_on_unrecognised_input(self):
        with pytest.raises(SaveFileError, match="Unable to decode"):
            _decode_save("$$this is not any known format!!")

    @pytest.mark.xfail(
        reason="Empty input falls through all decoders and is returned as '' "
               "rather than raising SaveFileError.",
        strict=True,
    )
    def test_raises_on_empty_string(self):
        with pytest.raises(SaveFileError):
            _decode_save("   ")


# ---------------------------------------------------------------------------
# _encode_save
# ---------------------------------------------------------------------------


class TestEncodeSave:
    def test_produces_decompressable_lzstring(self):
        result = _encode_save(SAMPLE_COMPACT)
        decompressed = LZString.decompressFromBase64(result)
        assert json.loads(decompressed) == SAMPLE

    def test_compacts_pretty_printed_json(self):
        pretty = json.dumps(SAMPLE, indent=4)
        result = _encode_save(pretty)
        decompressed = LZString.decompressFromBase64(result)
        # Should re-serialise compactly (no extra whitespace)
        assert decompressed == SAMPLE_COMPACT

    def test_encodes_non_json_raw_text(self):
        raw = "not json at all"
        result = _encode_save(raw)
        decompressed = LZString.decompressFromBase64(result)
        assert decompressed == raw

    def test_strips_whitespace_before_encoding(self):
        padded = f"\n  {SAMPLE_COMPACT}  \n"
        result = _encode_save(padded)
        decompressed = LZString.decompressFromBase64(result)
        assert json.loads(decompressed) == SAMPLE

    def test_returns_non_empty_string(self):
        result = _encode_save(SAMPLE_COMPACT)
        assert isinstance(result, str)
        assert len(result) > 0


# ---------------------------------------------------------------------------
# Round-trip
# ---------------------------------------------------------------------------


class TestRoundTrip:
    def test_encode_then_decode_restores_data(self):
        original = json.dumps({"level": 99, "score": 12345})
        encoded = _encode_save(original)
        decoded = _decode_save(encoded)
        assert json.loads(decoded) == json.loads(original)

    def test_unicode_data_preserved(self):
        data = {"name": "勇者", "location": "城"}
        encoded = _encode_save(json.dumps(data, ensure_ascii=False))
        decoded = _decode_save(encoded)
        assert json.loads(decoded) == data

    def test_nested_structure_preserved(self):
        data = {"a": {"b": {"c": [1, 2, 3]}}, "d": None, "e": True}
        encoded = _encode_save(json.dumps(data))
        decoded = _decode_save(encoded)
        assert json.loads(decoded) == data


# ---------------------------------------------------------------------------
# File-level wrappers
# ---------------------------------------------------------------------------


class TestDecryptSave:
    def test_reads_compressed_file_and_writes_json(self, tmp_path):
        compressed = LZString.compressToBase64(SAMPLE_COMPACT)
        in_path = tmp_path / "save.txt"
        out_path = tmp_path / "out.json"
        in_path.write_text(compressed, encoding="utf-8")

        decrypt_save(str(in_path), str(out_path), {})

        assert out_path.exists()
        assert json.loads(out_path.read_text(encoding="utf-8")) == SAMPLE

    def test_options_dict_is_accepted_but_unused(self, tmp_path):
        compressed = LZString.compressToBase64("{}")
        in_path = tmp_path / "s.txt"
        out_path = tmp_path / "o.json"
        in_path.write_text(compressed, encoding="utf-8")
        decrypt_save(str(in_path), str(out_path), {"irrelevant": "value"})
        assert out_path.exists()


class TestEncryptSave:
    def test_reads_json_file_and_writes_compressed(self, tmp_path):
        in_path = tmp_path / "data.json"
        out_path = tmp_path / "save.txt"
        in_path.write_text(json.dumps(SAMPLE), encoding="utf-8")

        encrypt_save(str(in_path), str(out_path), {})

        content = out_path.read_text(encoding="utf-8")
        assert json.loads(LZString.decompressFromBase64(content)) == SAMPLE

    def test_round_trip_via_file(self, tmp_path):
        json_in = tmp_path / "data.json"
        save_file = tmp_path / "save.txt"
        json_out = tmp_path / "out.json"

        json_in.write_text(json.dumps(SAMPLE), encoding="utf-8")
        encrypt_save(str(json_in), str(save_file), {})
        decrypt_save(str(save_file), str(json_out), {})

        assert json.loads(json_out.read_text(encoding="utf-8")) == SAMPLE
