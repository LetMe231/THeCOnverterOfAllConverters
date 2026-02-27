"""Tests for app/utils/files.py"""

import io
import re

import pytest
from werkzeug.datastructures import FileStorage

from app.utils.files import unique_name, save_upload


class TestUniqueName:
    def test_basic_format(self):
        result = unique_name("report.pdf")
        # Pattern: <base>-<12 hex chars><ext>
        assert re.match(r"^report-[0-9a-f]{12}\.pdf$", result)

    def test_extension_preserved(self):
        for name, expected_ext in [("audio.mp3", ".mp3"), ("doc.docx", ".docx"), ("img.png", ".png")]:
            assert unique_name(name).endswith(expected_ext)

    def test_suffix_is_12_hex_chars(self):
        result = unique_name("file.txt")
        # Strip known base and extension
        suffix_with_dash = result[len("file") : -len(".txt")]
        assert suffix_with_dash.startswith("-")
        suffix = suffix_with_dash[1:]
        assert len(suffix) == 12
        assert all(c in "0123456789abcdef" for c in suffix)

    def test_uniqueness(self):
        names = {unique_name("clip.mp4") for _ in range(200)}
        assert len(names) == 200

    def test_no_extension(self):
        result = unique_name("noext")
        # os.path.splitext("noext") -> ("noext", "")
        assert result.startswith("noext-")
        suffix = result[len("noext-"):]
        assert len(suffix) == 12

    def test_multiple_dots_preserves_last_extension(self):
        # os.path.splitext("archive.tar.gz") -> ("archive.tar", ".gz")
        result = unique_name("archive.tar.gz")
        assert result.endswith(".gz")
        assert result.startswith("archive.tar-")

    def test_base_name_preserved(self):
        result = unique_name("my_video.mp4")
        assert result.startswith("my_video-")


class TestSaveUpload:
    def test_writes_bytes_to_path(self, tmp_path):
        content = b"hello world file content"
        fs = FileStorage(stream=io.BytesIO(content), filename="test.txt")
        out_path = tmp_path / "output.txt"
        save_upload(fs, str(out_path))
        assert out_path.read_bytes() == content

    def test_creates_file_at_path(self, tmp_path):
        fs = FileStorage(stream=io.BytesIO(b"data"), filename="f.bin")
        out_path = tmp_path / "sub" / "file.bin"
        out_path.parent.mkdir()
        save_upload(fs, str(out_path))
        assert out_path.exists()

    def test_empty_file(self, tmp_path):
        fs = FileStorage(stream=io.BytesIO(b""), filename="empty.txt")
        out_path = tmp_path / "empty.txt"
        save_upload(fs, str(out_path))
        assert out_path.read_bytes() == b""
