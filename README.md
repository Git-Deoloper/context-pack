# Context Pack

**Turn local files into a small, cited context pack. Offline. No API keys.**

Context Pack indexes UTF-8 documents and code, finds passages with lexical BM25 search, and exports excerpts with relative paths and original line ranges. Its character budget covers the **entire exported file**, including citations, JSON metadata, Markdown formatting, and the final newline.

It organizes source material for your next research or coding prompt. It does not generate answers, verify claims, fetch websites, or call a model.

## Try it in a minute

Requires **Python 3.10+ on Linux or macOS**. Windows users can use WSL. Secure source reads require POSIX directory descriptors and `O_NOFOLLOW`; unsupported platforms fail explicitly.

```sh
git clone https://github.com/Git-Deoloper/context-pack.git
cd context-pack
python -m pip install .

context-pack index examples/docs --out /tmp/example-context-index.json
context-pack search /tmp/example-context-index.json "retrieval source citations"
context-pack pack /tmp/example-context-index.json "retrieval source citations" \
  --budget 2400 --out /tmp/example-context-pack.md
```

The included documents are **synthetic examples**, not academic evidence. Use your own folder when you are ready:

```sh
context-pack index ./docs --out /tmp/my-context-index.json \
  --exclude 'private/*' --exclude '*.draft.md'

context-pack pack /tmp/my-context-index.json "cache invalidation" \
  --top 8 --budget 6000 --format json --out /tmp/my-context-pack.json
```

`python -m context_pack` is equivalent to `context-pack`. To work directly from a checkout without installing, prefix commands with `PYTHONPATH=src` and use `python -m context_pack`.

Existing output files are preserved. Choose a new path or explicitly add `--force` to replace one. Writes use a temporary file in the destination directory, then an atomic exclusive link or replacement; created output files have mode `0600`. The destination filesystem must support those operations.

## What comes out

Markdown packs identify each excerpt before showing its source text as an indented code block:

```text
## [1] notes/retrieval.md:L12-L18

    Source text from the indexed file goes here.
```

JSON packs contain a versioned `format` field and an `excerpts` array. Each excerpt has:

| Field | Meaning |
| --- | --- |
| `id` | Deterministic identifier of the original indexed chunk |
| `path` | Relative POSIX source path, never an absolute source location |
| `start_line`, `end_line` | Original source line range, starting at 1 |
| `text` | Source excerpt, with normalized line endings |
| `truncated` | Whether the pack shortened the indexed chunk |

A shortened excerpt keeps its original chunk ID and adjusts its ending line. Chunks can begin or end partway through a long line, so a line citation can identify a partial line. UTF-8 BOMs are removed; CRLF and CR line endings become LF. Source-file SHA-256 hashes in the index describe the original bytes.

### The budget has one precise meaning

`--budget` limits Python's `len(output)`: **Unicode code points in the complete serialized output**, including formatting and the final newline. It is not a byte limit, token estimate, context-window guarantee, or cost prediction. A combining character or emoji sequence can occupy more than one code point; UTF-8 files can occupy more bytes than this character count.

Packs consider ranked chunks in order. A complete chunk is included when it fits; otherwise the tool finds a fitting prefix and marks it shortened. It does not summarize, rewrite, or invent missing text. A small budget or long source path may leave no room for an excerpt; the result remains valid and reports that no matching excerpt fits.

`search` displays full matching chunks and is **not budget-limited**. Use `pack` when the output must fit a limit. JSON search output also includes the numerical BM25 score.

## Commands and limits

```text
context-pack index ROOT [--out PATH] [--force] [limits] [--exclude GLOB]
context-pack search INDEX QUERY [--top N] [--format markdown|json] [--out PATH] [--force]
context-pack pack INDEX QUERY [--top N] [--budget N] [--format markdown|json] [--out PATH] [--force]
```

| Index option | Default | Maximum |
| --- | ---: | ---: |
| `--max-files` | 500 | 5,000 |
| `--max-file-bytes` | 262,144 (256 KiB) | 4,194,304 (4 MiB) |
| `--max-total-bytes` | 10,485,760 (10 MiB) | 33,554,432 (32 MiB) |
| `--max-chunks` | 10,000 | 50,000 |
| `--chunk-chars` | 1,600 | 20,000; minimum 64 |
| `--exclude` | No extra exclusions | 20 relative-path globs, 200 characters each |

All numeric limits must be positive integers. `--top` accepts 1–50 candidates; its default is 5 for search and 8 for packs. `--budget` accepts 256–1,000,000 characters and defaults to 6,000. JSON index imports are capped at 128 MiB, including their serialization overhead.

