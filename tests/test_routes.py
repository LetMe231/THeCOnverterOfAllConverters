"""Tests for app/routes.py

Covers:
  - _parse_options() in isolation (pure function)
  - HTTP endpoints via Flask test client (converters are mocked so no
    external tools are required)
"""

import io
import json
import os
import zipfile
from unittest.mock import MagicMock, patch

import pytest
from werkzeug.datastructures import MultiDict

from app.routes import _parse_options


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _form(**kwargs):
    """Return a form.get callable backed by the given keyword arguments."""
    return kwargs.get


def _mock_conv(output_ext="out", side_effect=None):
    """Return a MagicMock resembling a Conversion object."""
    conv = MagicMock()
    conv.output_ext = output_ext
    if side_effect:
        conv.run.side_effect = side_effect
    return conv


def _writing_conv(output_ext="out", content=b"converted"):
    """Return a mock Conversion whose run() writes *content* to the output path."""
    def _run(in_path, out_path, options):
        with open(out_path, "wb") as fh:
            fh.write(content)
    conv = MagicMock()
    conv.output_ext = output_ext
    conv.run = _run
    return conv


# ---------------------------------------------------------------------------
# _parse_options — unit tests (no HTTP)
# ---------------------------------------------------------------------------


class TestParseOptionsFiltering:
    def test_none_values_removed(self):
        opts = _parse_options(_form())
        assert opts == {}

    def test_empty_string_removed(self):
        opts = _parse_options(_form(bitrate=""))
        assert "bitrate" not in opts

    def test_null_string_removed(self):
        opts = _parse_options(_form(bitrate="null"))
        assert "bitrate" not in opts

    def test_none_string_removed(self):
        opts = _parse_options(_form(bitrate="none"))
        assert "bitrate" not in opts

    def test_non_falsy_string_kept(self):
        opts = _parse_options(_form(bitrate="192k"))
        assert opts["bitrate"] == "192k"


class TestParseOptionsIntCoercion:
    def test_crf_coerced_to_int(self):
        assert _parse_options(_form(crf="23"))["crf"] == 23

    def test_quality_coerced_to_int(self):
        assert _parse_options(_form(quality="85"))["quality"] == 85

    def test_width_and_height_coerced(self):
        opts = _parse_options(_form(width="1920", height="1080"))
        assert opts["width"] == 1920
        assert opts["height"] == 1080

    def test_zero_int_removed(self):
        # Zero is treated as "no value" for int fields
        opts = _parse_options(_form(crf="0", width="0"))
        assert "crf" not in opts
        assert "width" not in opts

    def test_non_numeric_int_kept_as_string(self):
        # ValueError is caught silently; value stays as-is
        opts = _parse_options(_form(crf="bad"))
        assert opts["crf"] == "bad"


class TestParseOptionsFloatCoercion:
    def test_brightness_coerced_to_float(self):
        assert _parse_options(_form(brightness="0.5"))["brightness"] == 0.5

    def test_contrast_coerced_to_float(self):
        assert _parse_options(_form(contrast="1.5"))["contrast"] == 1.5

    def test_float_default_brightness_removed(self):
        # brightness default is 0.0
        opts = _parse_options(_form(brightness="0.0"))
        assert "brightness" not in opts

    def test_float_default_contrast_removed(self):
        # contrast default is 1.0
        opts = _parse_options(_form(contrast="1.0"))
        assert "contrast" not in opts

    def test_float_default_saturation_removed(self):
        opts = _parse_options(_form(saturation="1.0"))
        assert "saturation" not in opts

    def test_float_default_gamma_removed(self):
        opts = _parse_options(_form(gamma="1.0"))
        assert "gamma" not in opts

    def test_float_default_blur_removed(self):
        opts = _parse_options(_form(blur="0.0"))
        assert "blur" not in opts

    def test_float_default_sharpen_removed(self):
        opts = _parse_options(_form(sharpen="0.0"))
        assert "sharpen" not in opts

    def test_non_default_float_kept(self):
        opts = _parse_options(_form(brightness="0.3", contrast="1.2"))
        assert opts["brightness"] == pytest.approx(0.3)
        assert opts["contrast"] == pytest.approx(1.2)


