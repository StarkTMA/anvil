"""Bedrock Archive (.brarchive) library for Minecraft Bedrock Edition.

The .brarchive format is an uncompressed binary container developed by Mojang
for bundling files inside Bedrock resource and behavior packs.

Binary Layout Specification (Version 1, Little-Endian):
======================================================

1. Header (16 bytes total):
   ┌───────────┬────────┬────────────────────────────────────────────────────────┐
   │ Byte Span │ Type   │ Description                                            │
   ├───────────┼────────┼────────────────────────────────────────────────────────┤
   │ 0x00-0x07 │ uint64 │ Magic number: 0x267052A0B125277D                       │
   │ 0x08-0x0B │ uint32 │ Entry count: number of files stored in the archive     │
   │ 0x0C-0x0F │ uint32 │ Format version: 1                                      │
   └───────────┴────────┴────────────────────────────────────────────────────────┘

2. Descriptor Table (256 bytes per entry):
   Located immediately after the header at byte offset 16 (0x10).
   Total table size = Entry Count * 256 bytes.
   ┌───────────┬──────────┬──────────────────────────────────────────────────────┐
   │ Byte Span │ Type     │ Description                                          │
   ├───────────┼──────────┼──────────────────────────────────────────────────────┤
   │ 0x00      │ uint8    │ Name length (L): 0 to 247 bytes                      │
   │ 0x01-0xF7 │ char[247]│ Relative UTF-8 entry name, zero-padded to 247 bytes  │
   │ 0xF8-0xFB │ uint32   │ Content Offset: start byte relative to Content Base  │
   │ 0xFC-0xFF │ uint32   │ Content Length: size of the file payload in bytes    │
   └───────────┴──────────┴──────────────────────────────────────────────────────┘

3. Content Section:
   Located immediately after the descriptor table at:
     Content Base = 16 + (Entry Count * 256)
   Each entry's raw file bytes start at:
     Absolute Offset = Content Base + Content Offset

Content Deduplication:
---------------------
Because each descriptor specifies its own relative Content Offset and Length,
multiple descriptors (e.g. duplicate textures, sounds, or JSON definitions)
can point to the exact same byte slice in the Content Section. This allows
archives to achieve significant space savings without requiring file compression.
"""

from __future__ import annotations

import fnmatch
import hashlib
import io
import os
import shutil
import struct
import tempfile
import threading
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import BinaryIO, ClassVar

# ---------------------------------------------------------------------------
# Format Constants
# ---------------------------------------------------------------------------

# 8-byte magic constant identifying a valid .brarchive file
MAGIC: int = 0x267052A0B125277D

# Supported .brarchive format version
VERSION: int = 1

# Fixed size in bytes of the archive header
HEADER_SIZE: int = 16

# Fixed size in bytes of each entry descriptor record
DESCRIPTOR_SIZE: int = 256

# Maximum permitted byte length for UTF-8 encoded entry paths
MAX_NAME_LEN: int = 247

# Maximum value representable in an unsigned 32-bit integer field
MAX_UINT32: int = 0xFFFFFFFF

# Default filename patterns to exclude when compiling directories
DEFAULT_EXCLUDES: tuple[str, ...] = (
    ".*",  # Hidden / dotfiles (.git, .DS_Store, etc.)
    "*~",  # Editor backup files
    "*.tmp",  # Temporary files
    "Thumbs.db",  # Windows thumbnail cache
    "desktop.ini",  # Windows folder customization file
)


# ---------------------------------------------------------------------------
# Exception Hierarchy
# ---------------------------------------------------------------------------


class BrArchiveError(Exception):
    """Base exception for all Bedrock Archive operations."""


class BadArchiveError(BrArchiveError):
    """Raised when an archive file is malformed, truncated, or has an invalid header."""


class UnsupportedVersionError(BrArchiveError):
    """Raised when an archive version is unsupported by this library."""


class InvalidEntryError(BrArchiveError):
    """Raised when an entry name or content is invalid (empty, too long, null bytes)."""


class SecurityError(BrArchiveError):
    """Raised when an operation attempts directory traversal or path manipulation."""


# ---------------------------------------------------------------------------
# Metadata Structures
# ---------------------------------------------------------------------------


@dataclass(slots=True, frozen=True)
class ArchiveInfo:
    """Metadata representing a single file entry inside a Bedrock archive.

    Attributes:
        name: Relative POSIX file path inside the archive (e.g. 'textures/dirt.png').
        offset: Byte offset relative to the start of the Content Section.
        size: Length of the file payload in bytes.
    """

    name: str
    offset: int
    size: int

    @property
    def filename(self) -> str:
        """Alias for name, matching standard library ZipInfo conventions."""
        return self.name


# ---------------------------------------------------------------------------
# Path Sanitization & Security Validation
# ---------------------------------------------------------------------------


