"""Shared type/size validation for every image upload this app accepts
(shop logo, user profile photo) -- one place so a new upload endpoint
can't forget either check.
"""
from __future__ import annotations

from fastapi import HTTPException, UploadFile

ALLOWED_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".svg"}
# 2 MiB -- generous for a logo or a profile photo (even an uncompressed
# phone photo resized for the web lands well under this), small enough
# that a single row in Settings/User never balloons the database or a
# page that embeds it as a base64 data URI.
MAX_IMAGE_BYTES = 2 * 1024 * 1024


def validate_and_read_image(file: UploadFile, *, what: str = "Image") -> bytes:
    """Checks extension + size, then returns the file's bytes. Raises
    HTTPException(400) with a message naming what was wrong -- never
    silently truncates or re-encodes an oversized/wrong-type upload."""
    suffix = "." + file.filename.rsplit(".", 1)[-1].lower() if file.filename and "." in file.filename else ""
    if suffix not in ALLOWED_IMAGE_SUFFIXES:
        raise HTTPException(400, f"{what} must be a PNG, JPG or SVG image.")
    data = file.file.read()
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(400, f"{what} must be {MAX_IMAGE_BYTES // (1024 * 1024)} MB or smaller.")
    return data
