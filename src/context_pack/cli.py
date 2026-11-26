"""Command-line interface. Content output occurs only for explicit search/pack commands."""

from __future__ import annotations

import argparse
import sys

from . import __version__
from .engine import atomic_write, build_index, pack, read_index_bytes, render_search, search
from .schema import ContextPackError, DEFAULTS, encode_index, parse_index


def parser():
    root = argparse.ArgumentParser(prog="context-pack", description="Offline lexical search and cited context packs from local text. No model calls or uploads.")
    root.add_argument("--version", action="version", version=f"context-pack {__version__}")
    commands = root.add_subparsers(dest="command", required=True)
    index = commands.add_parser("index", help="Build a bounded JSON index; prints counts, not source excerpts")
    index.add_argument("root", help="Local source directory; symlinks and hidden files are skipped")
    index.add_argument("--out", default="context-index.json", help="Index destination (default: context-index.json)")
    index.add_argument("--force", action="store_true", help="Explicitly replace an existing output file")
    for key in ["max_files", "max_file_bytes", "max_total_bytes", "max_chunks", "chunk_chars"]:
        index.add_argument("--" + key.replace("_", "-"), type=int, default=DEFAULTS[key], help=f"Default: {DEFAULTS[key]}")
    index.add_argument("--exclude", action="append", default=[], help="Skip a relative POSIX-path glob; repeat up to 20 times")
    for command in ["search", "pack"]:
        child = commands.add_parser(command, help="Print matching excerpts" if command == "search" else "Print a strictly character-budgeted, cited pack")
        child.add_argument("index", help="Previously generated JSON index")
        child.add_argument("query", help="Lexical search terms")
        child.add_argument("--top", type=int, default=5 if command == "search" else 8, help="Maximum candidate chunks (1–50)")
        child.add_argument("--format", choices=["markdown", "json"], default="markdown")
        child.add_argument("--out", help="Write to a file instead of stdout")
        child.add_argument("--force", action="store_true", help="Explicitly replace an existing output file")
        if command == "pack":
            child.add_argument("--budget", type=int, default=6000, help="Maximum characters in the entire output, including framing (default: 6000)")
    return root


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.command == "index":
            config = {key: getattr(args, key) for key in DEFAULTS}
            index = build_index(args.root, config, output_path=args.out)
            atomic_write(args.out, encode_index(index), force=args.force)
            summary = index["summary"]
            print(f"Indexed {summary['files_indexed']} files and {summary['chunks_indexed']} chunks ({summary['bytes_indexed']} source bytes).")
            print(f"Skipped {sum(summary['skipped'].values())} entries. Wrote {args.out}.")
            if summary["stopped"]:
                print(f"Stopped at {summary['stopped']}; the index contains only the processed portion.", file=sys.stderr)
            return 0
        if args.force and not args.out:
            raise ContextPackError("--force requires --out.")
        index = parse_index(read_index_bytes(args.index))
        matches = search(index, args.query, args.top)
        output = pack(matches, args.budget, args.format) if args.command == "pack" else render_search(matches, args.format)
        if args.out:
            atomic_write(args.out, output, force=args.force)
            print(f"Wrote {len(output)} characters to {args.out}.", file=sys.stderr)
        else:
            sys.stdout.write(output)
        return 0
    except BrokenPipeError:
        return 0
    except (ContextPackError, OSError) as exc:
        print(f"context-pack: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
