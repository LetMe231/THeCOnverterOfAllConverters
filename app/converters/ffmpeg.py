"""
FFmpeg-based audio and video converters.

Requires ``ffmpeg`` to be installed and available on the system PATH.
Covers all common audio and video format conversions.
"""

import subprocess
from .registry import Conversion, register


class FFmpegError(RuntimeError):
    """Raised when an ffmpeg subprocess exits with a non-zero code."""


def _run(cmd: list[str]) -> None:
    """Execute an FFmpeg command and raise on failure."""
    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
    except FileNotFoundError:
        raise FFmpegError(
            f"'{cmd[0]}' not found. Please install FFmpeg and ensure it is on your PATH."
        )
    if result.returncode != 0:
        raise FFmpegError(result.stderr or result.stdout)


# -- Audio extensions accepted by most audio converters --------------------

_AUDIO_EXTS = ("mp3", "wav", "flac", "aac", "ogg", "m4a", "wma", "opus", "aiff")
_MEDIA_EXTS = _AUDIO_EXTS + ("mp4", "mkv", "mov", "webm", "avi", "wmv", "ts", "m4v")

# -- Video extensions accepted by video converters -------------------------

_VIDEO_EXTS = ("mp4", "mkv", "mov", "webm", "avi", "wmv", "flv", "ts", "m4v", "ogv")


# =========================================================================
#  Audio conversion functions
# =========================================================================


def to_mp3(input_path: str, output_path: str, options: dict) -> None:
    """Convert any media file to MP3 audio."""
    bitrate = options.get("bitrate", "192k")
    _run(["ffmpeg", "-y", "-i", input_path, "-vn", "-b:a", bitrate, output_path])


def to_wav(input_path: str, output_path: str, options: dict) -> None:
    """Convert any media file to uncompressed WAV audio."""
    _run(["ffmpeg", "-y", "-i", input_path, "-vn", output_path])


def to_flac(input_path: str, output_path: str, options: dict) -> None:
    """Convert any media file to lossless FLAC audio."""
    _run(["ffmpeg", "-y", "-i", input_path, "-vn", "-c:a", "flac", output_path])


def to_aac(input_path: str, output_path: str, options: dict) -> None:
    """Convert any media file to AAC audio (m4a container)."""
    bitrate = options.get("bitrate", "192k")
    _run(["ffmpeg", "-y", "-i", input_path, "-vn", "-c:a", "aac", "-b:a", bitrate, output_path])


def to_ogg(input_path: str, output_path: str, options: dict) -> None:
    """Convert any media file to OGG Vorbis audio."""
    _run(["ffmpeg", "-y", "-i", input_path, "-vn", "-c:a", "libvorbis", "-q:a", "5", output_path])


def to_opus(input_path: str, output_path: str, options: dict) -> None:
    """Convert any media file to Opus audio."""
    bitrate = options.get("bitrate", "128k")
    _run(["ffmpeg", "-y", "-i", input_path, "-vn", "-c:a", "libopus", "-b:a", bitrate, output_path])


def to_aiff(input_path: str, output_path: str, options: dict) -> None:
    """Convert any media file to AIFF audio."""
    _run(["ffmpeg", "-y", "-i", input_path, "-vn", output_path])


def to_wma(input_path: str, output_path: str, options: dict) -> None:
    """Convert any media file to WMA audio."""
    bitrate = options.get("bitrate", "192k")
    _run(["ffmpeg", "-y", "-i", input_path, "-vn", "-c:a", "wmav2", "-b:a", bitrate, output_path])


# =========================================================================
#  Video conversion functions
# =========================================================================


def to_mp4_h264(input_path: str, output_path: str, options: dict) -> None:
    """Convert video to MP4 (H.264 + AAC)."""
    crf = str(options.get("crf", 23))
    _run(["ffmpeg", "-y", "-i", input_path, "-c:v", "libx264", "-crf", crf, "-c:a", "aac", output_path])


def to_webm(input_path: str, output_path: str, options: dict) -> None:
    """Convert video to WebM (VP9 + Opus)."""
    crf = str(options.get("crf", 30))
    _run(["ffmpeg", "-y", "-i", input_path, "-c:v", "libvpx-vp9", "-crf", crf, "-b:v", "0",
           "-c:a", "libopus", output_path])


def to_mkv(input_path: str, output_path: str, options: dict) -> None:
    """Convert video to MKV (H.264 + AAC)."""
    crf = str(options.get("crf", 23))
    _run(["ffmpeg", "-y", "-i", input_path, "-c:v", "libx264", "-crf", crf, "-c:a", "aac", output_path])


