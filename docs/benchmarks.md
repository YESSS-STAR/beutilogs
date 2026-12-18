# Local benchmarks

On Bazzite 45 x86-64 with an Intel Core i7-12700H and CPython 3.15.3,
`PYTHONPATH=src python benchmarks/python_bench.py` measured five batches of
500 operations. Values are batch medians. The allocation column is the
tracemalloc peak for one additional call.

| Operation | 0.1.0 µs | 0.2.0 µs | 0.2.0 peak bytes |
| --- | ---: | ---: | ---: |
| One-frame capture | 9.7 | 47.5 | 4,274 |
| Three-frame capture | 136.8 | 70.4 | 5,780 |
| Nested capture | 181.2 | 91.8 | 7,021 |
| Group capture | 286.6 | 108.6 | 7,646 |
| Large local representation | — | 105.9 | 367,318 |
| Source resolution | — | 4.6 | 648 |
| JSON serialization | — | 8.4 | 3,439 |
| JSONL append | — | 59.3 | 6,911 |

The 0.1.0 baseline uses commit `e0d9335`. The two versions produce different
output and v2 adds structured analysis and explanations. The one-frame case
includes a module-level frame where the baseline did little source work.
The locals case includes creation of a 10,000-element list. Appends are
buffered by the operating system, with no explicit fsync.

On the same machine with Node 24.22.1,
`npm run compile && node dist/test/benchmark.js` indexed 50,000 input records
(5,417,290 bytes) in 190.0 ms and retained 2,000. Appending and indexing 100
records took 1.28 ms, and the 50-query mean was 2.33 ms. Process RSS after the
test was 127 MB, including Node and the generated fixture. These timings cover
the reader and index. Extension-host startup and watcher overhead remain unmeasured.
