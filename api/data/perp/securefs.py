"""No-follow path checks and bounded Perp-root filesystem operations."""
from __future__ import annotations

import os
import secrets
import stat
from pathlib import Path
from typing import Iterator

FILE_ATTRIBUTE_REPARSE_POINT = 0x400


class PathIntegrityError(Exception):
    """A Perp store path escaped its root or crossed a link/reparse point."""


def _is_reparse(info: os.stat_result) -> bool:
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT
    )


def _within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def ensure_path(path: Path | str, root: Path | str) -> Path:
    """Reject lexical escapes, symlink/junction components, and resolved escapes."""
    target = Path(os.path.abspath(os.fspath(path)))
    base = Path(os.path.abspath(os.fspath(root)))
    if not _within(target, base):
        raise PathIntegrityError("path-outside-root")
    root_real = base.resolve(strict=False)
    current = Path(target.anchor)
    for part in target.parts[1:]:
        current /= part
        try:
            info = current.lstat()
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise PathIntegrityError("path-check-failed") from exc
        if _is_reparse(info):
            raise PathIntegrityError("path-reparse-component")
        if _within(current, base):
            resolved = current.resolve(strict=True)
            if not _within(resolved, root_real):
                raise PathIntegrityError("path-outside-root")
    return target


def _open_directory_nofollow(path: Path) -> int:
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path.anchor, flags)
    try:
        for part in path.parts[1:]:
            next_fd = os.open(part, flags, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = next_fd
        return descriptor
    except BaseException:
        os.close(descriptor)
        raise


def _open_posix(path: Path, root: Path, mode: str) -> int:
    relative = path.relative_to(root)
    if not relative.parts:
        raise IsADirectoryError(os.fspath(path))
    parent_fd = _open_directory_nofollow(root)
    try:
        for part in relative.parts[:-1]:
            next_fd = os.open(
                part,
                os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0),
                dir_fd=parent_fd,
            )
            os.close(parent_fd)
            parent_fd = next_fd
        flags = {
            "rb": os.O_RDONLY,
            "ab": os.O_WRONLY | os.O_APPEND | os.O_CREAT,
            "wb": os.O_WRONLY | os.O_CREAT | os.O_TRUNC,
            "xb": os.O_WRONLY | os.O_CREAT | os.O_EXCL,
        }.get(mode)
        if flags is None:
            raise ValueError("unsupported safe file mode")
        flags |= getattr(os, "O_NOFOLLOW", 0)
        flags |= getattr(os, "O_BINARY", 0)
        return os.open(relative.parts[-1], flags, 0o666, dir_fd=parent_fd)
    finally:
        os.close(parent_fd)


def _open_windows(path: Path, root: Path, mode: str) -> int:
    import ctypes
    import msvcrt
    from ctypes import wintypes

    generic_write = 0x40000000
    access = {
        "rb": 0x80000000,
        # FlushFileBuffers requires GENERIC_WRITE; the descriptor keeps O_APPEND.
        "ab": generic_write | 0x00000004,
        "wb": generic_write,
        "xb": generic_write,
    }.get(mode)
    disposition = {"rb": 3, "ab": 4, "wb": 2, "xb": 1}.get(mode)
    if access is None or disposition is None:
        raise ValueError("unsupported safe file mode")
    flags = 0x00200000 | 0x00000080  # OPEN_REPARSE_POINT | FILE_ATTRIBUTE_NORMAL
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel32.CreateFileW
    create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                       wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    create.restype = wintypes.HANDLE
    handle = create(str(path), access, 0x1 | 0x2 | 0x4, None, disposition, flags, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())

    class FILE_ATTRIBUTE_TAG_INFO(ctypes.Structure):
        _fields_ = [("FileAttributes", wintypes.DWORD), ("ReparseTag", wintypes.DWORD)]

    try:
        tag = FILE_ATTRIBUTE_TAG_INFO()
        get_info = kernel32.GetFileInformationByHandleEx
        get_info.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
        get_info.restype = wintypes.BOOL
        if not get_info(handle, 9, ctypes.byref(tag), ctypes.sizeof(tag)):
            raise ctypes.WinError(ctypes.get_last_error())
        if tag.FileAttributes & FILE_ATTRIBUTE_REPARSE_POINT:
            raise PathIntegrityError("path-reparse-component")
        get_name = kernel32.GetFinalPathNameByHandleW
        get_name.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
        get_name.restype = wintypes.DWORD
        buffer = ctypes.create_unicode_buffer(32768)
        length = get_name(handle, buffer, len(buffer), 0)
        if not length or length >= len(buffer):
            raise ctypes.WinError(ctypes.get_last_error())
        final = buffer.value
        if final.startswith("\\\\?\\UNC\\"):
            final = "\\\\" + final[8:]
        elif final.startswith("\\\\?\\"):
            final = final[4:]
        if os.path.commonpath((os.path.normcase(final), os.path.normcase(str(root)))) != os.path.normcase(str(root)):
            raise PathIntegrityError("path-outside-root")
        descriptor_flags = os.O_BINARY | (os.O_RDONLY if mode == "rb" else os.O_WRONLY)
        if mode == "ab":
            descriptor_flags |= os.O_APPEND
        descriptor = msvcrt.open_osfhandle(int(handle), descriptor_flags)
        handle = None
        return descriptor
    finally:
        if handle is not None:
            kernel32.CloseHandle(handle)