def sanitize_path(name: str) -> str:
    """Validates and normalizes an entry name into a clean POSIX archive path.

    Performs security and formatting checks:
    - Normalizes Windows backslashes ('\\') to forward slashes ('/').
    - Strips leading and trailing slashes and whitespace.
    - Rejects null bytes ('\\0') which could terminate C strings prematurely.
    - Rejects colons (Windows drive letters and NTFS Alternate Data Streams) and absolute root paths.
    - Rejects directory traversal segments ('..') to prevent Zip-Slip vulnerabilities.
    - Enforces the 247-byte maximum UTF-8 length constraint.

    Args:
        name: The relative file path to sanitize.

    Returns:
        str: Canonical POSIX archive entry name.

    Raises:
        InvalidEntryError: If the name is empty, too long, or contains null characters.
        SecurityError: If directory traversal or drive letters are detected.
    """
    if not name or not isinstance(name, str):
        raise InvalidEntryError("Archive entry name cannot be empty.")
    if "\0" in name:
        raise InvalidEntryError("Archive entry name cannot contain null characters.")

    # Normalize backslashes and strip outer slashes/whitespace
    clean = name.replace("\\", "/").strip("/ \t\r\n")
    if not clean:
        raise InvalidEntryError("Archive entry name cannot resolve to root.")

    # Block Windows drive letters (e.g. "C:/...") and NTFS Alternate Data Streams ("foo.txt:stream")
    if ":" in clean:
        raise SecurityError(
            f"Entry name cannot contain ':' (drive letters or alternate data streams): '{name}'"
        )

    # Segment validation: reject ".." traversal and drop redundant "." segments
    parts: list[str] = []
    for part in clean.split("/"):
        p = part.strip()
        if p == "..":
            raise SecurityError(f"Directory traversal detected in entry name: '{name}'")
        if not p or p == ".":
            continue
        parts.append(p)

    if not parts:
        raise InvalidEntryError("Archive entry name resolves to an empty path.")

    canonical = "/".join(parts)
    raw_name = canonical.encode("utf-8")
    if len(raw_name) > MAX_NAME_LEN:
        raise InvalidEntryError(
            f"Entry name exceeds maximum of {MAX_NAME_LEN} bytes: '{canonical}' ({len(raw_name)} bytes)"
        )
    return canonical


def safe_extract_path(dest_root: Path, entry_name: str) -> Path:
    """Resolves and validates that dest_root / entry_name stays within dest_root.

    Protects against Zip-Slip vulnerabilities during extraction by verifying that
    the resolved target path is strictly a descendant of the destination directory.

    Args:
        dest_root: Base destination directory where files will be unpacked.
        entry_name: Relative path of the file entry.

    Returns:
        Path: The validated absolute destination file path.

    Raises:
        SecurityError: If the target path escapes dest_root.
    """
    target = (dest_root / Path(entry_name)).resolve()
    if not target.is_relative_to(dest_root.resolve()):
        raise SecurityError(
            f"Extraction path traversal detected: '{entry_name}' escapes '{dest_root}'"
        )
    return target


# ---------------------------------------------------------------------------
# Bedrock Archive Class
# ---------------------------------------------------------------------------


