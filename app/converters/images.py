"""
FFmpeg-based image converters.

Uses ``ffmpeg`` (already required for audio/video) to convert between
common image formats.  No additional Python packages needed.

For HEIC/HEIF files, FFmpeg alone often lacks the ``libheif`` demuxer.
This module detects that and falls back to:

1. ``heif-convert`` (from libheif CLI tools), or
2. ``magick`` (ImageMagick 7+)

to first decode HEIC into a temporary PNG, then lets FFmpeg handle the
final conversion to the requested output format.
"""

import os
import shutil
import subprocess
import tempfile
from .registry import Conversion, register


class ImageConversionError(RuntimeError):
    """Raised when an image conversion fails."""


def _run(cmd: list[str]) -> None:
    """Execute an external command and raise on failure."""
    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
    except FileNotFoundError:
        raise ImageConversionError(
            f"'{cmd[0]}' not found. Please install it and ensure it is on your PATH."
        )
    if result.returncode != 0:
        raise ImageConversionError(result.stderr or result.stdout)


def _ffmpeg_supports_heif() -> bool:
    """Return True if the installed FFmpeg can demux HEIF/HEIC."""
    try:
        out = subprocess.run(
            ["ffmpeg", "-hide_banner", "-demuxers"],
            capture_output=True, text=True,
        )
        return "heif" in out.stdout.lower()
    except FileNotFoundError:
        return False


def _find_heic_tool() -> str | None:
    """Return the name of an available HEIC decode tool, or None."""
    for tool in ("heif-convert", "magick"):
        if shutil.which(tool):
            return tool
    return None


def _decode_heic_to_png(input_path: str) -> str:
    """Decode a HEIC/HEIF file to a temporary PNG and return its path.

    Tries ``heif-convert`` first, then ``magick``.
    Raises ``ImageConversionError`` with install instructions if neither
    is available and FFmpeg can't handle it.
    """
    tool = _find_heic_tool()
    tmp = tempfile.mktemp(suffix=".png")

    if tool == "heif-convert":
        _run(["heif-convert", input_path, tmp])
    elif tool == "magick":
        _run(["magick", input_path, tmp])
    else:
        raise ImageConversionError(
            "HEIC/HEIF decoding is not supported by your FFmpeg build. "
            "Install one of these to add HEIC support:\n"
            "  - libheif CLI tools  (provides heif-convert)\n"
            "  - ImageMagick 7+     (provides magick)\n"
            "Then restart the app."
        )
    return tmp


def _is_heic(path: str) -> bool:
    """Check whether a file has a HEIC/HEIF/AVIF extension."""
    ext = os.path.splitext(path)[1].lower().lstrip(".")
    return ext in ("heic", "heif")


_FFMPEG_HEIF = _ffmpeg_supports_heif()