def open_file(
    path: Path | str,
    mode: str,
    *,
    root: Path | str,
):
    """Open one file with a no-follow final component and checked parent chain."""
    target = ensure_path(path, root)
    base = Path(os.path.abspath(os.fspath(root)))
    if os.name == "nt":
        descriptor = _open_windows(target, base, mode)
    else:
        descriptor = _open_posix(target, base, mode)
    try:
        ensure_path(target, base)
    except BaseException:
        os.close(descriptor)
        raise
    return os.fdopen(descriptor, mode)


def mkdirs(path: Path | str, *, root: Path | str) -> Path:
    """Create a directory chain beneath root, rejecting link/reparse components."""
    target = ensure_path(path, root)
    base = Path(os.path.abspath(os.fspath(root)))
    relative = target.relative_to(base)
    current = base
    for part in ("", *relative.parts):
        if part:
            current = current / part
        try:
            current.mkdir()
        except FileExistsError:
            pass
        except OSError as exc:
            if not current.is_dir():
                raise PathIntegrityError("path-create-failed") from exc
        ensure_path(current, base)
        if current.exists() and not current.is_dir():
            raise PathIntegrityError("path-not-directory")
    return target


def iterdir(path: Path | str, *, root: Path | str) -> Iterator[Path]:
    """Enumerate one checked directory and reject reparse-point children."""
    directory = ensure_path(path, root)
    try:
        entries = directory.iterdir()
        for entry in entries:
            yield ensure_path(entry, root)
    except PathIntegrityError:
        raise
    except FileNotFoundError:
        raise
    except OSError as exc:
        raise PathIntegrityError("path-enumeration-failed") from exc


def replace(source: Path | str, target: Path | str, *, root: Path | str) -> None:
    """Replace one checked sibling; propagate ordinary OS errors unchanged."""
    source_path = ensure_path(source, root)
    target_path = ensure_path(target, root)
    if source_path.parent != target_path.parent:
        raise PathIntegrityError("path-replace-parent")
    from api.data import cache
    cache._replace_atomic(source_path, target_path)
    ensure_path(target_path, root)


def unlink(path: Path | str, *, root: Path | str, missing_ok: bool = True) -> None:
    """Delete one checked path; propagate ordinary OS errors unchanged."""
    target = ensure_path(path, root)
    target.unlink(missing_ok=missing_ok)


def atomic_write_bytes(path: Path | str, data: bytes, *, root: Path | str) -> None:
    """Atomically replace one file using an exclusive temporary inside the same root."""
    target = ensure_path(path, root)
    base = Path(os.path.abspath(os.fspath(root)))
    parent = ensure_path(target.parent, base)
    try:
        mode = stat.S_IMODE(target.stat().st_mode)
    except FileNotFoundError:
        mode = None
    for _ in range(32):
        temporary = parent / f".{target.name}.{secrets.token_hex(12)}.tmp"
        try:
            with open_file(temporary, "xb", root=base) as stream:
                stream.write(data)
                stream.flush()
                if mode is not None:
                    if hasattr(os, "fchmod"):
                        os.fchmod(stream.fileno(), mode)
                    else:
                        os.chmod(temporary, mode)
                os.fsync(stream.fileno())
            replace(temporary, target, root=base)
            return
        except FileExistsError:
            continue
        except BaseException:
            try:
                unlink(temporary, root=base)
            except (OSError, PathIntegrityError):
                pass
            raise
    raise PathIntegrityError("atomic-temp-collision")
