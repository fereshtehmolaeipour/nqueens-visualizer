"""معیارسنجی سه‌الگوریتمی بدون نمایش (بدون Tkinter).

هدف این فایل
    عقب‌گرد، بررسی پیشرو+MRV و ژنتیک را روی همان N اجرا کند و زمان و
    شمارنده‌ها را گزارش دهد. زبانهٔ «مقایسه الگوریتم‌ها» همین توابع را
    در یک نخ جدا صدا می‌زند.

مرز زمان‌سنجی
    فقط time.perf_counter دور خود محاسبه است.
    رسم صفحه، تأخیر انیمیشن، کلیک کاربر و کشیدن نمودار داخل زمان نیستند.

تکرارها
    عقب‌گرد و بررسی پیشرو قطعی‌اند؛ هر کدام ۷ بار تکرار می‌شوند و
    زمان گزارش‌شده میانهٔ همان تکرارهاست.
    ژنتیک ۳۰ بار با دانه‌های متفاوت اجرا می‌شود.
    اجراهای ناموفق حذف نمی‌شوند و داخل میانه و نرخ موفقیت می‌مانند.

هشدار علمی
    شمارندهٔ «ارزیابی» در سه الگوریتم واحد یکسانی نیست.
    تعریف دقیق در EVALUATION_DEFINITIONS آمده است.
"""

from __future__ import annotations

import csv
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Union

from forward_checking import solve_forward_checking
from genetic_algorithm import GeneticConfig, solve_genetic
from solver import FINISH, SOLUTION, is_valid_solution, solve

PathLike = Union[str, Path]
ProgressCallback = Callable[[int, int, str], None]

# چند بار الگوریتم‌های قطعی تکرار شوند تا زمان پایدارتر شود.
DETERMINISTIC_REPEATS = 7
# چند اجرای مستقل برای الگوریتم ژنتیک.
GENETIC_RUNS = 30
# دانهٔ اولین اجرای ژنتیک؛ بعدی‌ها 1001، 1002، ...
GENETIC_SEED_START = 1000

EVALUATION_DEFINITIONS = (
    "عقب‌گرد: هر ارزیابی یعنی یک خانهٔ کاندید که با وزیرهای قبلی مقایسه شده است.",
    "بررسی پیشرو + MRV: «ارزیابی» هر مقدار امتحان‌شده برای متغیر انتخاب‌شده است. "
    "مقایسه‌های تک‌تک ستون و قطر، از جمله انتشار به دامنه‌های آینده، جدا شمرده می‌شوند.",
    "الگوریتم ژنتیک: هر ارزیابی یعنی محاسبهٔ برازندگی یک کروموزوم.",
    "این سه شمارنده کار محاسباتی یکسانی را نشان نمی‌دهند. زمان اجرا جداگانه و با مرز یکسان سنجیده شده است.",
)


@dataclass(frozen=True)
class RunRecord:
    """یک اجرای اندازه‌گیری‌شده؛ موفق یا ناموفق فرقی ندارد، هر دو ثبت می‌شوند."""

    algorithm: str
    n: int
    run_number: int
    seed: Optional[int]
    success: bool
    execution_time_s: float
    evaluations: int
    constraint_checks: Optional[int]
    search_nodes: Optional[int]
    generations: Optional[int]
    best_fitness: Optional[int]
    solution: Optional[tuple[int, ...]]
    best_chromosome: Optional[tuple[int, ...]]


@dataclass(frozen=True)
class AlgorithmSummary:
    """جمع‌بندی همهٔ اجراهای یک الگوریتم؛ شکست‌ها هم داخل آمار می‌مانند."""

    algorithm: str
    display_name: str
    n: int
    runs: tuple[RunRecord, ...]
    median_time_s: float
    mean_time_s: float
    median_evaluations: float
    success_rate: float
    successes: int
    failures: int
    median_success_time_s: Optional[float]
    median_failure_time_s: Optional[float]
    representative_nodes: Optional[int]
    representative_generations: Optional[float]


@dataclass(frozen=True)
class BenchmarkReport:
    """گزارش کامل مقایسه: خلاصهٔ سه الگوریتم + لیست تخت همهٔ اجراها برای CSV."""

    n: int
    summaries: tuple[AlgorithmSummary, ...]
    runs: tuple[RunRecord, ...]

    def summary(self, algorithm: str) -> AlgorithmSummary:
        """خلاصهٔ یک الگوریتم را با شناسه‌اش پیدا کن."""
        for item in self.summaries:
            if item.algorithm == algorithm:
                return item
        raise KeyError(algorithm)


