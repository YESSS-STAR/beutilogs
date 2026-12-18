# Performance measurements

Local measurements on Bazzite x86-64, Linux 6.18, Intel Core i7-12700H, CPython 3.15.3 and Node 22.16.0. Run `PYTHONPATH=src python benchmarks/python_capture.py` to reproduce. The baseline was commit `e0d9335`. Each Python measurement is the median of seven batches of 500 operations (150 for writes), with warmed exception objects. The script also prints peak traced allocation for one operation.

| Median per operation | Python 0.1.0 | Python 0.2.0 |
| --- | ---: | ---: |
| One frame | 10.4 µs | 57.1 µs |
| Three frames | 140.2 µs | 72.2 µs |
| Explicit cause | 153.0 µs | 84.3 µs |
| Exception group | 265.6 µs | 97.6 µs |
| Large local | 14.4 µs | 62.7 µs |
| Serialize representative record | 1.7 µs | 8.2 µs |
| Append and render to a null stream | 170.5 µs | 107.6 µs |
| Local inspection alone | — | 4.5 µs |
| Warm source resolution alone | — | 4.4 µs |

Version 2 records include more data, and the one-frame path performs additional source, explanation, and inspection work. The terminal-sink benchmark measures buffered local writes without an fsync guarantee. The source cache holds up to 16 small files and keys each entry by filesystem metadata. Filesystem timestamps can have different granularity across platforms.

After compiling the extension, run `node --expose-gc benchmarks/extension.mjs`. A synthetic 6.82 MB log with 50,000 events took approximately 195 ms to index with 2,000 retained events. A single appended event took 0.66 ms to ingest, one full-text search took 1.67 ms, and an unchanged poll took 0.55 ms. These are component timings for the index and reader. Editor startup and native watcher overhead depend on the workspace and editor host.
