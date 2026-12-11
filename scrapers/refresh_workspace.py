"""Isolate candidate refresh files and install them after validation."""

from contextlib import contextmanager
from pathlib import Path
import shutil
import sys
import tempfile


@contextmanager
def _refresh_lock(root: Path):
    path = root / "data" / ".refresh.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as lock:
        lock.seek(0)
        if sys.platform == "win32":
            import msvcrt
            if not lock.read(1):
                lock.write(b"0")
                lock.flush()
            lock.seek(0)
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise RuntimeError("Another refresh is running") from exc
        else:
            import fcntl
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise RuntimeError("Another refresh is running") from exc
        yield


def _copy_snapshot(root: Path, stage: Path) -> None:
    ignored = shutil.ignore_patterns("__pycache__", "*.log", "*.tmp", ".refresh.lock")
    for directory in ("data", "reports", "dashboard", "public", "scrapers", "analysis"):
        if (root / directory).is_dir():
            shutil.copytree(root / directory, stage / directory, ignore=ignored)
    if (root / "vendor" / "leaflet").is_dir():
        shutil.copytree(root / "vendor" / "leaflet", stage / "vendor" / "leaflet")
    for name in ("firebase.json", ".firebaserc"):
        shutil.copy2(root / name, stage / name)


def _commit_snapshot(root: Path, stage: Path) -> None:
    paths = {"Japan_Deals_App.html", "dashboard/index.html", "dashboard/data_bundle.js"}
    for directory in ("data", "public", "reports"):
        paths.update(p.relative_to(stage).as_posix() for p in (stage / directory).rglob("*")
                     if p.is_file() and p.suffix not in (".log", ".tmp"))
    with tempfile.TemporaryDirectory(prefix="backup-", dir=stage) as backup_dir:
        backup = Path(backup_dir)
        replaced: list[str] = []
        try:
            for key in sorted(paths):
                source, target, copy = stage / key, root / key, backup / key
                if target.is_file():
                    if target.read_bytes() == source.read_bytes():
                        continue
                    copy.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(target, copy)
                target.parent.mkdir(parents=True, exist_ok=True)
                source.replace(target)
                replaced.append(key)
        except OSError:
            for key in reversed(replaced):
                copy, target = backup / key, root / key
                if copy.exists():
                    copy.replace(target)
                else:
                    target.unlink()
            raise
