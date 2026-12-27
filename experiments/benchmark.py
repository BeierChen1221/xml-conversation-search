import argparse
import csv
import time
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory

from conversation_library.xml_storage import XMLStorage
from conversation_library.search_engine import SearchIndex, SearchEngine


def measure_search(engine, keyword, use_index):

    start = time.perf_counter()

    results = engine.search(keyword, use_index)

    elapsed = time.perf_counter() - start

    ids = {c.conversation_id for c in results}

    return elapsed, ids


def run_benchmark(size_mb, repeats):

    dataset = Path(f"data/benchmarks/{size_mb}MB")
    data_dir = dataset / "conversations"

    if not data_dir.is_dir():
        raise FileNotFoundError("Dataset not found")

    storage = XMLStorage(data_dir=data_dir)

    ids = list(storage.iter_ids())

    if not ids:
        raise ValueError("Dataset is empty")

    actual_mb = sum(
        storage.path_for(cid).stat().st_size
        for cid in ids
    ) / 1e6

    results_dir = Path("results")
    results_dir.mkdir(exist_ok=True)

    rows = []

    with TemporaryDirectory(dir=dataset) as temp:

        db_path = Path(temp) / "search.db"

        start = time.perf_counter()

        index = SearchIndex(db_path)

        print("Building search index...", flush=True)

        for i, cid in enumerate(ids, start=1):
            conversation = storage.load(cid)
            index.index_conversation(conversation)

            if i % 100 == 0 or i == len(ids):
                elapsed = time.perf_counter() - start
                progress = i / len(ids) * 100

                print(
                    f"Indexed: {i}/{len(ids)} "
                    f"({progress:.2f}%) | "
                    f"Elapsed: {elapsed:.1f} s",
                    flush=True
                )

        build_time = time.perf_counter() - start

        index_mb = db_path.stat().st_size / 1e6

        engine = SearchEngine(storage, index)

        print(f"Dataset size: {actual_mb:.2f} MB")
        print("Conversations:", len(ids))
        print(f"Index build time: {build_time:.4f} s")
        print(f"Index size: {index_mb:.4f} MB")

        keywords = [
            ("Rare keyword", "benchmark needle"),
            ("No match", "unknown_keyword_2026")
        ]

        if size_mb <= 100:
            keywords.append(
                ("Common keyword", "database")
            )

        for query_type, keyword in keywords:

            scan_times = []
            index_times = []

            candidates, indexed = index.search_plan(keyword)

            for i in range(repeats):

                # Alternate execution order
                modes = (False, True) if i % 2 == 0 else (
                    True, False
                )

                timings = {}
                matches = {}

                for mode in modes:
                    elapsed, found = measure_search(
                        engine, keyword, mode
                    )

                    timings[mode] = elapsed
                    matches[mode] = found

                if matches[False] != matches[True]:
                    raise RuntimeError(
                        f"Search result mismatch: {keyword}"
                    )

                scan_times.append(timings[False])
                index_times.append(timings[True])

            scan_avg = mean(scan_times)
            index_avg = mean(index_times)
            speedup = scan_avg / index_avg

            print(f"\nKeyword: {keyword}")
            print("Candidates:", len(candidates))
            print("Matches:", len(matches[True]))
            print(f"Full scan: {scan_avg:.6f} s")
            print(f"Indexed search: {index_avg:.6f} s")
            print(f"Speedup: {speedup:.2f}x")
            print("Results consistent: True")

            rows.append({
                "target_mb": size_mb,
                "actual_mb": actual_mb,
                "conversations": len(ids),
                "query_type": query_type,
                "keyword": keyword,
                "repeats": repeats,
                "candidates": len(candidates),
                "matches": len(matches[True]),
                "index_build_s": build_time,
                "index_size_mb": index_mb,
                "full_scan_s": scan_avg,
                "indexed_search_s": index_avg,
                "speedup": speedup,
                "consistent": True
            })

    output = results_dir / f"benchmark_{size_mb}MB.csv"

    with output.open("w", newline="", encoding="utf-8") as f:

        writer = csv.DictWriter(
            f, fieldnames=rows[0].keys()
        )

        writer.writeheader()
        writer.writerows(rows)

    print("\nResults saved to:", output)


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument("--size", type=int, required=True)
    parser.add_argument("--repeats", type=int, default=3)

    args = parser.parse_args()

    if args.repeats <= 0:
        parser.error("--repeats must be positive")

    run_benchmark(args.size, args.repeats)