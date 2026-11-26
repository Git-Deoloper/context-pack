# Contributing

Context Pack is a small, offline CLI. Contributions should keep retrieval deterministic, source citations accurate, output budgets exact, and the runtime free of third-party dependencies and network calls.

## Local workflow

1. Use Python 3.10+ on Linux or macOS (or WSL).
2. Make a focused change and add a regression test for a real behavioral defect or new capability.
3. Run `PYTHONPATH=src python -m unittest discover -s tests -v`.
4. Build with `python -m pip wheel . --no-deps --no-build-isolation --wheel-dir dist` when changing packaging or entry points.

Use synthetic test documents. Never commit private source material, credentials, personal records, generated indexes, or packs from another person's files.

## Design expectations

- Source data remains inert. Do not add evaluation of Python, pickle imports, template execution, shell commands, or remote fetching.
- Maintain explicit bounds for files, total input, chunks, imports, queries, and output.
- Preserve original source lines after newline normalization; do not present generated text as a quotation.
- Treat schema changes as a versioning decision. Reject ambiguous or malformed imported data.
- Keep overwrite behavior explicit. Preserve the existing destination when a write fails.
- Explain retrieval tradeoffs in the README. Avoid claims about answer quality, token cost, model safety, or secret detection that the implementation cannot establish.

Issue reports should include Python/OS versions, the command, the observed error, and a minimal synthetic reproducer. A small test fixture is more useful than a sensitive index dump.