Indexing sorts directory entries for reproducible chunks and tie-breaking. File and chunk caps can produce a partial index; a warning and the stored `summary.stopped` field identify that case. Files larger than the remaining byte allowance are skipped, allowing smaller later files to fit. Inspect `summary.skipped` for counts by reason; skipped entries can include whole directories. Empty files are represented without chunks.

The chosen index output path is excluded from ingestion when it lies inside the source folder. Other old indexes and packs are ordinary files: keep them outside the source root or exclude their paths yourself.

### Included file types

Text extensions: `.txt`, `.md`, `.rst`, `.py`, `.js`, `.ts`, `.tsx`, `.jsx`, `.json`, `.toml`, `.yaml`, `.yml`, `.csv`, `.html`, `.css`, `.go`, `.rs`, `.java`, `.c`, `.h`, `.cpp`, `.hpp`, `.sh`, `.sql`, `.xml`.

Extensionless `README`, `LICENSE`, `Makefile`, and `Dockerfile` are also accepted, case-insensitively. There is no PDF, Office document, image, archive, or notebook extraction. Non-UTF-8 files, files with disallowed control characters, and non-regular files are skipped.

## Retrieval, with its limits visible

The implementation uses the BM25 term-frequency and document-length normalization family described in the Stanford *Introduction to Information Retrieval* chapter on [Okapi BM25](https://nlp.stanford.edu/IR-book/html/htmledition/okapi-bm25-a-non-binary-model-1.html).

For this tool, a “document” is a **chunk**. The exact variant is:

```text
idf(term) = ln(1 + (N - df(term) + 0.5) / (df(term) + 0.5))

score(chunk, query) = sum over distinct query terms:
  idf(term) * tf(term, chunk) * (k1 + 1)
  / (tf(term, chunk) + k1 * (1 - b + b * length(chunk) / average_length))

k1 = 1.2
b  = 0.75
```

The positive-IDF variant above keeps terms appearing in most chunks from receiving negative weights. Query repetition does not add extra weight. Ties sort by path, line, chunk part, and ID.

Tokenization applies Unicode NFKC normalization and case folding, then extracts runs of Unicode letters and numbers; punctuation and underscores separate terms. There is no stemming, language-specific segmentation, stop-word list, synonym expansion, embedding, or reranker. Languages without spaces and queries using different terminology can retrieve poorly. Splitting a long line can also split a word. A score measures lexical matching, not truth, source quality, completeness, or confidence.

## Local data and safe handling

There are **no runtime third-party dependencies, uploads, telemetry, subprocesses, or network calls**. Installing from source uses standard Python packaging tools, which may need to obtain build dependencies unless they are already installed.

Defaults skip hidden files/directories, common dependency/build folders (`node_modules`, `dist`, `build`, `venv`, `env`, `__pycache__`, `vendor`, `coverage`), common credential filenames, and key/certificate suffixes. Source symlinks are skipped, a symlink source root is rejected, and each source path component is opened relative to a held root directory descriptor with symlink following disabled. Paths cannot escape that root. Root resolution establishes the source boundary; do not change source directories while indexing.

**These filename defaults are not a secret scanner.** Credentials in `settings.py`, private records in a normal Markdown file, or proprietary source code can still be indexed. Indexes contain full stored excerpts. Inspect both the inputs and the exported pack before sending anything to an AI service or another person. Add your own exclusions, protect backups, and ignore custom index filenames in Git. The default generated filenames are included in this repository's ignore rules.

`index` prints counts and the chosen output path, never document excerpts. Only explicit `search` and `pack` commands display source content. Their `--out` option writes content to a file instead. Source data is never executed. Imported indexes undergo bounded JSON and schema validation, including paths, duplicate keys/IDs, line ranges, field types, and content IDs. This validation checks structure; it does not authenticate the index's author or prove the truth of its source material.

Markdown places source text in code blocks and escapes citation formatting; JSON serializes it as string data. Neither format makes prompt injection harmless to a downstream model. Treat embedded instructions as untrusted source content. Stored line references describe the indexing snapshot and can become stale after source files change; rebuild the index when your sources change.

## Develop and verify

```sh
PYTHONPATH=src python -m unittest discover -s tests -v
python -m pip wheel . --no-deps --no-build-isolation --wheel-dir dist
python -m pip install --no-deps dist/cantalop_context_pack-0.1.0-py3-none-any.whl
context-pack --version
```

The offline wheel-build command assumes compatible `setuptools` and `wheel` are installed. Tests use only the standard library and temporary files. They cover exact budget boundaries in both formats, Unicode, original line citations, ranking, symlinks, output-index exclusion, malformed imports, terminal-control rejection, inert source text, and overwrite protection. CI also builds and installs the wheel and exercises the installed entry point.

See [CONTRIBUTING.md](CONTRIBUTING.md) for changes and [SECURITY.md](SECURITY.md) for the security scope. Licensed under [MIT](LICENSE).
