"""الگوریتم ژنتیک جایگشتی برای مسئلهٔ N وزیر.

هدف این فایل
    به‌جای ساختن درخت جستجو، جمعیتی از جواب‌های پیشنهادی را تکامل می‌دهد.
    هر فرد یک کروموزوم است؛ بهترین فرد هر نسل برای نمایش نگه داشته می‌شود.

کروموزوم چیست؟
    یک جایگشت از اعداد 0 تا N-1.
    اندیس = ردیف، مقدار = ستون.
    پس از قبل در هر ردیف و هر ستون دقیقاً یک وزیر هست.
    فقط تعارض قطر باقی می‌ماند.

برازندگی (Fitness)
    تعداد جفت وزیرهایی که روی یک قطرند.
    صفر یعنی جواب کامل.

اجزای تکامل
    انتخاب مسابقه‌ای (tournament)
    تقاطع ترتیبی (Order Crossover / OX) که جایگشت را حفظ می‌کند
    جهش جابه‌جایی دو ژن
    نخبه‌گرایی (elitism)
    جایگزینی نسلی

توقف
    یا برازندگی صفر، یا رسیدن به سقف نسل.
    اگر شکست بخورد، مخفیانه به عقب‌گرد برنمی‌گردد و جواب جعلی درج نمی‌کند.

دو درگاه خروجی
    solve_genetic: نتیجهٔ نهایی برای معیارسنجی
    iter_genetic: هر نسل واقعی را برای نمایش yield می‌کند

شمارنده‌ها
    generations: نسل‌های ساخته‌شده بعد از جمعیت اولیه
    fitness_evaluations: چند کروموزوم برازندگی‌شان حساب شده
"""

from __future__ import annotations

import random
import time
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class GeneticConfig:
    """تنظیمات قابل‌تغییر الگوریتم ژنتیک.

    مقدارهای پیش‌فرض همان چیزی است که در پروژه دانشگاه استفاده می‌شود.
    """

    population_size: int = 100
    max_generations: int = 2000
    mutation_probability: float = 0.20
    elitism: int = 2
    tournament_size: int = 3


@dataclass(frozen=True)
class GeneticResult:
    """نتیجهٔ یک اجرای کامل ژنتیک.

    حتی اگر شکست بخورد، بهترین کروموزوم پیدا‌شده اینجا می‌ماند.
    """

    best_chromosome: tuple[int, ...]
    best_fitness: int
    success: bool
    generations: int
    fitness_evaluations: int
    execution_time_s: float
    seed: int


@dataclass(frozen=True)
class GenerationSnapshot:
    """عکس یک نسل واقعی برای نمایش روی صفحه.

    نسل 0 همان جمعیت اولیه است. نسل‌های بعدی بعد از انتخاب و تقاطع
    و جهش ساخته می‌شوند. فقط بهترین فرد نگه داشته می‌شود، نه کل جمعیت.
    finished یعنی اجرا اینجا تمام شده (موفق یا به‌خاطر سقف نسل).
    """

    generation: int
    best_chromosome: tuple[int, ...]
    best_fitness: int
    population_size: int
    fitness_evaluations: int
    success: bool
    finished: bool
    seed: int
    algorithm_time_s: float
    event_type: str = "GENERATION"


def diagonal_conflicts(chromosome: Sequence[int]) -> int:
    """برازندگی: چند جفت وزیر روی یک قطر هستند؟

    چون کروموزوم جایگشت است، ستون تکراری نداریم.
    جفت (i, j) مهاجم است اگر |ستون_i - ستون_j| == |i - j|.
    """
    conflicts = 0
    size = len(chromosome)
    for row in range(size):
        column = chromosome[row]
        for other in range(row + 1, size):
            if abs(column - chromosome[other]) == abs(row - other):
                conflicts += 1
    return conflicts


def attacking_pairs(chromosome: Sequence[int]) -> list[tuple[int, int]]:
    """لیست جفت ردیف‌هایی که روی یک قطرند؛ برای رنگ قرمز روی صفحه."""
    pairs: list[tuple[int, int]] = []
    size = len(chromosome)
    for row in range(size):
        column = chromosome[row]
        for other in range(row + 1, size):
            if abs(column - chromosome[other]) == abs(row - other):
                pairs.append((row, other))
    return pairs