def median(values: Sequence[float]) -> float:
    """میانهٔ آماری؛ اگر تعداد زوج باشد میانگین دو مقدار وسطی."""
    if not values:
        raise ValueError("میانهٔ فهرست خالی تعریف نشده است.")
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2 == 1:
        return float(ordered[mid])
    return (float(ordered[mid - 1]) + float(ordered[mid])) / 2.0


def _mean(values: Sequence[float]) -> float:
    """میانگین حسابی."""
    return float(sum(values)) / float(len(values))


def run_backtracking_once(size: int, run_number: int) -> RunRecord:
    """یک بار generator عقب‌گرد را بدون رسم بخوان و زمانش را بگیر."""
    started = time.perf_counter()
    solution: Optional[tuple[int, ...]] = None
    checks = 0
    recursive_calls = 0
    for event in solve(size):
        if event.event_type == SOLUTION:
            solution = tuple(event.board)
        if event.event_type == FINISH:
            checks = event.stats.checks
            recursive_calls = event.stats.recursive_calls
            if solution is None and event.stats.solutions:
                solution = tuple(event.board)
    elapsed = time.perf_counter() - started
    valid = solution is not None and is_valid_solution(solution)
    return RunRecord(
        algorithm="backtracking",
        n=size,
        run_number=run_number,
        seed=None,
        success=valid,
        execution_time_s=elapsed,
        evaluations=checks,
        constraint_checks=None,
        search_nodes=recursive_calls,
        generations=None,
        best_fitness=0 if valid else None,
        solution=solution if valid else None,
        best_chromosome=solution,
    )


def run_forward_checking_once(size: int, run_number: int) -> RunRecord:
    """یک بار بررسی پیشرو را زمان‌سنجی کن؛ ساعت داخلی حل‌کننده ملاک نیست."""
    started = time.perf_counter()
    result = solve_forward_checking(size)
    elapsed = time.perf_counter() - started
    valid = result.solution is not None and is_valid_solution(result.solution)
    return RunRecord(
        algorithm="forward_checking_mrv",
        n=size,
        run_number=run_number,
        seed=None,
        success=valid,
        execution_time_s=elapsed,
        evaluations=result.candidate_evaluations,
        constraint_checks=result.constraint_checks,
        search_nodes=result.search_nodes,
        generations=None,
        best_fitness=0 if valid else None,
        solution=result.solution if valid else None,
        best_chromosome=result.solution,
    )


def run_genetic_once(
    size: int,
    run_number: int,
    seed: int,
    config: Optional[GeneticConfig] = None,
) -> RunRecord:
    """یک اجرای ژنتیک را زمان‌سنجی کن؛ شکست همان‌طور با success=False می‌ماند."""
    started = time.perf_counter()
    result = solve_genetic(size, seed, config)
    elapsed = time.perf_counter() - started
    chromosome = result.best_chromosome
    valid = result.success and is_valid_solution(chromosome) and result.best_fitness == 0
    return RunRecord(
        algorithm="genetic",
        n=size,
        run_number=run_number,
        seed=seed,
        success=valid,
        execution_time_s=elapsed,
        evaluations=result.fitness_evaluations,
        constraint_checks=None,
        search_nodes=None,
        generations=result.generations,
        best_fitness=result.best_fitness,
        solution=chromosome if valid else None,
        best_chromosome=chromosome,
    )


def _summarize(display_name: str, runs: list[RunRecord]) -> AlgorithmSummary:
    """از لیست اجراها میانه/میانگین/نرخ موفقیت و بقیه را بساز."""
    times = [run.execution_time_s for run in runs]
    evaluations = [float(run.evaluations) for run in runs]
    successes = [run for run in runs if run.success]
    failures = [run for run in runs if not run.success]
    nodes = [run.search_nodes for run in runs if run.search_nodes is not None]
    generations = [float(run.generations) for run in runs if run.generations is not None]
    return AlgorithmSummary(
        algorithm=runs[0].algorithm,
        display_name=display_name,
        n=runs[0].n,
        runs=tuple(runs),
        median_time_s=median(times),
        mean_time_s=_mean(times),
        median_evaluations=median(evaluations),
        success_rate=len(successes) / len(runs),
        successes=len(successes),
        failures=len(failures),
        median_success_time_s=median([run.execution_time_s for run in successes]) if successes else None,
        median_failure_time_s=median([run.execution_time_s for run in failures]) if failures else None,
        representative_nodes=int(median([float(node) for node in nodes])) if nodes else None,
        representative_generations=median(generations) if generations else None,
    )


