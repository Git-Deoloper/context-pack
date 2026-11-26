"""A bounded, non-executing JSON index schema."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import PurePosixPath

FORMAT = "context-pack-index-v1"
MAX_INDEX_BYTES = 128 * 1024 * 1024
CAPS = {"max_files": 5000, "max_file_bytes": 4 * 1024 * 1024,
        "max_total_bytes": 32 * 1024 * 1024, "max_chunks": 50000,
        "chunk_chars": 20000}
DEFAULTS = {"max_files": 500, "max_file_bytes": 256 * 1024,
            "max_total_bytes": 10 * 1024 * 1024, "max_chunks": 10000,
            "chunk_chars": 1600, "exclude": []}


class ContextPackError(ValueError):
    """An actionable input, filesystem, or schema error."""


def unsafe_controls(value, allowed=""):
    return any((ord(char) < 32 or 127 <= ord(char) <= 159) and char not in allowed for char in value)


def integer(value, label, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ContextPackError(f"{label} must be an integer from {minimum} to {maximum}.")
    return value


def relative_path(value):
    if not isinstance(value, str) or not value or len(value) > 1000:
        raise ContextPackError("Index paths must be nonempty relative paths up to 1,000 characters.")
    if unsafe_controls(value) or "\\" in value or ":" in value:
        raise ContextPackError("Index paths cannot contain control characters, backslashes, or drive prefixes.")
    parts = value.split("/")
    if value.startswith("/") or any(part in {"", ".", ".."} for part in parts):
        raise ContextPackError("Index paths cannot be absolute or traverse parent directories.")
    if PurePosixPath(value).as_posix() != value:
        raise ContextPackError("Index path is not canonical.")
    try:
        value.encode("utf-8")
    except UnicodeError as exc:
        raise ContextPackError("Index paths must be UTF-8 text.") from exc
    return value


def settings(raw=None):
    raw = {} if raw is None else raw
    if not isinstance(raw, dict) or set(raw) - set(DEFAULTS):
        raise ContextPackError("Unknown index settings.")
    result = dict(DEFAULTS)
    result.update(raw)
    for key, cap in CAPS.items():
        integer(result[key], key, 64 if key == "chunk_chars" else 1, cap)
    excludes = result["exclude"]
    if not isinstance(excludes, list) or len(excludes) > 20 or any(
        not isinstance(pattern, str) or not 1 <= len(pattern) <= 200 or unsafe_controls(pattern)
        for pattern in excludes
    ):
        raise ContextPackError("Use at most 20 exclusion globs, each 1–200 characters.")
    try:
        for pattern in excludes:
            pattern.encode("utf-8")
    except UnicodeError as exc:
        raise ContextPackError("Exclusion patterns must be valid UTF-8.") from exc
    result["exclude"] = list(excludes)
    return result


def chunk_id(path, start_line, end_line, part, text):
    payload = json.dumps([path, start_line, end_line, part, text],
                         ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:32]


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ContextPackError("Index contains duplicate JSON object keys.")
        result[key] = value
    return result


def validate_index(raw):
    if not isinstance(raw, dict) or set(raw) != {"format", "settings", "files", "chunks", "summary"} or raw.get("format") != FORMAT:
        raise ContextPackError("Expected a Context Pack version 1 JSON index.")
    if not isinstance(raw["settings"], dict) or set(raw["settings"]) != set(DEFAULTS):
        raise ContextPackError("Index must contain its complete indexing settings.")
    config = settings(raw["settings"])
    files, chunks = raw["files"], raw["chunks"]
    if not isinstance(files, list) or len(files) > config["max_files"]:
        raise ContextPackError("Index has an invalid file list.")
    if not isinstance(chunks, list) or len(chunks) > config["max_chunks"]:
        raise ContextPackError("Index has an invalid chunk list.")
    paths, total_bytes = {}, 0
    for item in files:
        if not isinstance(item, dict) or set(item) != {"path", "sha256", "bytes", "line_count"}:
            raise ContextPackError("Invalid file metadata.")
        path = relative_path(item["path"])
        if path in paths:
            raise ContextPackError("Index contains duplicate file paths.")
        if not isinstance(item["sha256"], str) or not re.fullmatch(r"[a-f0-9]{64}", item["sha256"]):
            raise ContextPackError("File hash must be a SHA-256 hexadecimal digest.")
        total_bytes += integer(item["bytes"], "File byte size", 0, config["max_file_bytes"])
        integer(item["line_count"], "File line count", 0, config["max_file_bytes"] + 1)
        paths[path] = item
    if total_bytes > config["max_total_bytes"]:
        raise ContextPackError("Index exceeds its total source-byte limit.")
    ids, positions = set(), set()
    text_bytes, file_text_bytes = 0, {}
    for item in chunks:
        if not isinstance(item, dict) or set(item) != {"id", "path", "start_line", "end_line", "part", "text"}:
            raise ContextPackError("Invalid chunk metadata.")
        path = relative_path(item["path"])
        if path not in paths:
            raise ContextPackError("Chunk refers to an unknown source file.")
        start = integer(item["start_line"], "Start line", 1, paths[path]["line_count"])
        end = integer(item["end_line"], "End line", start, paths[path]["line_count"])
        part = integer(item["part"], "Chunk part", 0, config["max_chunks"] - 1)
        text = item["text"]
        if not isinstance(text, str) or not text or len(text) > config["chunk_chars"] or unsafe_controls(text, "\t\n"):
            raise ContextPackError("Chunk text is invalid or exceeds the character limit.")
        if end != start + text.count("\n") - int(text.endswith("\n")):
            raise ContextPackError("Chunk line range does not match its text.")
        try:
            size = len(text.encode("utf-8"))
            text_bytes += size
            file_text_bytes[path] = file_text_bytes.get(path, 0) + size
        except UnicodeError as exc:
            raise ContextPackError("Chunk text must be valid UTF-8.") from exc
        expected = chunk_id(path, start, end, part, text)
        if item["id"] != expected or item["id"] in ids or (path, part) in positions:
            raise ContextPackError("Chunk IDs or positions are invalid or duplicated.")
        ids.add(item["id"])
        positions.add((path, part))
    if text_bytes > config["max_total_bytes"]:
        raise ContextPackError("Chunk text exceeds the source-byte limit.")
    if any(size > paths[path]["bytes"] for path, size in file_text_bytes.items()):
        raise ContextPackError("Chunk text exceeds its source file's byte size.")
    summary = raw["summary"]
    if not isinstance(summary, dict) or set(summary) != {"files_indexed", "chunks_indexed", "bytes_indexed", "skipped", "stopped"}:
        raise ContextPackError("Invalid index summary.")
    for key, expected in [("files_indexed", len(files)), ("chunks_indexed", len(chunks)), ("bytes_indexed", total_bytes)]:
        if type(summary[key]) is not int or summary[key] != expected:
            raise ContextPackError("Index summary does not match the indexed data.")
    if not isinstance(summary["skipped"], dict) or len(summary["skipped"]) > 30 or any(
        not isinstance(key, str) or not re.fullmatch(r"[a-z0-9_]{1,40}", key) or type(value) is not int or value < 0
        for key, value in summary["skipped"].items()
    ):
        raise ContextPackError("Invalid skipped-file counts.")
    if summary["stopped"] is not None and (not isinstance(summary["stopped"], str) or summary["stopped"] not in {"file_limit", "chunk_limit", "total_limit"}):
        raise ContextPackError("Invalid index stop reason.")
    return raw


def parse_index(data):
    if not isinstance(data, (bytes, str)):
        raise ContextPackError("Index must be UTF-8 JSON.")
    try:
        encoded = data if isinstance(data, bytes) else data.encode("utf-8")
        if len(encoded) > MAX_INDEX_BYTES:
            raise ContextPackError("Index exceeds the 128 MiB import limit.")
        raw = json.loads(encoded.decode("utf-8"), object_pairs_hook=_unique_object,
                         parse_constant=lambda _: (_ for _ in ()).throw(ContextPackError("Non-finite JSON values are not allowed.")))
    except ContextPackError:
        raise
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise ContextPackError("Index is not valid UTF-8 JSON.") from exc
    return validate_index(raw)


def encode_index(index):
    output = json.dumps(validate_index(index), ensure_ascii=False, indent=2) + "\n"
    if len(output.encode("utf-8")) > MAX_INDEX_BYTES:
        raise ContextPackError("Serialized index exceeds 128 MiB; reduce the file or chunk limits.")
    return output