def order_crossover(
    parent_a: Sequence[int],
    parent_b: Sequence[int],
    rng: random.Random,
) -> list[int]:
    """تقاطع ترتیبی (OX): فرزند همیشه جایگشت می‌ماند.

    یک تکهٔ پیوسته از والد A کپی می‌شود. بقیهٔ خانه‌ها از والد B
    پر می‌شوند، از بعد همان تکه و با دور زدن به اول، بدون تکرار ژن.
    """
    size = len(parent_a)
    if size < 2:
        return list(parent_a)
    start, end = sorted(rng.sample(range(size), 2))
    child: list[Optional[int]] = [None] * size
    child[start : end + 1] = list(parent_a[start : end + 1])
    used = set(parent_a[start : end + 1])
    position = (end + 1) % size
    donor = list(parent_b[end + 1 :]) + list(parent_b[: end + 1])
    for gene in donor:
        if gene in used:
            continue
        child[position] = gene
        used.add(gene)
        position = (position + 1) % size
        if len(used) == size:
            break
    if any(gene is None for gene in child):
        raise RuntimeError("تقاطع ترتیبی یک جایگشت کامل نساخت.")
    return [int(gene) for gene in child]


def swap_mutation(
    chromosome: Sequence[int],
    rng: random.Random,
    probability: float,
) -> list[int]:
    """جهش: با احتمال داده‌شده دو ژن را جابه‌جا کن.

    جابه‌جایی دو مقدار در جایگشت، باز هم جایگشت است.
    اگر احتمال برقرار نشود، همان کروموزوم کپی می‌شود.
    """
    child = list(chromosome)
    if len(child) < 2 or rng.random() >= probability:
        return child
    left, right = rng.sample(range(len(child)), 2)
    child[left], child[right] = child[right], child[left]
    return child


def _require_size(size: int) -> None:
    """اگر N عدد صحیح مثبت نباشد خطا بده."""
    if isinstance(size, bool) or not isinstance(size, int) or size < 1:
        raise ValueError("N باید یک عدد صحیح مثبت باشد.")


def _validate_config(config: GeneticConfig) -> None:
    """تنظیمات ژنتیک را قبل از اجرا چک کن."""
    if config.population_size < 1:
        raise ValueError("اندازه جمعیت باید دست‌کم ۱ باشد.")
    if config.max_generations < 0:
        raise ValueError("حد نسل‌ها نمی‌تواند منفی باشد.")
    if not 0.0 <= config.mutation_probability <= 1.0:
        raise ValueError("احتمال جهش باید بین ۰ و ۱ باشد.")
    if config.elitism < 0:
        raise ValueError("نخبه‌گرایی نمی‌تواند منفی باشد.")
    if config.tournament_size < 1:
        raise ValueError("اندازه تورنمنت باید دست‌کم ۱ باشد.")


def _as_permutation(chromosome: Sequence[int], size: int) -> list[int]:
    """اگر ورودی جایگشت معتبر نباشد خطا بده؛ وگرنه لیستش را برگردان."""
    genes = [int(gene) for gene in chromosome]
    if sorted(genes) != list(range(size)):
        raise ValueError("کروموزوم باید یک جایگشت از ۰ تا N-1 باشد.")
    return genes


def _effective_elitism(config: GeneticConfig) -> int:
    """چند نخبه کپی شوند، طوری که حداقل یک جا برای فرزند جدید بماند."""
    if config.population_size <= 1:
        return 0
    return min(config.elitism, config.population_size - 1)


def solve_genetic(
    size: int,
    seed: int,
    config: Optional[GeneticConfig] = None,
    initial_population: Optional[Sequence[Sequence[int]]] = None,
) -> GeneticResult:
    """نسخهٔ بدون نمایش برای معیارسنجی؛ فقط نتیجهٔ نهایی را برگردان."""
    runner = _evolve(size, seed, config, initial_population, visual=False)
    try:
        next(runner)
    except StopIteration as stop:
        result = stop.value
        if isinstance(result, GeneticResult):
            return result
        raise RuntimeError("الگوریتم ژنتیک نتیجه‌ای برنگرداند.") from stop
    raise RuntimeError("اجرای بدون نمایش نباید نسلی برگرداند.")


def iter_genetic(
    size: int,
    seed: int,
    config: Optional[GeneticConfig] = None,
    initial_population: Optional[Sequence[Sequence[int]]] = None,
) -> Iterator[GenerationSnapshot]:
    """نسخهٔ نمایشی: هر نسل واقعی را یکی‌یکی بده."""
    yield from _evolve(size, seed, config, initial_population, visual=True)