def to_avi(input_path: str, output_path: str, options: dict) -> None:
    """Convert video to AVI (MPEG-4 + MP3)."""
    _run(["ffmpeg", "-y", "-i", input_path, "-c:v", "mpeg4", "-q:v", "5", "-c:a", "libmp3lame", output_path])


def to_mov(input_path: str, output_path: str, options: dict) -> None:
    """Convert video to MOV (H.264 + AAC)."""
    crf = str(options.get("crf", 23))
    _run(["ffmpeg", "-y", "-i", input_path, "-c:v", "libx264", "-crf", crf, "-c:a", "aac",
           "-movflags", "+faststart", output_path])


def to_ts(input_path: str, output_path: str, options: dict) -> None:
    """Convert video to MPEG-TS."""
    _run(["ffmpeg", "-y", "-i", input_path, "-c:v", "libx264", "-c:a", "aac", "-f", "mpegts", output_path])


def to_gif(input_path: str, output_path: str, options: dict) -> None:
    """Convert video to animated GIF (first 10 seconds, 12 fps)."""
    _run([
        "ffmpeg", "-y", "-i", input_path,
        "-t", "10", "-vf",
        "fps=12,scale=480:-1:flags=lanczos",
        "-loop", "0", output_path,
    ])


# =========================================================================
#  Register all FFmpeg conversions
# =========================================================================

# -- Audio conversions -----------------------------------------------------

register(Conversion(
    key="audio_to_mp3", label="Audio → MP3",
    input_exts=_MEDIA_EXTS, output_ext="mp3",
    engine="ffmpeg", category="audio", run=to_mp3,
))
register(Conversion(
    key="audio_to_wav", label="Audio → WAV",
    input_exts=_MEDIA_EXTS, output_ext="wav",
    engine="ffmpeg", category="audio", run=to_wav,
))
register(Conversion(
    key="audio_to_flac", label="Audio → FLAC (lossless)",
    input_exts=_MEDIA_EXTS, output_ext="flac",
    engine="ffmpeg", category="audio", run=to_flac,
))
register(Conversion(
    key="audio_to_aac", label="Audio → AAC (M4A)",
    input_exts=_MEDIA_EXTS, output_ext="m4a",
    engine="ffmpeg", category="audio", run=to_aac,
))
register(Conversion(
    key="audio_to_ogg", label="Audio → OGG Vorbis",
    input_exts=_MEDIA_EXTS, output_ext="ogg",
    engine="ffmpeg", category="audio", run=to_ogg,
))
register(Conversion(
    key="audio_to_opus", label="Audio → Opus",
    input_exts=_MEDIA_EXTS, output_ext="opus",
    engine="ffmpeg", category="audio", run=to_opus,
))
register(Conversion(
    key="audio_to_aiff", label="Audio → AIFF",
    input_exts=_MEDIA_EXTS, output_ext="aiff",
    engine="ffmpeg", category="audio", run=to_aiff,
))
register(Conversion(
    key="audio_to_wma", label="Audio → WMA",
    input_exts=_MEDIA_EXTS, output_ext="wma",
    engine="ffmpeg", category="audio", run=to_wma,
))

# -- Video conversions -----------------------------------------------------

register(Conversion(
    key="video_to_mp4", label="Video → MP4 (H.264)",
    input_exts=_VIDEO_EXTS, output_ext="mp4",
    engine="ffmpeg", category="video", run=to_mp4_h264,
))
register(Conversion(
    key="video_to_webm", label="Video → WebM (VP9)",
    input_exts=_VIDEO_EXTS, output_ext="webm",
    engine="ffmpeg", category="video", run=to_webm,
))
register(Conversion(
    key="video_to_mkv", label="Video → MKV (H.264)",
    input_exts=_VIDEO_EXTS, output_ext="mkv",
    engine="ffmpeg", category="video", run=to_mkv,
))
register(Conversion(
    key="video_to_avi", label="Video → AVI",
    input_exts=_VIDEO_EXTS, output_ext="avi",
    engine="ffmpeg", category="video", run=to_avi,
))
register(Conversion(
    key="video_to_mov", label="Video → MOV",
    input_exts=_VIDEO_EXTS, output_ext="mov",
    engine="ffmpeg", category="video", run=to_mov,
))
register(Conversion(
    key="video_to_ts", label="Video → MPEG-TS",
    input_exts=_VIDEO_EXTS, output_ext="ts",
    engine="ffmpeg", category="video", run=to_ts,
))
register(Conversion(
    key="video_to_gif", label="Video → Animated GIF",
    input_exts=_VIDEO_EXTS, output_ext="gif",
    engine="ffmpeg", category="video", run=to_gif,
))