def run_benchmark(
    size: int,
    *,
    deterministic_repeats: int = DETERMINISTIC_REPEATS,
    genetic_runs: int = GENETIC_RUNS,
    genetic_seed_start: int = GENETIC_SEED_START,
    genetic_config: Optional[GeneticConfig] = None,
    progress: Optional[ProgressCallback] = None,
) -> BenchmarkReport:
    """هر سه الگوریتم را روی یک N اجرا کن و گزارش نهایی را برگردان."""
    if isinstance(size, bool) or not isinstance(size, int) or not 4 <= size <= 12:
        raise ValueError("مقایسه فقط برای N از ۴ تا ۱۲ تعریف شده است.")
    if deterministic_repeats < 1 or genetic_runs < 1:
        raise ValueError("تعداد اجراها باید دست‌کم ۱ باشد.")

    total = deterministic_repeats * 2 + genetic_runs
    completed = 0

    def tick(message: str) -> None:
        nonlocal completed
        completed += 1
        if progress is not None:
            progress(completed, total, message)

    backtracking_runs: list[RunRecord] = []
    for index in range(1, deterministic_repeats + 1):
        backtracking_runs.append(run_backtracking_once(size, index))
        tick(f"عقب‌گرد، اجرای {index} از {deterministic_repeats}")

    forward_runs: list[RunRecord] = []
    for index in range(1, deterministic_repeats + 1):
        forward_runs.append(run_forward_checking_once(size, index))
        tick(f"بررسی پیشرو + MRV، اجرای {index} از {deterministic_repeats}")

    genetic_records: list[RunRecord] = []
    for index in range(1, genetic_runs + 1):
        seed = genetic_seed_start + index - 1
        genetic_records.append(run_genetic_once(size, index, seed, genetic_config))
        tick(f"الگوریتم ژنتیک، اجرای {index} از {genetic_runs}")

    summaries = (
        _summarize("عقب‌گرد", backtracking_runs),
        _summarize("بررسی پیشرو + MRV", forward_runs),
        _summarize("الگوریتم ژنتیک", genetic_records),
    )
    flat = tuple(backtracking_runs + forward_runs + genetic_records)
    return BenchmarkReport(n=size, summaries=summaries, runs=flat)


def export_csv(report: BenchmarkReport, path: PathLike) -> None:
    """همهٔ اجراها را با UTF-8 و BOM برای اکسل ذخیره کن؛ شکست‌ها هم می‌آیند."""
    destination = Path(path)
    header = [
        "algorithm",
        "n",
        "run_number",
        "seed",
        "success",
        "execution_time_seconds",
        "evaluations",
        "constraint_checks",
        "search_nodes",
        "generations",
        "best_fitness",
        "solution",
        "best_chromosome",
    ]
    with destination.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        for run in report.runs:
            writer.writerow(
                [
                    run.algorithm,
                    run.n,
                    run.run_number,
                    "" if run.seed is None else run.seed,
                    "success" if run.success else "failure",
                    f"{run.execution_time_s:.9f}",
                    run.evaluations,
                    "" if run.constraint_checks is None else run.constraint_checks,
                    "" if run.search_nodes is None else run.search_nodes,
                    "" if run.generations is None else run.generations,
                    "" if run.best_fitness is None else run.best_fitness,
                    _format_board(run.solution),
                    _format_board(run.best_chromosome),
                ]
            )


def _format_board(board: Optional[tuple[int, ...]]) -> str:
    """صفحه را برای سلول CSV به صورت عددهای جدا با فاصله بنویس."""
    if board is None:
        return ""
    return " ".join(str(column) for column in board)


def main() -> None:
    """بدون GUI، جدول متنی N=8 را چاپ کن."""
    report = run_benchmark(8)
    for summary in report.summaries:
        print(
            summary.display_name,
            f"median_ms={summary.median_time_s * 1000:.3f}",
            f"mean_ms={summary.mean_time_s * 1000:.3f}",
            f"median_evaluations={summary.median_evaluations:.1f}",
            f"success={summary.successes}/{len(summary.runs)}",
        )


if __name__ == "__main__":
    main()
