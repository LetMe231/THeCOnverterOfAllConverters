"""
HTTP routes for file conversion.

Provides:
    GET  /                  - Render the main UI page.
    POST /convert           - Accept a file upload, run the requested
                              conversion, and return the result.
    POST /convert-batch     - Accept multiple file uploads, convert each,
                              and return a ZIP archive.
    GET  /api/conversions   - JSON list of available conversions,
                              optionally filtered by input extension.
"""

import io
import os
import logging
import zipfile

from flask import (
    Blueprint,
    current_app,
    render_template,
    request,
    send_file,
    abort,
    jsonify,
)
from werkzeug.utils import secure_filename

from .utils.files import unique_name, save_upload
from .converters.registry import get_conversion, outputs_for_input_ext, all_conversions

logger = logging.getLogger(__name__)

bp = Blueprint("main", __name__)


# -- Pages -----------------------------------------------------------------


@bp.get("/")
def index():
    """Render the main single-page application."""
    return render_template("index.html")


# -- API -------------------------------------------------------------------


@bp.post("/convert")
def convert():
    """Accept a file and a conversion key, execute, and return the output.

    Form fields:
        file        - The uploaded file (multipart).
        conversion  - The registry key of the desired conversion.
        bitrate     - (optional) Audio bitrate, e.g. ``192k``.
        crf         - (optional) H.264 CRF quality value (18-28).
        quality     - (optional) Image quality (1-100).

    Returns:
        The converted file as an attachment download.
    """
    # -- Validate upload ---------------------------------------------------
    if "file" not in request.files:
        abort(400, "No file field in request.")
    f = request.files["file"]
    if not f or not f.filename:
        abort(400, "No file selected.")

    # -- Validate conversion choice ----------------------------------------
    conversion_key = request.form.get("conversion", "").strip()
    if not conversion_key:
        abort(400, "No conversion selected.")

    try:
        conv = get_conversion(conversion_key)
    except KeyError:
        abort(400, f"Unsupported conversion: {conversion_key}")

    upload_dir = current_app.config["UPLOAD_DIR"]
    output_dir = current_app.config["OUTPUT_DIR"]

    # -- Save upload with a unique filename --------------------------------
    safe_name = secure_filename(f.filename)
    if not safe_name:
        abort(400, "Invalid filename.")

    in_name = unique_name(safe_name)
    in_path = os.path.join(upload_dir, in_name)
    save_upload(f, in_path)

    # -- Build output path -------------------------------------------------
    base = os.path.splitext(in_name)[0]
    out_name = f"{base}.{conv.output_ext}"
    out_path = os.path.join(output_dir, out_name)

    # -- Gather optional parameters ----------------------------------------
    options = _parse_options(request.form.get)

    # -- Execute conversion ------------------------------------------------
    try:
        conv.run(in_path, out_path, options)
    except Exception as exc:
        logger.exception("Conversion failed for %s -> %s", conversion_key, out_name)
        return jsonify({"error": str(exc)}), 500

    # -- Return converted file ---------------------------------------------
    if not os.path.isfile(out_path):
        logger.error("Output file not found: %s", out_path)
        return jsonify({"error": "Conversion produced no output file."}), 500

    return send_file(
        os.path.abspath(out_path), as_attachment=True, download_name=out_name
    )


# -- Batch conversion ------------------------------------------------------


def _parse_options(form_get) -> dict:
    """Extract and parse the shared option fields from a form."""
    options: dict = {
        "bitrate":     form_get("bitrate"),
        "crf":         form_get("crf"),
        "quality":     form_get("quality"),
        "width":       form_get("width"),
        "height":      form_get("height"),
        "rotate":      form_get("rotate"),
        "flip":        form_get("flip"),
        "crop_aspect": form_get("crop_aspect"),
        "brightness":  form_get("brightness"),
        "contrast":    form_get("contrast"),
        "saturation":  form_get("saturation"),
        "gamma":       form_get("gamma"),
        "blur":        form_get("blur"),
        "sharpen":     form_get("sharpen"),
        "noise":       form_get("noise"),
        "posterize":   form_get("posterize"),
        "pixelate":    form_get("pixelate"),
        "grayscale":   form_get("grayscale"),
        "sepia":       form_get("sepia"),
        "invert":      form_get("invert"),
        "vignette":    form_get("vignette"),
        "png_compression":   form_get("png_compression"),
        "jpeg_subsampling":  form_get("jpeg_subsampling"),
        "webp_lossless":     form_get("webp_lossless"),
        "webp_preset":       form_get("webp_preset"),
        "tiff_compression":  form_get("tiff_compression"),
        "gif_colors":        form_get("gif_colors"),
        "gif_dither":        form_get("gif_dither"),
    }

    _FALSY = (None, "", "null", "none")
    options = {k: v for k, v in options.items() if v not in _FALSY}

    for int_key in ("crf", "quality", "width", "height", "rotate",
                    "noise", "posterize", "pixelate", "gif_colors"):
        if int_key in options:
            try:
                val = int(options[int_key])
                options[int_key] = val if val != 0 else None
            except ValueError:
                pass
    options = {k: v for k, v in options.items() if v is not None}

    for float_key in ("brightness", "contrast", "saturation", "gamma",
                      "blur", "sharpen"):
        if float_key in options:
            try:
                options[float_key] = float(options[float_key])
            except ValueError:
                pass
    _FLOAT_DEFAULTS = {"brightness": 0.0, "contrast": 1.0,
                       "saturation": 1.0, "gamma": 1.0,
                       "blur": 0.0, "sharpen": 0.0}
    for k, default in _FLOAT_DEFAULTS.items():
        if options.get(k) == default:
            options.pop(k, None)

    for bool_key in ("grayscale", "sepia", "invert", "vignette"):
        if bool_key in options:
            options[bool_key] = options[bool_key] in ("true", "1", "on")

    if "crop_aspect" in options:
        ca = options["crop_aspect"]
        if ":" not in ca or ca == "none":
            options.pop("crop_aspect", None)

    return options