def _evolve(
    size: int,
    seed: int,
    config: Optional[GeneticConfig],
    initial_population: Optional[Sequence[Sequence[int]]],
    visual: bool,
) -> Iterator[GenerationSnapshot]:
    """هستهٔ مشترک تکامل جمعیتی.

    visual=False فقط نتیجه می‌سازد.
    visual=True بعد از هر نسل یک GenerationSnapshot می‌دهد.
    دانهٔ تصادفی فقط از random.Random(seed) می‌آید تا اجرا تکرارپذیر باشد.
    """
    _require_size(size)
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("دانه تصادفی باید عدد صحیح باشد.")
    chosen = config if config is not None else GeneticConfig()
    _validate_config(chosen)
    rng = random.Random(seed)
    started = time.perf_counter()
    evaluations = 0
    clock_total = 0.0
    clock_mark = started

    def algorithm_time() -> float:
        nonlocal clock_total, clock_mark
        now = time.perf_counter()
        clock_total += now - clock_mark
        clock_mark = now
        return clock_total

    def resume_clock() -> None:
        nonlocal clock_mark
        clock_mark = time.perf_counter()

    if initial_population is None:
        population = []
        for _ in range(chosen.population_size):
            chromosome = list(range(size))
            rng.shuffle(chromosome)
            population.append(chromosome)
    else:
        if len(initial_population) != chosen.population_size:
            raise ValueError("جمعیت اولیه باید هم‌اندازه population_size باشد.")
        population = [_as_permutation(chromosome, size) for chromosome in initial_population]

    def evaluate(chromosome: Sequence[int]) -> int:
        nonlocal evaluations
        evaluations += 1
        return diagonal_conflicts(chromosome)

    fitnesses = [evaluate(chromosome) for chromosome in population]
    best_index = min(range(len(population)), key=lambda index: (fitnesses[index], index))
    best_chromosome = list(population[best_index])
    best_fitness = fitnesses[best_index]

    def finish(generations: int, success: bool) -> GeneticResult:
        return GeneticResult(
            best_chromosome=tuple(best_chromosome),
            best_fitness=best_fitness,
            success=success,
            generations=generations,
            fitness_evaluations=evaluations,
            execution_time_s=time.perf_counter() - started,
            seed=seed,
        )

    def publish(generation: int, success: bool, finished: bool) -> Iterator[GenerationSnapshot]:
        if not visual:
            return
            yield
        elapsed = algorithm_time()
        yield GenerationSnapshot(
            generation=generation,
            best_chromosome=tuple(best_chromosome),
            best_fitness=best_fitness,
            population_size=chosen.population_size,
            fitness_evaluations=evaluations,
            success=success,
            finished=finished,
            seed=seed,
            algorithm_time_s=elapsed,
        )
        resume_clock()

    if best_fitness == 0 or chosen.max_generations == 0:
        if visual:
            yield from publish(0, best_fitness == 0, True)
        return finish(0, best_fitness == 0)
    if visual:
        yield from publish(0, False, False)

    elite_count = _effective_elitism(chosen)
    tournament = min(chosen.tournament_size, chosen.population_size)

    for generation in range(1, chosen.max_generations + 1):
        ranked = sorted(range(len(population)), key=lambda index: (fitnesses[index], index))
        next_population = [list(population[index]) for index in ranked[:elite_count]]
        next_fitness = [fitnesses[index] for index in ranked[:elite_count]]
        found = False
        while len(next_population) < chosen.population_size:
            first = _tournament(population, fitnesses, rng, tournament)
            second = _tournament(population, fitnesses, rng, tournament)
            child = order_crossover(first, second, rng)
            child = swap_mutation(child, rng, chosen.mutation_probability)
            fitness = evaluate(child)
            next_population.append(child)
            next_fitness.append(fitness)
            if fitness < best_fitness:
                best_fitness = fitness
                best_chromosome = list(child)
            if fitness == 0:
                found = True
                break
        population = next_population
        fitnesses = next_fitness
        success = found or best_fitness == 0
        if visual:
            yield from publish(
                generation,
                success,
                success or generation == chosen.max_generations,
            )
        if success:
            return finish(generation, True)
    return finish(chosen.max_generations, False)


def _tournament(
    population: Sequence[Sequence[int]],
    fitnesses: Sequence[int],
    rng: random.Random,
    tournament_size: int,
) -> list[int]:
    """انتخاب مسابقه‌ای: چند نفر تصادفی بگیر؛ کم‌تعارض‌ترین برنده است."""
    contestants = rng.sample(range(len(population)), tournament_size)
    winner = min(contestants, key=lambda index: (fitnesses[index], index))
    return list(population[winner])