class TestParseOptionsBoolCoercion:
    @pytest.mark.parametrize("truthy", ["true", "1", "on"])
    def test_grayscale_truthy_values(self, truthy):
        assert _parse_options(_form(grayscale=truthy))["grayscale"] is True

    def test_grayscale_false_value(self):
        assert _parse_options(_form(grayscale="false"))["grayscale"] is False

    def test_bool_keys_covered(self):
        opts = _parse_options(_form(grayscale="true", sepia="true",
                                    invert="true", vignette="true"))
        assert opts["grayscale"] is True
        assert opts["sepia"] is True
        assert opts["invert"] is True
        assert opts["vignette"] is True


class TestParseOptionsCropAspect:
    def test_valid_ratio_kept(self):
        opts = _parse_options(_form(crop_aspect="16:9"))
        assert opts["crop_aspect"] == "16:9"

    def test_none_string_removed(self):
        opts = _parse_options(_form(crop_aspect="none"))
        assert "crop_aspect" not in opts

    def test_value_without_colon_removed(self):
        opts = _parse_options(_form(crop_aspect="169"))
        assert "crop_aspect" not in opts


# ---------------------------------------------------------------------------
# HTTP endpoints
# ---------------------------------------------------------------------------


class TestIndexRoute:
    def test_get_returns_200(self, client):
        resp = client.get("/")
        assert resp.status_code == 200

    def test_get_returns_html(self, client):
        resp = client.get("/")
        assert b"html" in resp.data.lower()


class TestConvertEndpoint:
    def test_missing_file_field_returns_400(self, client):
        resp = client.post("/convert", data={"conversion": "to_mp3"})
        assert resp.status_code == 400

    def test_missing_conversion_field_returns_400(self, client):
        data = {"file": (io.BytesIO(b"audio"), "test.wav")}
        resp = client.post("/convert", data=data, content_type="multipart/form-data")
        assert resp.status_code == 400

    def test_unknown_conversion_key_returns_400(self, client):
        data = {
            "file": (io.BytesIO(b"audio"), "test.wav"),
            "conversion": "nonexistent_key_xyz",
        }
        resp = client.post("/convert", data=data, content_type="multipart/form-data")
        assert resp.status_code == 400

    def test_successful_conversion_returns_file(self, client, app):
        conv = _writing_conv(output_ext="mp3", content=b"fake-mp3-data")
        with patch("app.routes.get_conversion", return_value=conv):
            data = {
                "file": (io.BytesIO(b"raw-audio"), "clip.wav"),
                "conversion": "to_mp3",
            }
            resp = client.post("/convert", data=data, content_type="multipart/form-data")
        assert resp.status_code == 200
        assert resp.data == b"fake-mp3-data"

    def test_converter_exception_returns_500_json(self, client):
        conv = _mock_conv(output_ext="mp3", side_effect=RuntimeError("ffmpeg died"))
        with patch("app.routes.get_conversion", return_value=conv):
            data = {
                "file": (io.BytesIO(b"audio"), "clip.wav"),
                "conversion": "to_mp3",
            }
            resp = client.post("/convert", data=data, content_type="multipart/form-data")
        assert resp.status_code == 500
        body = json.loads(resp.data)
        assert "error" in body

    def test_no_output_file_produced_returns_500(self, client):
        # run() succeeds but writes nothing
        conv = MagicMock()
        conv.output_ext = "mp3"
        conv.run = lambda i, o, opts: None  # does not write output
        with patch("app.routes.get_conversion", return_value=conv):
            data = {
                "file": (io.BytesIO(b"audio"), "clip.wav"),
                "conversion": "to_mp3",
            }
            resp = client.post("/convert", data=data, content_type="multipart/form-data")
        assert resp.status_code == 500