@bp.post("/convert-batch")
def convert_batch():
    """Accept multiple files, convert each with the same settings, return ZIP.

    Form fields:
        file        - One or more uploaded files (multipart, same field name).
        conversion  - The registry key of the desired conversion.
        (plus the same optional parameters as /convert)

    Returns:
        A ZIP archive containing all converted files.
    """
    files = request.files.getlist("file")
    if not files or all(not f.filename for f in files):
        return jsonify({"error": "No files uploaded."}), 400

    conversion_key = request.form.get("conversion", "").strip()
    if not conversion_key:
        return jsonify({"error": "No conversion selected."}), 400

    try:
        conv = get_conversion(conversion_key)
    except KeyError:
        return jsonify({"error": f"Unsupported conversion: {conversion_key}"}), 400

    upload_dir = current_app.config["UPLOAD_DIR"]
    output_dir = current_app.config["OUTPUT_DIR"]
    options = _parse_options(request.form.get)

    results = []   # list of (display_name, out_path)
    errors = []

    for f in files:
        if not f or not f.filename:
            continue

        safe_name = secure_filename(f.filename)
        if not safe_name:
            errors.append(f"{f.filename}: invalid filename")
            continue

        in_name = unique_name(safe_name)
        in_path = os.path.join(upload_dir, in_name)
        save_upload(f, in_path)

        base = os.path.splitext(in_name)[0]
        out_name = f"{base}.{conv.output_ext}"
        out_path = os.path.join(output_dir, out_name)

        try:
            conv.run(in_path, out_path, options)
            if os.path.isfile(out_path):
                # Use original filename base for the zip entry
                orig_base = os.path.splitext(secure_filename(f.filename))[0]
                display_name = f"{orig_base}.{conv.output_ext}"
                results.append((display_name, out_path))
            else:
                errors.append(f"{f.filename}: conversion produced no output")
        except Exception as exc:
            logger.exception("Batch conversion failed for %s", f.filename)
            errors.append(f"{f.filename}: {exc}")

    if not results:
        msg = "All conversions failed."
        if errors:
            msg += " " + "; ".join(errors)
        return jsonify({"error": msg}), 500

    # -- Single file: return directly without zipping ----------------------
    if len(results) == 1:
        display_name, out_path = results[0]
        resp = send_file(
            os.path.abspath(out_path),
            as_attachment=True,
            download_name=display_name,
        )
        if errors:
            resp.headers["X-Partial-Errors"] = "; ".join(errors)
        return resp

    # -- Multiple files: pack into a ZIP -----------------------------------
    zip_buffer = io.BytesIO()
    seen_names = {}
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for display_name, out_path in results:
            # De-duplicate names inside the zip
            if display_name in seen_names:
                seen_names[display_name] += 1
                name_base, name_ext = os.path.splitext(display_name)
                display_name = f"{name_base} ({seen_names[display_name]}){name_ext}"
            else:
                seen_names[display_name] = 0
            zf.write(out_path, display_name)

    zip_buffer.seek(0)
    zip_name = f"converted-{len(results)}-files.zip"

    resp = send_file(
        zip_buffer,
        mimetype="application/zip",
        as_attachment=True,
        download_name=zip_name,
    )
    if errors:
        resp.headers["X-Partial-Errors"] = "; ".join(errors)
    return resp


@bp.get("/api/conversions")
def api_conversions():
    """Return available conversions as JSON.

    Query params:
        ext - (optional) Filter by input file extension (without dot).

    Returns:
        JSON array of ``{key, label, output_ext, engine, category}`` objects.
    """
    ext = request.args.get("ext", "").lower().lstrip(".")
    conversions = outputs_for_input_ext(ext) if ext else all_conversions()
    return jsonify(
        [
            {
                "key": c.key,
                "label": c.label,
                "output_ext": c.output_ext,
                "engine": c.engine,
                "category": c.category,
            }
            for c in conversions
        ]
    )
