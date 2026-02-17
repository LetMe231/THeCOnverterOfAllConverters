"""
Application factory for The Converter of All Converters.

Creates and configures the Flask application, registers converters,
and mounts route blueprints.
"""

import glob
import os
import shutil

from flask import Flask
from dotenv import load_dotenv


def _ensure_tools_on_path() -> None:
    """Add common WinGet / system install dirs to PATH if the tool
    executables aren't already reachable.  This fixes the case where a
    new shell hasn't picked up a ``winget install`` yet."""

    tools = {
        "pandoc": [
            os.path.join(os.environ.get("LOCALAPPDATA", ""), "Pandoc"),
            *sorted(glob.glob(os.path.join(
                os.environ.get("LOCALAPPDATA", ""),
                "Microsoft", "WinGet", "Packages",
                "JohnMacFarlane.Pandoc*", "pandoc-*",
            ))),
        ],
        "magick": [
            os.path.join(os.environ.get("PROGRAMFILES", ""), "ImageMagick*"),
        ],
    }

    for exe, candidate_dirs in tools.items():
        if shutil.which(exe):
            continue
        for pattern in candidate_dirs:
            for d in sorted(glob.glob(pattern)):
                candidate = os.path.join(d, f"{exe}.exe") if os.name == "nt" else os.path.join(d, exe)
                if os.path.isfile(candidate):
                    os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")
                    break


def create_app() -> Flask:
    """Create and configure the Flask application instance.

    Reads configuration from environment variables (with sensible defaults)
    and ensures required directories exist before returning the app.

    Returns:
        Flask: The configured application ready to serve requests.
    """
    load_dotenv()
    _ensure_tools_on_path()

    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

    app = Flask(
        __name__,
        instance_relative_config=True,
        template_folder=os.path.join(base_dir, "templates"),
        static_folder=os.path.join(base_dir, "static"),
    )

    # --- Configuration ---
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev")
    max_mb = int(os.getenv("MAX_CONTENT_LENGTH_MB", "500"))
    app.config["MAX_CONTENT_LENGTH"] = max_mb * 1024 * 1024
    app.config["UPLOAD_DIR"] = os.getenv("UPLOAD_DIR", os.path.join(base_dir, "uploads"))
    app.config["OUTPUT_DIR"] = os.getenv("OUTPUT_DIR", os.path.join(base_dir, "outputs"))

    os.makedirs(app.config["UPLOAD_DIR"], exist_ok=True)
    os.makedirs(app.config["OUTPUT_DIR"], exist_ok=True)

    # --- Import converter modules (registers conversions on import) ---
    from .converters import ffmpeg, pandoc, images, savefile  # noqa: F401

    # --- Register blueprints ---
    from .routes import bp

    app.register_blueprint(bp)

    return app