def _convert_image(input_path: str, output_path: str, extra_args: list[str] | None = None,
                   options: dict | None = None) -> None:
    """Core image conversion: handles HEIC fallback and rich image options.

    Supported options (all optional):
        width       - Target width in pixels (0 = auto-scale with height).
        height      - Target height in pixels (0 = auto-scale with width).
        rotate      - Rotation angle: 90, 180, or 270.
        flip        - ``h`` for horizontal, ``v`` for vertical.
        brightness  - Float adjustment (-1.0 … 1.0, 0 = unchanged).
        contrast    - Float multiplier (0.0 … 3.0, 1 = unchanged).
        saturation  - Float multiplier (0.0 … 3.0, 1 = unchanged).
        gamma       - Float (0.1 … 5.0, 1 = unchanged).
        blur        - Gaussian blur radius (0 … 20, 0 = off).
        sharpen     - Unsharp-mask amount (0 … 10, 0 = off).
        noise       - Random noise strength (0 … 100, 0 = off).
        grayscale   - Boolean, desaturate to grey.
        sepia       - Boolean, warm vintage tone.
        invert      - Boolean, invert colours (negative).
        vignette    - Boolean, dark edge vignette.
        posterize   - Colour levels per channel (2 … 256, 0 = off).
        pixelate    - Pixelation factor (2 … 64, 0 = off).
        crop_aspect - Crop to aspect ratio: ``16:9``, ``4:3``, ``1:1``, etc.
    """
    tmp_png = None
    actual_input = input_path

    if _is_heic(input_path) and not _FFMPEG_HEIF:
        tmp_png = _decode_heic_to_png(input_path)
        actual_input = tmp_png

    try:
        cmd = ["ffmpeg", "-y", "-i", actual_input]

        # -- Build video filter chain from options -------------------------
        opts = options or {}
        vf_parts: list[str] = []

        # Crop to aspect ratio (must come before resize)
        crop = opts.get("crop_aspect")
        if crop and ":" in str(crop):
            # FFmpeg crop filter using aspect-ratio math
            vf_parts.append(
                f"crop='if(gt(a,{crop.replace(':', '/')}),ih*{crop.replace(':', '/')},iw)'"
                f":if(gt(a,{crop.replace(':', '/')}),ih,iw/({crop.replace(':', '/')}))"
            )

        # Resolution / resize
        w = opts.get("width")
        h = opts.get("height")
        if w or h:
            sw = str(w) if w else "-1"
            sh = str(h) if h else "-1"
            vf_parts.append(f"scale={sw}:{sh}:flags=lanczos")

        # Rotation
        rot = opts.get("rotate")
        if rot == 90:
            vf_parts.append("transpose=1")
        elif rot == 180:
            vf_parts.append("transpose=1,transpose=1")
        elif rot == 270:
            vf_parts.append("transpose=2")

        # Flip
        flip = opts.get("flip")
        if flip == "h":
            vf_parts.append("hflip")
        elif flip == "v":
            vf_parts.append("vflip")

        # Brightness / contrast / saturation (eq filter)
        brightness = opts.get("brightness", 0.0)
        contrast = opts.get("contrast", 1.0)
        saturation = opts.get("saturation", 1.0)
        gamma = opts.get("gamma", 1.0)

        eq_parts = []
        if brightness != 0.0:
            eq_parts.append(f"brightness={brightness}")
        if contrast != 1.0:
            eq_parts.append(f"contrast={contrast}")
        if saturation != 1.0:
            eq_parts.append(f"saturation={saturation}")
        if gamma != 1.0:
            eq_parts.append(f"gamma={gamma}")
        if eq_parts:
            vf_parts.append("eq=" + ":".join(eq_parts))

        # Gaussian blur
        blur = opts.get("blur", 0)
        if blur and blur > 0:
            # FFmpeg gblur uses sigma
            sigma = max(0.5, min(float(blur), 20.0))
            vf_parts.append(f"gblur=sigma={sigma}")

        # Sharpen (unsharp mask)
        sharpen = opts.get("sharpen", 0)
        if sharpen and float(sharpen) > 0:
            amt = max(0.5, min(float(sharpen), 5.0))
            vf_parts.append(f"unsharp=5:5:{amt}:5:5:0")

        # Random noise
        noise_val = opts.get("noise", 0)
        if noise_val and int(noise_val) > 0:
            strength = max(1, min(int(noise_val), 100))
            vf_parts.append(f"noise=alls={strength}:allf=t+u")

        # Grayscale
        if opts.get("grayscale"):
            vf_parts.append("hue=s=0")

        # Sepia tone
        if opts.get("sepia"):
            vf_parts.append(
                "colorchannelmixer="
                "0.393:0.769:0.189:0:"
                "0.349:0.686:0.168:0:"
                "0.272:0.534:0.131:0"
            )

        # Invert / negative
        if opts.get("invert"):
            vf_parts.append("negate")

        # Vignette
        if opts.get("vignette"):
            vf_parts.append("vignette=PI/4")

        # Posterize (reduce colour levels)
        posterize = opts.get("posterize", 0)
        if posterize and int(posterize) > 0:
            levels = max(2, min(int(posterize), 256))
            # posterize by quantizing via palettegen is complex;
            # use the LUT approach: floor(val/step)*step
            step = 256 // levels
            vf_parts.append(
                f"lutyuv=y='floor(val/{step})*{step}'"
                f":u='floor(val/{step})*{step}'"
                f":v='floor(val/{step})*{step}'"
            )

        # Pixelate
        pixelate = opts.get("pixelate", 0)
        if pixelate and int(pixelate) > 1:
            factor = max(2, min(int(pixelate), 64))
            vf_parts.append(
                f"scale=iw/{factor}:ih/{factor}:flags=neighbor,"
                f"scale=iw*{factor}:ih*{factor}:flags=neighbor"
            )

        if vf_parts:
            cmd.extend(["-vf", ",".join(vf_parts)])

        if extra_args:
            cmd.extend(extra_args)
        cmd.append(output_path)
        _run(cmd)
    finally:
        if tmp_png and os.path.exists(tmp_png):
            os.remove(tmp_png)


# -- Common image extensions -----------------------------------------------

_IMG_EXTS = ("png", "jpg", "jpeg", "webp", "bmp", "tiff", "tif", "gif", "ico", "ppm", "heic", "heif", "avif")


def to_png(input_path: str, output_path: str, options: dict) -> None:
    """Convert image to PNG."""
    extra = []
    comp = options.get("png_compression")
    if comp and comp != "default":
        extra.extend(["-compression_level", str(comp)])
    _convert_image(input_path, output_path, extra_args=extra or None, options=options)


