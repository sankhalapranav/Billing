"""One shared version identity for the whole deployed app.

Frontend and backend are built and deployed together, atomically, from
the same commit in one Docker image (see ../../Dockerfile) -- there is
no scenario where one is newer than the other in this project's actual
architecture, so this intentionally reports ONE version/commit/build-
time triple rather than inventing independently-drifting frontend and
backend numbers that don't reflect reality. APP_VERSION is a plain,
manually-bumped human version string; git_commit and build_timestamp
below are filled in automatically (never by hand) so they can't go
stale the way a forgotten manual bump would.
"""
import os

APP_VERSION = "1.2.0"


def get_git_commit() -> str:
    # Render sets this automatically for every running service -- no
    # Dockerfile/build change needed, and it's just a commit hash, never
    # a secret. Empty/"unknown" outside Render (local dev, desktop build),
    # which is fine: there's nothing meaningful to report there anyway.
    return os.environ.get("RENDER_GIT_COMMIT", "")[:12] or "unknown"


def get_build_timestamp() -> str:
    # Written into the image at `docker build` time (see Dockerfile) --
    # absent (falls back to "unknown") for a local dev run or the
    # Windows desktop build, which never go through that Dockerfile.
    path = os.path.join(os.path.dirname(__file__), "..", "build_timestamp.txt")
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().strip() or "unknown"
    except OSError:
        return "unknown"


def get_version_info() -> dict:
    return {
        "version": APP_VERSION,
        "git_commit": get_git_commit(),
        "build_timestamp": get_build_timestamp(),
    }
