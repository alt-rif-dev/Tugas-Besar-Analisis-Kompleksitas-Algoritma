import math
import time
from typing import Any, Callable, Dict, List, Sequence, Tuple


def iterative_permutations(items: Sequence[Any], sample_limit: int = 12) -> Tuple[int, List[List[Any]]]:
    """
    Generate all permutations of `items` iteratively using Lexicographic
    (Narayana Pandita) permutation order on index array.

    Time Complexity: O(n * n!)
    Space Complexity: O(n)
    """
    n = len(items)
    if n == 0:
        return 0, []

    indexes = list(range(n))
    count = 1
    samples: List[List[Any]] = [[items[i] for i in indexes]] if sample_limit > 0 else []

    while True:
        pivot = n - 2
        while pivot >= 0 and indexes[pivot] >= indexes[pivot + 1]:
            pivot -= 1
        if pivot < 0:
            break

        successor = n - 1
        while indexes[successor] <= indexes[pivot]:
            successor -= 1

        indexes[pivot], indexes[successor] = indexes[successor], indexes[pivot]

        left, right = pivot + 1, n - 1
        while left < right:
            indexes[left], indexes[right] = indexes[right], indexes[left]
            left += 1
            right -= 1

        count += 1
        if len(samples) < sample_limit:
            samples.append([items[i] for i in indexes])

    return count, samples


def recursive_permutations(items: Sequence[Any], sample_limit: int = 12) -> Tuple[int, List[List[Any]]]:
    """
    Generate all permutations of `items` recursively using backtracking swaps.

    Time Complexity: O(n * n!)
    Space Complexity: O(n) (call stack depth n + working list)
    """
    n = len(items)
    if n == 0:
        return 0, []

    working = list(items)
    samples: List[List[Any]] = []
    count = 0

    def backtrack(start: int) -> None:
        nonlocal count
        if start == n:
            count += 1
            if len(samples) < sample_limit:
                samples.append(working.copy())
            return

        for idx in range(start, n):
            working[start], working[idx] = working[idx], working[start]
            backtrack(start + 1)
            working[start], working[idx] = working[idx], working[start]

    backtrack(0)
    return count, samples


def measure_algorithm(
    func: Callable[[Sequence[Any], int], Tuple[int, List[List[Any]]]],
    items: Sequence[Any],
    sample_limit: int = 12,
) -> Dict[str, Any]:
    """Run a permutation algorithm and measure its wall-clock time in milliseconds."""
    start = time.perf_counter()
    count, samples = func(items, sample_limit)
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    return {
        "count": count,
        "samples": samples,
        "elapsed_ms": elapsed_ms,
    }


def run_benchmark(players: Sequence[Any], sizes: Sequence[int] = (5, 6, 7, 8)) -> List[Dict[str, Any]]:
    """Benchmark both iterative and recursive algorithms across input sizes."""
    results: List[Dict[str, Any]] = []
    for size in sizes:
        subset = list(players[:size])
        iter_res = measure_algorithm(iterative_permutations, subset, sample_limit=0)
        rec_res = measure_algorithm(recursive_permutations, subset, sample_limit=0)
        results.append(
            {
                "size": size,
                "possibilities": math.factorial(size),
                "iterative_ms": round(iter_res["elapsed_ms"], 4),
                "recursive_ms": round(rec_res["elapsed_ms"], 4),
            }
        )
    return results