class BrArchive:
    """Bedrock Archive (.brarchive) container.

    Provides a clean, intuitive interface for reading, creating, modifying,
    and extracting Minecraft Bedrock Edition .brarchive files.

    Basic Usage:
        # 1. Packing a folder:
        BrArchive.pack("path/to/folder", "pack.brarchive")

        # 2. Reading an archive:
        arc = BrArchive("pack.brarchive")
        print(arc.namelist())
        data = arc.read("textures/terrain.png")

        # 3. Unpacking an archive:
        BrArchive.unpack("pack.brarchive", "extracted_folder")

        # 4. In-memory manipulation:
        arc = BrArchive()
        arc.writestr("manifest.json", b'{"format_version": 2}')
        raw_bytes = arc.to_bytes()
    """

    def __init__(
        self,
        source: Path | str | bytes | BinaryIO | None = None,
        *,
        mode: str = "r",
        deduplicate: bool = True,
    ) -> None:
        """Initializes a BrArchive instance.

        Args:
            source: Path to an archive file, raw bytes, file-like stream, or None for a new archive.
            mode: Open mode ('r' for read, 'w' or 'x' for write).
            deduplicate: When True (default), identical file contents share the same byte offset.
        """
        self.deduplicate: bool = deduplicate
        self.entries: dict[str, bytes] = {}
        self._infos: list[ArchiveInfo] = []

        if mode not in ("r", "rb", "w", "wb", "x", "xb"):
            raise ValueError(
                f"Invalid mode: '{mode}'. Expected 'r', 'w', or 'x' (optional 'b' suffix)."
            )
        self.mode = mode[0]
        self._target: Path | BinaryIO | None = None
        self._closed: bool = False

        if source is not None:
            if self.mode in ("w", "x"):
                # In write mode, source is treated as the destination target to write to upon close()
                if isinstance(source, (str, Path)):
                    target = Path(source)
                    if self.mode == "x" and target.exists():
                        raise FileExistsError(
                            f"Archive file already exists: '{target}'"
                        )
                    self._target = target
                elif hasattr(source, "write"):
                    self._target = source
                else:
                    raise TypeError(f"Unsupported write target type: {type(source)}")
            else:
                # In read mode, load and parse entries from source
                self.load(source)

    def __enter__(self) -> BrArchive:
        return self

    def __exit__(self, exc_type: object, exc_val: object, exc_tb: object) -> None:
        if exc_type is None:
            self.close()
        else:
            self._closed = True
            self._target = None

    def close(self) -> None:
        """Saves changes if an output target was specified in write mode."""
        if self._closed:
            return
        self._closed = True
        target = self._target
        self._target = None
        if target is not None:
            if isinstance(target, (str, Path)):
                self.save(target, exclusive=(self.mode == "x"))
            elif hasattr(target, "write"):
                target.write(self.to_bytes())

    # --- Container Mapping Protocol ---

    def __len__(self) -> int:
        """Returns the number of file entries in the archive."""
        return len(self.entries)

    def __contains__(self, name: object) -> bool:
        """Checks if a given entry name exists in the archive."""
        if not isinstance(name, str):
            return False
        try:
            return sanitize_path(name) in self.entries
        except InvalidEntryError, SecurityError:
            return False

    def __iter__(self) -> Iterator[str]:
        """Iterates over all entry names in the archive."""
        return iter(self.entries)

    def __getitem__(self, name: str) -> bytes:
        """Returns the raw byte payload of an entry by name."""
        return self.read(name)

    # --- Reading & Inspection ---

    def namelist(self) -> list[str]:
        """Returns a list of all entry names stored in the archive."""
        return list(self.entries.keys())

    def infolist(self) -> list[ArchiveInfo]:
        """Returns descriptor metadata (name, offset, size) for all archive entries."""
        return list(self._infos)

    def getinfo(self, name: str) -> ArchiveInfo:
        """Retrieves descriptor metadata for a specific entry name.

        Args:
            name: The archive entry name to look up.

        Returns:
            ArchiveInfo: Descriptor containing name, offset, and size.

        Raises:
            KeyError: If the entry is not present in the archive.
        """
        canonical = sanitize_path(name)
        for info in self._infos:
            if info.name == canonical:
                return info
        if canonical in self.entries:
            return ArchiveInfo(
                name=canonical, offset=0, size=len(self.entries[canonical])
            )
        raise KeyError(f"Entry '{name}' not found in archive.")

    def read(self, name: str) -> bytes:
        """Reads and returns the byte payload for an archive entry.

        Args:
            name: Relative entry path inside the archive.

        Returns:
            bytes: The raw file content.

        Raises:
            KeyError: If the entry does not exist.
        """
        canonical = sanitize_path(name)
        if canonical not in self.entries:
            raise KeyError(f"Entry '{name}' not found in archive.")
        return self.entries[canonical]

    def open(self, name: str) -> io.BytesIO:
        """Returns a readable binary stream view over an archive entry's contents.

        Args:
            name: Relative entry path inside the archive.

        Returns:
            io.BytesIO: Binary stream positioned at byte 0.
        """
        return io.BytesIO(self.read(name))

    def extract(self, name: str, dest_dir: Path | str = ".") -> Path:
        """Safely extracts a single entry to disk.

        Args:
            name: Entry path inside the archive to extract.
            dest_dir: Target directory where the file will be saved.

        Returns:
            Path: The destination file path where content was written.
        """
        canonical = sanitize_path(name)
        data = self.read(canonical)
        target = safe_extract_path(Path(dest_dir), canonical)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return target

    def extractall(self, dest_dir: Path | str = ".") -> Path:
        """Safely extracts all archive entries to the destination directory.

        Args:
            dest_dir: Destination folder path.

        Returns:
            Path: The resolved destination path.
        """
        dest_path = Path(dest_dir)
        dest_path.mkdir(parents=True, exist_ok=True)
        for name in self.entries:
            self.extract(name, dest_path)
        return dest_path

    # --- Adding Entries ---

    def writestr(self, arcname: str, data: bytes | str) -> None:
        """Adds an in-memory entry to the archive.

        Args:
            arcname: The relative destination path inside the archive.
            data: Raw bytes or string payload (strings are UTF-8 encoded).
        """
        canonical = sanitize_path(arcname)
        payload = data.encode("utf-8") if isinstance(data, str) else bytes(data)
        self.entries[canonical] = payload
        info = ArchiveInfo(name=canonical, offset=0, size=len(payload))
        for idx, existing in enumerate(self._infos):
            if existing.name == canonical:
                self._infos[idx] = info
                break
        else:
            self._infos.append(info)

    def write(self, file_path: Path | str, arcname: str | None = None) -> None:
        """Reads a file from disk and adds it to the archive.

        Args:
            file_path: Path to the local file to add.
            arcname: Custom entry name inside the archive. Defaults to file_path.name.
        """
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"File not found: '{path}'")
        target_name = arcname if arcname is not None else path.name
        self.writestr(target_name, path.read_bytes())

    # --- Loading & Deserialization ---

    @staticmethod
    def _parse_descriptor(
        buf: bytes | bytearray | memoryview,
        desc_offset: int,
        index: int,
        content_base: int,
        total_size: int,
    ) -> ArchiveInfo:
        """Parses and validates a single 256-byte descriptor record."""
        name_len = buf[desc_offset]
        if name_len > MAX_NAME_LEN:
            raise InvalidEntryError(
                f"Descriptor {index} specifies name length {name_len} > {MAX_NAME_LEN}."
            )

        name_bytes = buf[desc_offset + 1 : desc_offset + 1 + name_len]
        try:
            name = name_bytes.decode("utf-8")
        except UnicodeDecodeError as e:
            raise BadArchiveError(f"Descriptor {index} has invalid UTF-8 name.") from e

        canonical_name = sanitize_path(name)
        offset, size = struct.unpack_from("<II", buf, desc_offset + 248)
        if content_base + offset + size > total_size:
            end = content_base + offset + size
            raise BadArchiveError(
                f"Entry '{canonical_name}' offset out of bounds: requires byte {end}, file is {total_size} bytes."
            )
        return ArchiveInfo(name=canonical_name, offset=offset, size=size)

    def load(self, source: Path | str | bytes | BinaryIO) -> None:
        """Parses and deserializes a .brarchive payload into this instance.

        Unpacks the binary layout:
        1. Reads 16-byte header: verifies magic 0x267052A0B125277D and version 1.
        2. Calculates Content Base = 16 + (count * 256).
        3. Parses each 256-byte descriptor record to extract:
           - Name length (uint8 at offset 0)
           - Name string (UTF-8 bytes 1..1+L)
           - Content Offset & Length (uint32 LE at offsets 248 and 252)
        4. Slices raw payload bytes from Content Base + Offset.

        Args:
            source: Archive file path, raw bytes buffer, or stream.

        Raises:
            BadArchiveError: If the archive is truncated, magic mismatches, or bounds fail.
            UnsupportedVersionError: If the version integer is not 1.
        """
        if isinstance(source, (str, Path)):
            path = Path(source)
            if not path.exists():
                raise FileNotFoundError(f"Archive file not found: '{path}'")
            raw = path.read_bytes()
        elif isinstance(source, (bytes, bytearray, memoryview)):
            raw = bytes(source)
        elif hasattr(source, "read"):
            raw = source.read()
        else:
            raise TypeError(f"Unsupported source type: {type(source)}")

        total_size = len(raw)
        if total_size < HEADER_SIZE:
            raise BadArchiveError(
                f"Data is too short for a header ({total_size} < {HEADER_SIZE} bytes)."
            )

        # 1. Unpack Header: Magic (u64 LE), Entry Count (u32 LE), Version (u32 LE)
        # Format "<QII": < = Little-Endian, Q = uint64 (8B), I = uint32 (4B), I = uint32 (4B)
        magic, count, version = struct.unpack_from("<QII", raw, 0)
        if magic != MAGIC:
            raise BadArchiveError(
                f"Invalid magic: {hex(magic)} (expected {hex(MAGIC)})."
            )
        if version != VERSION:
            raise UnsupportedVersionError(f"Unsupported archive version: {version}.")

        # 2. Content Base marks the start of raw file bytes after all descriptors
        content_base = HEADER_SIZE + count * DESCRIPTOR_SIZE
        if total_size < content_base:
            raise BadArchiveError(
                f"Archive truncated: requires {content_base} bytes for descriptors, but file is {total_size} bytes."
            )

        new_entries: dict[str, bytes] = {}
        new_infos: list[ArchiveInfo] = []

        # 3. Parse Descriptors (256 bytes per entry)
        for i in range(count):
            desc_offset = HEADER_SIZE + i * DESCRIPTOR_SIZE
            info = self._parse_descriptor(raw, desc_offset, i, content_base, total_size)
            if info.name in new_entries:
                raise BadArchiveError(
                    f"Duplicate entry name in archive: '{info.name}'."
                )

            start = content_base + info.offset
            end = start + info.size
            new_entries[info.name] = raw[start:end]
            new_infos.append(info)

        self.entries = new_entries
        self._infos = new_infos

    # --- Saving & Serialization ---

    def to_bytes(self) -> bytes:
        """Serializes this archive into binary .brarchive format in bytes.

        Serialization Workflow:
        1. Deterministically sort entry names for reproducible archive generation.
        2. Deduplication:
           - If deduplicate=True: compute SHA-256 for each payload. If the exact same
             payload has already been recorded, assign the existing Content Offset so
             both descriptors share the same content slice without writing it twice.
           - If deduplicate=False: append every entry payload sequentially.
        3. Pack 16-byte header: struct.pack("<QII", MAGIC, count, VERSION).
        4. Pack 256-byte descriptors: [length (1B), name (247B padded), offset (4B), size (4B)].
        5. Append the concatenated content section bytes.

        Returns:
            bytes: The complete serialized .brarchive binary file content.
        """
        count = len(self.entries)
        if count > MAX_UINT32:
            raise BadArchiveError(f"Entry count {count} exceeds uint32 limit.")

        # Canonical alphabetical sort ensures bit-for-bit reproducible packaging
        sorted_names = sorted(self.entries.keys())

        descriptors: list[tuple[bytes, int, int]] = []
        unique_chunks: list[bytes] = []
        current_offset = 0
        seen_hashes: dict[str, int] | None = {} if self.deduplicate else None

        for name in sorted_names:
            data = self.entries[name]
            size = len(data)
            if size > MAX_UINT32:
                raise BadArchiveError(
                    f"Entry '{name}' size ({size} bytes) exceeds uint32 limit."
                )
            if not data:
                descriptors.append((name.encode("utf-8"), 0, 0))
                continue

            digest = (
                hashlib.sha256(data).hexdigest() if seen_hashes is not None else None
            )
            if seen_hashes is not None and digest in seen_hashes:
                # Reuse existing offset for duplicate payload
                offset = seen_hashes[digest]
            else:
                if current_offset > MAX_UINT32:
                    raise BadArchiveError(
                        f"Entry '{name}' content offset ({current_offset}) exceeds uint32 limit."
                    )
                if current_offset + size > MAX_UINT32:
                    raise BadArchiveError(
                        f"Archive content size ({current_offset + size} bytes) exceeds uint32 limit."
                    )
                offset = current_offset
                if seen_hashes is not None and digest is not None:
                    seen_hashes[digest] = offset
                unique_chunks.append(data)
                current_offset += size

            descriptors.append((name.encode("utf-8"), offset, size))

        # Build binary archive buffer
        buf = bytearray()

        # Step 1: 16-Byte Header
        # < = Little-endian, Q = uint64 magic (8B), I = uint32 count (4B), I = uint32 version (4B)
        buf.extend(struct.pack("<QII", MAGIC, count, VERSION))

        # Step 2: 256-Byte Entry Descriptors
        for name_bytes, offset, size in descriptors:
            desc = bytearray(DESCRIPTOR_SIZE)
            desc[0] = len(name_bytes)
            desc[1 : 1 + len(name_bytes)] = name_bytes
            # Store offset and size at descriptor bytes 248..255 (format "<II")
            struct.pack_into("<II", desc, 248, offset, size)
            buf.extend(desc)

        # Step 3: Content Section (raw payload chunks)
        for chunk in unique_chunks:
            buf.extend(chunk)

        # Cache descriptors metadata
        self._infos = [
            ArchiveInfo(name=name_bytes.decode("utf-8"), offset=offset, size=size)
            for name_bytes, offset, size in descriptors
        ]

        return bytes(buf)

    def save(self, path: Path | str, *, exclusive: bool = False) -> Path:
        """Serializes and writes the archive to disk atomically.

        Args:
            path: Destination file path.
            exclusive: When True, fail with FileExistsError if destination already exists.

        Returns:
            Path: The output file path.
        """
        out_path = Path(path)
        data = self.to_bytes()
        if exclusive and out_path.exists():
            raise FileExistsError(f"Archive file already exists: '{out_path}'")
        out_path.parent.mkdir(parents=True, exist_ok=True)

        tmp_file = tempfile.NamedTemporaryFile(
            mode="wb",
            dir=out_path.parent,
            prefix=f".{out_path.name}.",
            suffix=".part",
            delete=False,
        )
        tmp_path = Path(tmp_file.name)
        try:
            with tmp_file:
                tmp_file.write(data)
            if exclusive:
                try:
                    os.link(tmp_path, out_path)
                except FileExistsError:
                    raise
                except OSError:
                    with open(out_path, "xb") as exclusive_file:
                        try:
                            exclusive_file.write(data)
                        except BaseException:
                            out_path.unlink(missing_ok=True)
                            raise
            else:
                os.replace(tmp_path, out_path)
        finally:
            tmp_path.unlink(missing_ok=True)

        return out_path

    # --- Class Convenience Methods ---

    @classmethod
    def read_infolist(cls, source: str | Path) -> list[ArchiveInfo]:
        """Reads and returns entry metadata from a .brarchive without loading payloads."""
        path = Path(source)
        if not path.exists():
            raise FileNotFoundError(f"Archive file not found: '{path}'")

        total_size = path.stat().st_size
        if total_size < HEADER_SIZE:
            raise BadArchiveError(
                f"Data is too short for a header ({total_size} < {HEADER_SIZE} bytes)."
            )

        with path.open("rb") as f:
            header = f.read(HEADER_SIZE)
            if len(header) < HEADER_SIZE:
                raise BadArchiveError(
                    f"Data is too short for a header ({len(header)} < {HEADER_SIZE} bytes)."
                )
            magic, count, version = struct.unpack_from("<QII", header, 0)
            if magic != MAGIC:
                raise BadArchiveError(
                    f"Invalid magic: {hex(magic)} (expected {hex(MAGIC)})."
                )
            if version != VERSION:
                raise UnsupportedVersionError(
                    f"Unsupported archive version: {version}."
                )

            content_base = HEADER_SIZE + count * DESCRIPTOR_SIZE
            if total_size < content_base:
                raise BadArchiveError(
                    f"Archive truncated: requires {content_base} bytes for descriptors, but file is {total_size} bytes."
                )

            desc_bytes_len = count * DESCRIPTOR_SIZE
            desc_buf = f.read(desc_bytes_len)
            if len(desc_buf) < desc_bytes_len:
                raise BadArchiveError(
                    f"Archive truncated: expected {desc_bytes_len} descriptor bytes, got {len(desc_buf)}."
                )

        infos: list[ArchiveInfo] = []
        seen: set[str] = set()
        for i in range(count):
            desc_offset = i * DESCRIPTOR_SIZE
            info = cls._parse_descriptor(
                desc_buf, desc_offset, i, content_base, total_size
            )
            if info.name in seen:
                raise BadArchiveError(
                    f"Duplicate entry name in archive: '{info.name}'."
                )
            seen.add(info.name)
            infos.append(info)
        return infos

    @classmethod
    def pack(
        cls,
        source: Path | str,
        output: Path | str | None = None,
        *,
        deduplicate: bool = True,
        exclude: Iterable[str] = DEFAULT_EXCLUDES,
    ) -> Path:
        """Packs a folder or file directly into a .brarchive file.

        Args:
            source: Path to the directory or single file to archive.
            output: Optional custom output file path. Defaults to <source>.brarchive.
            deduplicate: Enable SHA-256 payload deduplication (default: True).
            exclude: Filename glob patterns to exclude (default: .git, Thumbs.db, etc.).

        Returns:
            Path: The path to the compiled .brarchive file.
        """
        src_path = Path(source)
        if not src_path.exists():
            raise FileNotFoundError(f"Source path does not exist: '{src_path}'")

        # Determine output file path without stripping dotted version segments
        if output is None:
            base = src_path if src_path.name else src_path.resolve()
            out_path = base.with_name(f"{base.name}.brarchive")
        else:
            out_path = Path(output)
            if out_path.suffix != ".brarchive":
                out_path = out_path.with_name(f"{out_path.name}.brarchive")

        exclude_list = tuple(exclude)
        archive = cls(deduplicate=deduplicate)

        if src_path.is_file():
            archive.write(src_path, arcname=src_path.name)
        else:
            # Walk directory and filter excluded files
            for item in sorted(src_path.rglob("*")):
                if not item.is_file():
                    continue

                rel_parts = item.relative_to(src_path).parts
                if any(
                    any(fnmatch.fnmatch(part, pat) for pat in exclude_list)
                    for part in rel_parts
                ):
                    continue

                rel_name = item.relative_to(src_path).as_posix()
                archive.write(item, arcname=rel_name)

        return archive.save(out_path)

    @classmethod
    def unpack(
        cls, archive_path: Path | str, output_dir: Path | str | None = None
    ) -> Path:
        """Unpacks a .brarchive file (or folder of .brarchive files) to disk.

        Args:
            archive_path: Path to the .brarchive file or folder of .brarchive files.
            output_dir: Optional extraction directory. Defaults to <archive_name> folder.

        Returns:
            Path: Destination extraction directory.
        """
        target_src = Path(archive_path)
        if not target_src.exists():
            raise FileNotFoundError(f"Archive path does not exist: '{target_src}'")

        if target_src.is_file():
            out_dir = (
                Path(output_dir) if output_dir else target_src.parent / target_src.stem
            )
            archive = cls(target_src)
            return archive.extractall(out_dir)
        else:
            # Recursively unpack all .brarchive files inside directory
            out_base = Path(output_dir) if output_dir else target_src
            archives = list(target_src.rglob("*.brarchive"))
            if not archives:
                raise FileNotFoundError(f"No .brarchive files found in '{target_src}'")
            for arc_file in archives:
                rel = arc_file.relative_to(target_src)
                dest = out_base / rel.with_suffix("")
                archive = cls(arc_file)
                archive.extractall(dest)
            return out_base

    @classmethod
    def from_bytes(cls, data: bytes | bytearray | memoryview) -> BrArchive:
        """Constructs a BrArchive instance directly from in-memory bytes.

        Args:
            data: Raw .brarchive bytes.

        Returns:
            BrArchive: Populated archive instance.
        """
        return cls(bytes(data))