class TestConvertBatchEndpoint:
    def test_no_files_returns_400(self, client):
        resp = client.post("/convert-batch", data={"conversion": "to_mp3"})
        assert resp.status_code == 400

    def test_missing_conversion_returns_400(self, client):
        data = MultiDict([("file", (io.BytesIO(b"a"), "a.wav"))])
        resp = client.post("/convert-batch", data=data, content_type="multipart/form-data")
        assert resp.status_code == 400

    def test_unknown_conversion_returns_400(self, client):
        data = MultiDict([
            ("file", (io.BytesIO(b"a"), "a.wav")),
            ("conversion", "nope"),
        ])
        resp = client.post("/convert-batch", data=data, content_type="multipart/form-data")
        assert resp.status_code == 400

    def test_single_success_returns_file_directly(self, client):
        conv = _writing_conv(output_ext="mp3", content=b"audio-result")
        with patch("app.routes.get_conversion", return_value=conv):
            data = MultiDict([
                ("file", (io.BytesIO(b"raw"), "clip.wav")),
                ("conversion", "to_mp3"),
            ])
            resp = client.post("/convert-batch", data=data, content_type="multipart/form-data")
        assert resp.status_code == 200
        assert resp.data == b"audio-result"

    def test_multiple_successes_returns_zip(self, client):
        conv = _writing_conv(output_ext="mp3", content=b"audio")
        with patch("app.routes.get_conversion", return_value=conv):
            data = MultiDict([
                ("file", (io.BytesIO(b"raw1"), "clip1.wav")),
                ("file", (io.BytesIO(b"raw2"), "clip2.wav")),
                ("conversion", "to_mp3"),
            ])
            resp = client.post("/convert-batch", data=data, content_type="multipart/form-data")
        assert resp.status_code == 200
        assert resp.content_type == "application/zip"
        zf = zipfile.ZipFile(io.BytesIO(resp.data))
        assert len(zf.namelist()) == 2

    def test_all_conversions_fail_returns_500(self, client):
        conv = _mock_conv(output_ext="mp3", side_effect=RuntimeError("boom"))
        with patch("app.routes.get_conversion", return_value=conv):
            data = MultiDict([
                ("file", (io.BytesIO(b"raw"), "clip.wav")),
                ("conversion", "to_mp3"),
            ])
            resp = client.post("/convert-batch", data=data, content_type="multipart/form-data")
        assert resp.status_code == 500

    def test_partial_failure_sets_error_header(self, client):
        call_count = {"n": 0}

        def _partial_run(in_path, out_path, options):
            call_count["n"] += 1
            if call_count["n"] == 1:
                with open(out_path, "wb") as f:
                    f.write(b"ok")
            else:
                raise RuntimeError("second file failed")

        conv = MagicMock()
        conv.output_ext = "mp3"
        conv.run = _partial_run

        with patch("app.routes.get_conversion", return_value=conv):
            data = MultiDict([
                ("file", (io.BytesIO(b"raw1"), "a.wav")),
                ("file", (io.BytesIO(b"raw2"), "b.wav")),
                ("conversion", "to_mp3"),
            ])
            resp = client.post("/convert-batch", data=data, content_type="multipart/form-data")

        assert resp.status_code == 200
        assert "X-Partial-Errors" in resp.headers


class TestApiConversionsEndpoint:
    def test_returns_200_json(self, client):
        resp = client.get("/api/conversions")
        assert resp.status_code == 200
        assert resp.content_type.startswith("application/json")

    def test_returns_list(self, client):
        resp = client.get("/api/conversions")
        data = json.loads(resp.data)
        assert isinstance(data, list)

    def test_each_item_has_required_fields(self, client):
        data = json.loads(client.get("/api/conversions").data)
        required = {"key", "label", "output_ext", "engine", "category"}
        for item in data:
            assert required <= item.keys(), f"Missing fields in {item}"

    def test_ext_filter_returns_subset(self, client):
        all_data = json.loads(client.get("/api/conversions").data)
        mp3_data = json.loads(client.get("/api/conversions?ext=mp3").data)
        # Filtered list must be a non-empty subset of all conversions
        assert len(mp3_data) > 0
        assert len(mp3_data) <= len(all_data)

    def test_ext_filter_with_leading_dot(self, client):
        resp = client.get("/api/conversions?ext=.mp3")
        assert resp.status_code == 200
        assert len(json.loads(resp.data)) > 0

    def test_unknown_ext_returns_empty_list(self, client):
        data = json.loads(client.get("/api/conversions?ext=xyz999").data)
        assert data == []
