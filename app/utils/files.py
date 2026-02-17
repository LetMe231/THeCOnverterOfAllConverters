"""
File-handling utilities for uploads and output management.
"""

import os
import uuid


def unique_name(filename: str) -> str:
    """Return *filename* with a random hex suffix to prevent collisions.

    Example:
        ``report.pdf`` → ``report-a1b2c3d4e5f6…pdf``
    """
    base, ext = os.path.splitext(filename)
    return f"{base}-{uuid.uuid4().hex[:12]}{ext}"


def save_upload(file_storage, path: str) -> None:
    """Persist a Werkzeug ``FileStorage`` object to *path*."""
    file_storage.save(path)