# ---------------------------------------------------------------------------
# Pack Archiver
# ---------------------------------------------------------------------------


class BrArchivePacker:
    """Builds packs in the `__brarchive/` layout Minecraft's own packs use.

    While a brarchive build runs, the files that end up inside an archive are kept in
    memory instead of being written to the pack (see `capture`). At the end of the
    build, `bake` writes each pack's archives from those files and from what is on disk.

    The rules copy what Mojang's built-in packs do (checked against the vanilla resource
    and behavior packs of Minecraft 1.26.63):

    - `__brarchive/` sits at the pack root and mirrors the pack's folders. Each folder
      gets its own archive, `textures/blocks/` becoming
      `__brarchive/textures/blocks.brarchive`. A folder that only holds other folders
      gets an archive with no entries.
    - An archive only lists the files that sit directly in its folder, by file name.
    - Files at the pack root, such as `manifest.json` and `pack_icon.png`, stay loose.
    - Stored files (`STORED_EXTENSIONS`) go into the archive with their content. A few
      JSON files the game also reads loose are stored and kept on disk too.
    - Every other file stays loose and is listed in the archive as an empty entry.
    - Contents are not deduplicated.
    """

    ARCHIVE_DIR: ClassVar[str] = "__brarchive"
    """The folder, at the pack root, that holds the archives."""

    PACK_OPTIMIZATION_VERSION: ClassVar[str] = "0.1.0"
    """The `pack_optimization_version` Minecraft's own archived packs have in their
    manifest."""

    STORED_EXTENSIONS: ClassVar[frozenset[str]] = frozenset(
        {
            ".json",
            ".png",
            ".tga",
            ".ogg",
            ".fsb",
            ".wav",
            ".material",
            ".mcstructure",
            ".nbt",
        }
    )
    """The files stored in the archives. Other files stay loose and get an empty entry."""

    KEEP_LOOSE: ClassVar[tuple[str, ...]] = (
        "texts/languages.json",
        "textures/terrain_texture.json",
        "textures/flipbook_textures.json",
    )
    """Stored files that Mojang's packs also keep loose, as paths relative to the pack
    root."""

    SKIPPED_FOLDERS: ClassVar[frozenset[str]] = frozenset(
        {"__brarchive", "scripts", "subpacks"}
    )
    """Top-level folders left as they are, with no archive."""

    _lock: ClassVar[threading.RLock] = threading.RLock()
    """Synchronizes access to `_memory`."""

    _memory: ClassVar[dict[Path, bytes]] = {}
    """Stored files captured during the build, by absolute path, waiting for `bake`."""

    @staticmethod
    def _is_hidden(name: str) -> bool:
        return name.startswith(".")

    @staticmethod
    def _absolute(path: Path | str) -> Path:
        return Path(path).resolve()

    @classmethod
    def clear(cls, pack: Path | str | None = None) -> None:
        """Clears captured in-memory entries, optionally scoped to one pack root."""
        with cls._lock:
            if pack is None:
                cls._memory.clear()
                return
            pack_root = cls._absolute(pack)
            for path in [p for p in cls._memory if p.is_relative_to(pack_root)]:
                del cls._memory[path]

    @classmethod
    def _archived(cls, rel: PurePosixPath) -> bool:
        """Whether a file, by its path relative to the pack root, goes into an archive."""
        parts = rel.parts
        return (
            len(parts) >= 2
            and parts[0] not in cls.SKIPPED_FOLDERS
            and not any(cls._is_hidden(part) for part in parts)
        )

    @classmethod
    def _stored(cls, rel: PurePosixPath) -> bool:
        """Whether an archived file is stored with its content."""
        return cls._archived(rel) and rel.suffix.lower() in cls.STORED_EXTENSIONS

    @classmethod
    def _kept_loose(cls, rel: PurePosixPath) -> bool:
        return any(fnmatch.fnmatch(rel.as_posix(), p) for p in cls.KEEP_LOOSE)

    @classmethod
    def captures(cls, path: Path | str) -> bool:
        """Whether a file written to `path` is kept in memory by `capture`: brarchive is
        on and the file is stored in an archive rather than written to disk."""
        from anvil.lib.config import CONFIG

        if not CONFIG._BRARCHIVE:
            return False

        path = cls._absolute(path)
        for pack in (CONFIG.RP_PATH, CONFIG.BP_PATH):
            pack = cls._absolute(pack)
            if path.is_relative_to(pack):
                rel = PurePosixPath(path.relative_to(pack).as_posix())
                return cls._stored(rel) and not cls._kept_loose(rel)
        return False

    @classmethod
    def capture(cls, path: Path | str, data: bytes, append: bool = False) -> bool:
        """Keeps a file that a brarchive build stores in an archive in memory.

        Args:
            path: Where the file would be written.
            data: Its content.
            append: Add to the content captured so far instead of replacing it.

        Returns:
            bool: True when the file was captured, so it must not be written to disk.
                False when brarchive is off or the file stays loose, so it is written as
                usual.
        """
        if not cls.captures(path):
            return False
        resolved = cls._absolute(path)
        with cls._lock:
            cls._memory[resolved] = (
                (cls._memory.get(resolved, b"") + data) if append else bytes(data)
            )
        return True

    @classmethod
    def write_bytes(cls, path: Path | str, data: bytes) -> None:
        """Writes a file into a pack, or captures it when a brarchive build stores it."""
        if cls.capture(path, data):
            return
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    @classmethod
    def bake(cls, pack: Path | str) -> int:
        """Writes a pack's `__brarchive/` archives.

        Each archive holds the captured files of its folder, plus the files on disk
        there: stored files that reached the disk another way are moved into the
        archive, and the rest are listed as empty entries.

        Args:
            pack: The pack's root folder, which holds its `manifest.json`.

        Returns:
            int: The number of archives written.
        """
        pack = cls._absolute(pack)
        archive_root = pack / cls.ARCHIVE_DIR

        # Snapshot captured files of this pack without mutating _memory until bake succeeds.
        captured: dict[Path, dict[str, bytes]] = {}
        with cls._lock:
            captured_snapshot = {
                p: data for p, data in cls._memory.items() if p.is_relative_to(pack)
            }
        for path, data in captured_snapshot.items():
            captured.setdefault(path.parent, {})[path.name] = data

        # Every folder that gets an archive: folders on disk, and the folders of
        # captured files with all their parents.
        folders: set[Path] = set()
        if pack.is_dir():
            for sub in pack.rglob("*"):
                rel = PurePosixPath(sub.relative_to(pack).as_posix(), "x")
                if sub.is_dir() and cls._archived(rel):
                    folders.add(sub)
        for folder in captured:
            while folder != pack:
                folders.add(folder)
                folder = folder.parent

        to_remove: list[Path] = []
        if folders:
            pack.mkdir(parents=True, exist_ok=True)
            staging_root = Path(
                tempfile.mkdtemp(prefix=f".{cls.ARCHIVE_DIR}.", dir=pack)
            )
            try:
                for folder in sorted(folders):
                    entries = dict(captured.get(folder, {}))
                    if folder.is_dir():
                        for file in sorted(folder.iterdir()):
                            if not file.is_file() or cls._is_hidden(file.name):
                                continue
                            rel = PurePosixPath(file.relative_to(pack).as_posix())
                            if cls._stored(rel):
                                entries.setdefault(file.name, file.read_bytes())
                                if not cls._kept_loose(rel):
                                    to_remove.append(file)
                            else:
                                entries.setdefault(file.name, b"")

                    archive = BrArchive(deduplicate=False)
                    for name, data in entries.items():
                        archive.writestr(name, data)
                    rel_folder = folder.relative_to(pack)
                    archive.save(
                        staging_root
                        / rel_folder.parent
                        / f"{rel_folder.name}.brarchive"
                    )

                if archive_root.exists():
                    backup_root = staging_root.with_name(f"{staging_root.name}.old")
                    archive_root.rename(backup_root)
                    try:
                        staging_root.rename(archive_root)
                    except BaseException:
                        if not archive_root.exists() and backup_root.exists():
                            backup_root.rename(archive_root)
                        raise
                    shutil.rmtree(backup_root, ignore_errors=True)
                else:
                    staging_root.rename(archive_root)
            except BaseException:
                shutil.rmtree(staging_root, ignore_errors=True)
                raise
        elif archive_root.exists():
            shutil.rmtree(archive_root)

        with cls._lock:
            for path, data in captured_snapshot.items():
                if cls._memory.get(path) is data:
                    del cls._memory[path]

        for file in to_remove:
            file.unlink()
        # Remove the folders left empty, deepest first.
        for folder in sorted(folders, key=lambda f: len(f.parts), reverse=True):
            if folder.is_dir() and not any(folder.iterdir()):
                folder.rmdir()

        return len(folders)
