"""Bounded, read-only-by-default workspace operations used by both agent modes."""
from __future__ import annotations
import logging
from pathlib import Path
from dataclasses import dataclass
import os

LOG = logging.getLogger("file_assistant")
ALLOWED = {".txt", ".md", ".csv", ".json"}
MAX_BYTES = 65_536
MAX_FILES = 100

class WorkspaceError(Exception):
    def __init__(self, code, message):
        self.code, self.message = code, message
        super().__init__(f"{code}: {message}")

@dataclass(frozen=True)
class Document:
    source: str
    text: str

class Workspace:
    def __init__(self, root, max_bytes=MAX_BYTES, max_files=MAX_FILES):
        self.root = Path(root).resolve()
        if not self.root.is_dir():
            raise WorkspaceError("MISSING_DIRECTORY", "The selected workspace must be an existing directory.")
        if max_bytes < 1 or max_files < 1:
            raise ValueError("Limits must be positive.")
        self.max_bytes, self.max_files = max_bytes, max_files

    def _path(self, path, *, file=False):
        p = Path(path)
        if p.is_absolute() or p.drive or ".." in p.parts or any(part.startswith(".") for part in p.parts):
            raise WorkspaceError("OUTSIDE_WORKSPACE", "Only visible relative paths inside the workspace are allowed.")
        candidate = self.root / p
        try:
            actual = candidate.resolve()
        except (OSError, RuntimeError):
            raise WorkspaceError("ACCESS_ERROR","The requested path cannot be resolved.") from None
        if not actual.is_relative_to(self.root):
            raise WorkspaceError("OUTSIDE_WORKSPACE", "The path resolves outside the workspace.")
        current = self.root
        for part in p.parts:
            current /= part
            if current.is_symlink():
                raise WorkspaceError("SYMLINK_DENIED", "Symbolic links are not supported.")
        if file and actual.suffix.lower() not in ALLOWED:
            raise WorkspaceError("UNSUPPORTED_FILE", "Supported extensions: .txt, .md, .csv, .json.")
        return actual

    def list_files(self, directory="."):
        folder = self._path(directory)
        if not folder.is_dir():
            raise WorkspaceError("MISSING_DIRECTORY", "Directory does not exist.")
        files = []
        # Do not follow symlinked directories; skip hidden paths.
        try:
            def onerror(_):
                raise WorkspaceError("ACCESS_ERROR","Cannot list the selected directory.")
            for base, dirs, names in os.walk(folder, followlinks=False, onerror=onerror):
                dirs[:] = sorted(d for d in dirs if not d.startswith(".") and not (Path(base)/d).is_symlink())
                for name in sorted(names):
                    p=Path(base)/name
                    if name.startswith(".") or p.is_symlink() or p.suffix.lower() not in ALLOWED:
                        continue
                    if p.is_file():
                        files.append(p.relative_to(self.root).as_posix())
                    if len(files)>self.max_files:
                        raise WorkspaceError("FILE_LIMIT", "Too many eligible files; select a narrower directory.")
        except OSError:
            raise WorkspaceError("ACCESS_ERROR","Cannot list the selected directory.") from None
        return sorted(files)

    def read(self, path):
        p = self._path(path,file=True)
        if not p.exists():
            raise WorkspaceError("MISSING_FILE","The requested file does not exist.")
        if not p.is_file():
            raise WorkspaceError("NOT_FILE","The requested path is not a regular file.")
        try:
            # Bounded read even if a file grew after discovery.
            with p.open("rb") as f: raw=f.read(self.max_bytes+1)
            if len(raw)>self.max_bytes:
                raise WorkspaceError("FILE_LIMIT","The file exceeds the configured byte limit.")
            if b"\x00" in raw:
                raise WorkspaceError("UNSUPPORTED_FILE","Binary content is not supported.")
            return Document(p.relative_to(self.root).as_posix(), raw.decode("utf-8"))
        except UnicodeDecodeError:
            raise WorkspaceError("DECODE_ERROR","The file is not valid UTF-8.") from None
        except OSError:
            raise WorkspaceError("ACCESS_ERROR","The file could not be read.") from None

    def write_report(self, path, text):
        """Explicit user-approved report creation. Never overwrite existing files."""
        p=self._path(path,file=True)
        if p.suffix.lower() not in {".txt",".md"}:
            raise WorkspaceError("UNSUPPORTED_FILE","Reports must be .txt or .md.")
        if not p.parent.is_dir():
            raise WorkspaceError("MISSING_DIRECTORY","Create the report directory first.")
        encoded=text.encode("utf-8")
        if len(encoded)>self.max_bytes:
            raise WorkspaceError("FILE_LIMIT","Report exceeds the byte limit.")
        try:
            with p.open("xb") as f: f.write(encoded)
        except FileExistsError:
            raise WorkspaceError("EXISTS","Existing files are never overwritten.") from None
        except OSError:
            raise WorkspaceError("ACCESS_ERROR","The report could not be written.") from None
        return p.relative_to(self.root).as_posix()
