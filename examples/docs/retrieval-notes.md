# A small retrieval experiment

This is synthetic documentation for testing Context Pack, not a research result.

Lexical retrieval finds passages that share words with a query. BM25 weights term
matches using their frequency in a passage and their frequency across the corpus.
An uncommon matching word can be useful evidence that a passage is relevant.

A passage can still be irrelevant even when its words match. Inspect each cited
excerpt in its original file before using it in an answer. Retrieval scores do not
measure truth, source quality, or the correctness of an eventual model response.

Original line numbers help a reader return to the context around an excerpt.
