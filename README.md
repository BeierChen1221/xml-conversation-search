# XML Conversation Search

A Python conversation management library with XML persistence, SQLite-backed character N-gram indexing, message version management, and conversation-level concurrency control.

This project was developed as a database coursework project with AI-assisted design, implementation support and documentation. It focuses on data storage and retrieval rather than chatbot inference or a web interface.

## Features

- Create, retrieve, rename, delete, pin and export conversations.
- Preserve message versions through parent-message relationships and an active conversation path.
- Validate persistent XML records using XSD and Python validation.
- Store conversations in individual files distributed across ID-prefix directories.
- Use unigram, bigram and trigram inverted indexes to filter keyword-search candidates, then verify exact matches against XML content.
- Coordinate updates with conversation-level file locks and atomic file replacement.
- Mark stale indexes and fall back to XML scanning for unindexed records.

## Architecture

```mermaid
flowchart TD
    A[ConversationManager] --> B[Data models]
    A --> C[XMLStorage]
    A --> D[TransactionManager]
    A --> E[SearchEngine]
    A --> F[SearchIndex]
    B --> C
    C --> G[XML files and XSD]
    D --> H[Conversation-level file locks]
    E --> F
    E --> C
    F --> I[SQLite N-gram index]
```

## Benchmark results

The following recorded experiments used synthetic XML conversations on a Windows machine with an Intel Core i9-13900HX and 32 GB RAM. Each search was repeated three times. Indexed search was compared against full scan with result consistency checks.

| Dataset size | Rare keyword: full scan | Rare keyword: indexed | Speedup |
|---|---:|---:|---:|
| 10 MB | 0.1038 s | 0.0043 s | 24.25× |
| 100 MB | 1.0002 s | 0.0246 s | 40.71× |
| 1 GB | 8.2021 s | 0.1226 s | 66.92× |
| 10 GB | 427.8723 s | 1.7098 s | 250.24× |

The 10 GB synthetic dataset contained 81,918 conversations and approximately 3.93 million messages. The no-match query achieved a 938.93× speedup (397.6301 s to 0.4235 s). The 10 GB index took about 84 minutes to build and used approximately 3.02 GB of additional storage. These are historical results from the original coursework experiments, not guaranteed performance on other data or hardware.

![Search time across dataset sizes](figures/Search_Time_Comparison.png)

![Speedup and index construction cost](figures/Search_Speedup_and_Index_Build.png)

Raw historical measurements are available in [results/](results/).

## Repository structure

```text
conversation_library/   Core implementation
schemas/                XML schema
tests/                  Functional, persistence and concurrency tests
experiments/            Synthetic data generation and benchmarks
results/                Recorded benchmark CSV files
figures/                Original benchmark figures
demo.py                 Runnable example
requirements.txt        Original pinned dependency versions
```

## Getting started

The original development environment used Python 3.10.10. From the repository root:

```bash
python -m venv .venv
```

Activate the environment in Windows Git Bash:

```bash
source .venv/Scripts/activate
```

On Linux/macOS, use `source .venv/bin/activate`.

```bash
python -m pip install -r requirements.txt
python demo.py
python -m unittest discover -s tests -v
```

The demo creates its own local XML files and index. No downloaded dataset is required.

## Reproduce a small benchmark

```bash
python -m experiments.generate_data --size 10
python -u -m experiments.benchmark --size 10
python -m experiments.plot_results
```

The benchmark writes measurements back to the corresponding CSV under `results/`. Keep a copy of the historical CSV if comparing new runs.

Optional benchmark sizes: 100, 1000 and 10000 MB. Larger datasets require substantial time and additional disk space for the index. Generated data are intentionally excluded from Git; use the generator to reproduce them.

## Limitations

- XML data and the SQLite index do not share a single atomic transaction.
- Search results are not guaranteed to represent a global transactional snapshot during concurrent mutations.
- Indexed search still enumerates conversation IDs, and indexing introduces write and storage overhead.
- The reported benchmarks use synthetic text; real-world retrieval performance may differ.
- The recorded tests cover finite workloads, not production-scale concurrency.

This repository contains the coursework implementation, not a production database engine.