def to_jpeg(input_path: str, output_path: str, options: dict) -> None:
    """Convert image to JPEG."""
    quality = str(options.get("quality", 2))
    extra = ["-q:v", quality]
    subsamp = options.get("jpeg_subsampling")
    if subsamp and subsamp != "default":
        extra.extend(["-pix_fmt", subsamp])
    _convert_image(input_path, output_path, extra, options=options)


def to_webp(input_path: str, output_path: str, options: dict) -> None:
    """Convert image to WebP."""
    extra = []
    lossless = options.get("webp_lossless")
    if lossless == "lossless":
        extra.extend(["-lossless", "1"])
    else:
        quality = str(options.get("quality", 80))
        extra.extend(["-quality", quality])
    preset = options.get("webp_preset")
    if preset and preset != "default":
        extra.extend(["-preset", preset])
    _convert_image(input_path, output_path, extra, options=options)


def to_bmp(input_path: str, output_path: str, options: dict) -> None:
    """Convert image to BMP."""
    _convert_image(input_path, output_path, ["-pix_fmt", "bgr24"], options=options)


def to_tiff(input_path: str, output_path: str, options: dict) -> None:
    """Convert image to TIFF."""
    extra = []
    comp = options.get("tiff_compression")
    if comp and comp not in ("default", "none"):
        extra.extend(["-compression_algo", comp])
    elif comp == "none":
        extra.extend(["-compression_algo", "raw"])
    _convert_image(input_path, output_path, extra_args=extra or None, options=options)


def to_gif(input_path: str, output_path: str, options: dict) -> None:
    """Convert image to GIF with optional palette control."""
    colors = int(options.get("gif_colors", 256))
    dither = options.get("gif_dither", "bayer")
    # Use palettegen/paletteuse for higher quality GIF
    if colors < 256 or dither != "bayer":
        dither_str = f"dither={dither}" if dither != "none" else "dither=none"
        # Two-pass via filtergraph
        opts = options or {}
        _convert_image(
            input_path, output_path,
            extra_args=[
                "-filter_complex",
                f"[0:v]split[a][b];[a]palettegen=max_colors={colors}[p];[b][p]paletteuse={dither_str}"
            ],
            options=opts,
        )
    else:
        _convert_image(input_path, output_path, options=options)


def to_ico(input_path: str, output_path: str, options: dict) -> None:
    """Convert image to ICO (256x256).

    Ignores user width/height since ICO requires specific dimensions.
    Other options (rotate, flip, grayscale) are still applied.
    """
    ico_opts = {k: v for k, v in options.items() if k not in ("width", "height")}
    ico_opts["width"] = 256
    ico_opts["height"] = 256
    _convert_image(input_path, output_path, options=ico_opts)


def to_ppm(input_path: str, output_path: str, options: dict) -> None:
    """Convert image to PPM."""
    _convert_image(input_path, output_path, options=options)


# -- Register all image conversions ----------------------------------------

register(Conversion(
    key="image_to_png", label="Image \u2192 PNG",
    input_exts=_IMG_EXTS, output_ext="png",
    engine="ffmpeg", category="image", run=to_png,
))
register(Conversion(
    key="image_to_jpeg", label="Image \u2192 JPEG",
    input_exts=_IMG_EXTS, output_ext="jpg",
    engine="ffmpeg", category="image", run=to_jpeg,
))
register(Conversion(
    key="image_to_webp", label="Image \u2192 WebP",
    input_exts=_IMG_EXTS, output_ext="webp",
    engine="ffmpeg", category="image", run=to_webp,
))
register(Conversion(
    key="image_to_bmp", label="Image \u2192 BMP",
    input_exts=_IMG_EXTS, output_ext="bmp",
    engine="ffmpeg", category="image", run=to_bmp,
))
register(Conversion(
    key="image_to_tiff", label="Image \u2192 TIFF",
    input_exts=_IMG_EXTS, output_ext="tiff",
    engine="ffmpeg", category="image", run=to_tiff,
))
register(Conversion(
    key="image_to_gif", label="Image \u2192 GIF",
    input_exts=_IMG_EXTS, output_ext="gif",
    engine="ffmpeg", category="image", run=to_gif,
))
register(Conversion(
    key="image_to_ico", label="Image \u2192 ICO (Icon)",
    input_exts=_IMG_EXTS, output_ext="ico",
    engine="ffmpeg", category="image", run=to_ico,
))
register(Conversion(
    key="image_to_ppm", label="Image \u2192 PPM",
    input_exts=_IMG_EXTS, output_ext="ppm",
    engine="ffmpeg", category="image", run=to_ppm,
))
