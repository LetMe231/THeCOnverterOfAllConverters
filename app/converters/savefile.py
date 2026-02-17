"""
Save-file decoder / encoder for browser-game saves.

Most browser / online games (Twine, SugarCube, Ren'Py-web, …) export
save-data as a ``.save.txt`` that contains JSON compressed with the
JavaScript **LZ-String** library (``compressToBase64``).

This module provides two conversions:

* **Decrypt (decode):**  ``.save.txt`` → ``.json``
  Decompresses the LZ-String payload and pretty-prints the resulting JSON.

* **Encrypt (encode):** ``.json`` → ``.save.txt``
  Takes a (possibly edited) JSON file and re-compresses it back to
  an LZ-String base64 blob so the game can load it again.
"""

import json
from lzstring import LZString
from .registry import Conversion, register


class SaveFileError(RuntimeError):
    """Raised when decoding or encoding a save file fails."""


# =========================================================================
#  Helpers
# =========================================================================

def _decode_save(raw: str) -> str:
    """Decompress an LZ-String-base64 blob and return pretty JSON.

    Falls back to plain base64 → UTF-8 if LZ-String doesn't work.
    """
    raw = raw.strip()

    # ---- LZ-String compressToBase64 (most common) -----------------------
    result = LZString.decompressFromBase64(raw)
    if result:
        # Try to pretty-print if it's valid JSON
        try:
            obj = json.loads(result)
            return json.dumps(obj, indent=2, ensure_ascii=False)
        except (json.JSONDecodeError, TypeError):
            # Valid decompression but not JSON – return as-is
            return result

    # ---- LZ-String compressToEncodedURIComponent ------------------------
    result = LZString.decompressFromEncodedURIComponent(raw)
    if result:
        try:
            obj = json.loads(result)
            return json.dumps(obj, indent=2, ensure_ascii=False)
        except (json.JSONDecodeError, TypeError):
            return result

    # ---- LZ-String compressToUTF16 --------------------------------------
    result = LZString.decompressFromUTF16(raw)
    if result:
        try:
            obj = json.loads(result)
            return json.dumps(obj, indent=2, ensure_ascii=False)
        except (json.JSONDecodeError, TypeError):
            return result

    # ---- Plain base64 ----------------------------------------------------
    import base64
    try:
        decoded_bytes = base64.b64decode(raw)
        text = decoded_bytes.decode("utf-8")
        try:
            obj = json.loads(text)
            return json.dumps(obj, indent=2, ensure_ascii=False)
        except (json.JSONDecodeError, TypeError):
            return text
    except Exception:
        pass

    raise SaveFileError(
        "Unable to decode save file. The data doesn't match any known "
        "encoding (LZ-String base64, LZ-String URI, LZ-String UTF-16, "
        "or plain base64)."
    )


def _encode_save(json_text: str) -> str:
    """Compress a JSON string back to an LZ-String base64 blob."""
    json_text = json_text.strip()
    # Validate that it's parseable JSON (or at least valid text)
    try:
        obj = json.loads(json_text)
        # Re-serialize compactly to minimise save size
        compact = json.dumps(obj, separators=(",", ":"), ensure_ascii=False)
    except (json.JSONDecodeError, TypeError):
        # Not JSON — encode the raw text as-is
        compact = json_text

    result = LZString.compressToBase64(compact)
    if not result:
        raise SaveFileError("LZ-String compression returned empty output.")
    return result


# =========================================================================
#  Conversion functions
# =========================================================================

def decrypt_save(input_path: str, output_path: str, options: dict) -> None:
    """Decode a .save.txt to readable/editable JSON."""
    with open(input_path, "r", encoding="utf-8") as f:
        raw = f.read()

    decoded = _decode_save(raw)

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(decoded)


def encrypt_save(input_path: str, output_path: str, options: dict) -> None:
    """Encode a JSON file back to .save.txt format."""
    with open(input_path, "r", encoding="utf-8") as f:
        json_text = f.read()

    encoded = _encode_save(json_text)

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(encoded)


# =========================================================================
#  Register conversions
# =========================================================================

_SAVE_EXTS = ("txt", "save")  # .save.txt → ext "txt"; plain .save → ext "save"

register(Conversion(
    key="save_decrypt",
    label="Save File → JSON (Decrypt)",
    input_exts=_SAVE_EXTS,
    output_ext="json",
    engine="lzstring",
    category="savefile",
    run=decrypt_save,
))

register(Conversion(
    key="save_encrypt",
    label="JSON → Save File (Encrypt)",
    input_exts=("json",),
    output_ext="save.txt",
    engine="lzstring",
    category="savefile",
    run=encrypt_save,
))
