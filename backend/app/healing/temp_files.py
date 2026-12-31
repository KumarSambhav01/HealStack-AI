"""
HealStack's own temporary folder: the only place healing may delete from.
"""
import os
import time
from pathlib import Path
from typing import Callable, Iterator

# Fixed in code on purpose. It can't be changed by a request or a setting.
TEMP_DIR = Path(__file__).resolve().parents[3] / "runtime" / "temp"

MB = 1024 * 1024

TEST_PREFIX = "healstack-test-"


def _is_link(path) -> bool:
    # Windows folders can also be linked with junctions.
    return os.path.islink(path) or os.path.isjunction(path)


def _files(folder: Path) -> Iterator[Path]:
    """Every real file inside the folder. Links are never followed."""
    if _is_link(folder):
        raise RuntimeError("The temporary folder is a link, refusing to use it")

    if not folder.is_dir():
        return

    pending = [folder]

    while pending:
        with os.scandir(pending.pop()) as entries:
            for entry in entries:
                if _is_link(entry.path):
                    continue
                if entry.is_dir(follow_symlinks=False):
                    pending.append(Path(entry.path))
                elif entry.is_file(follow_symlinks=False):
                    yield Path(entry.path)


def folder_size_mb() -> float:
    total = 0

    for path in _files(TEMP_DIR):
        try:
            total += path.stat().st_size
        except FileNotFoundError:
            pass  # deleted while we were counting

    return total / MB


def count_files():
    """Returns (all files, files written by the test)."""
    names = [path.name for path in _files(TEMP_DIR)]
    return len(names), sum(name.startswith(TEST_PREFIX) for name in names)


def delete_old_files(min_age_seconds: int, check_time: Callable[[], None]):
    """
    Delete files that have not changed for a while. Newer files may still be
    in use, so they are kept. Returns (files deleted, MB freed, files kept).
    """
    root = TEMP_DIR.resolve()
    newest_allowed = time.time() - min_age_seconds

    deleted = kept = size = 0

    for path in list(_files(TEMP_DIR)):
        check_time()

        if not path.resolve().is_relative_to(root):
            raise RuntimeError(f"{path} is outside the temporary folder")

        try:
            info = path.stat()

            if info.st_mtime > newest_allowed:
                kept += 1
                continue

            path.unlink()

        except FileNotFoundError:
            continue

        except PermissionError:
            kept += 1  # open in another program
            continue

        deleted += 1
        size += info.st_size

    return deleted, size / MB, kept


def fill_for_test(target_mb: int):
    """Create old-looking files until the folder is larger than target_mb."""
    TEMP_DIR.mkdir(parents=True, exist_ok=True)

    two_hours_ago = time.time() - 2 * 60 * 60
    file_mb = max(1, target_mb // 10)
    number = 0

    while folder_size_mb() <= target_mb:
        path = TEMP_DIR / f"{TEST_PREFIX}{time.time_ns()}-{number}.tmp"
        path.write_bytes(b"\0" * (file_mb * MB))
        os.utime(path, (two_hours_ago, two_hours_ago))
        number += 1
