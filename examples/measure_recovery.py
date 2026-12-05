"""Measure the cost of inventory and recovery on the bundled PE fixture."""
import json
from statistics import median
from time import perf_counter

from reax.datasets import ROOT, worker


def main():
    file = ROOT / "portable/calculator.dll"
    data = file.read_bytes()
    samples = {"separate_ms": [], "combined_ms": []}

    def separate():
        inventory = worker(file.name, data)
        return {**inventory, "recovery": worker(file.name, data, decompile=True)}

    def combined():
        return worker(file.name, data, decompile=True, inventory=True)

    assert separate() == combined()
    methods = (("separate_ms", separate), ("combined_ms", combined))
    for round_index in range(25):
        methods_this_round = methods if round_index % 2 == 0 else reversed(methods)
        for label, fn in methods_this_round:
            start = perf_counter()
            fn()
            samples[label].append((perf_counter() - start) * 1000)
    times = {key: round(median(values), 2) for key, values in samples.items()}
    print(json.dumps({"fixture": file.name, "pairs": 25, **times,
                      "latency_reduction_percent": round(100 * (1 - times["combined_ms"] / times["separate_ms"]), 1)}, indent=2))


if __name__ == "__main__":
    main()
