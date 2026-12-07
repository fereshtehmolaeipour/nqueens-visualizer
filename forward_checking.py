"""بررسی پیشرو (Forward Checking) به‌همراه هیوریستیک MRV برای N وزیر.

هدف این فایل
    همان مسئلهٔ CSP چند وزیر را حل می‌کند، ولی هوشمندتر از عقب‌گرد ساده:
    1) MRV می‌گوید «بعدی کدام ردیف را مقدار بدهیم؟»
    2) Forward Checking بعد از هر انتساب می‌گوید «دامنهٔ ردیف‌های آینده
       چه خانه‌هایی را دیگر نباید امتحان کنند؟»

تفاوت با عقب‌گرد معمولی
    عقب‌گرد همیشه ردیف‌ها را از بالا به پایین می‌رود.
    اینجا ترتیب ردیف‌ها ثابت نیست؛ هر بار ردیفی انتخاب می‌شود که کمترین
    مقدار مجاز را در دامنه‌اش دارد. اگر دو ردیف هم‌اندازه باشند، اندیس
    کوچک‌تر برنده است.

بررسی پیشرو یعنی چه؟
    وقتی وزیری می‌گذاری، ستون و قطرهای ممنوع را از دامنهٔ ردیف‌های
    هنوز خالی حذف می‌کنی. اگر دامنه‌ای خالی شود، همان لحظه عقب‌گرد
    می‌کنی؛ لازم نیست آن شاخه را تا ته امتحان کنی.

دو درگاه خروجی
    solve_forward_checking(size):
        برای معیارسنجی؛ فقط نتیجه و شمارنده‌ها را برمی‌گرداند.
    iter_forward_checking(size):
        همان جستجو را رویدادبه‌رویداد برای نمایش yield می‌کند.

تعریف شمارنده‌ها
    candidate_evaluations / attempted_assignments:
        هر ستونی که از دامنهٔ ردیف انتخاب‌شده برداشته و امتحان شود.
    constraint_checks:
        هر مقایسهٔ جداگانهٔ ستون یا قطر (هم با وزیرهای قبلی، هم هنگام
        هرس دامنهٔ آینده). اگر ستون خراب باشد، قطر همان مقدار دوباره
        سنجیده نمی‌شود.
    search_nodes:
        هر فراخوانی که هنوز ردیف خالی دارد و MRV را اجرا می‌کند.
    backtracks:
        هر انتسابی که برداشته شود.
    recursive_calls:
        هر ورود به رویهٔ جستجو، حتی تشخیص کامل بودن انتساب.
"""

from __future__ import annotations

import time
from collections.abc import Collection, Iterator, Sequence
from dataclasses import dataclass
from typing import Optional

from solver import to_persian_digits as _fa


@dataclass(frozen=True)
class ForwardCheckingResult:
    """نتیجهٔ یک اجرای کامل بررسی پیشرو برای معیارسنجی.

    solution: صفحهٔ نهایی یا None
    success: آیا جواب معتبر پیدا شد
    بقیه فیلدها همان شمارنده‌های مستند در بالای فایل هستند.
    """

    solution: Optional[tuple[int, ...]]
    success: bool
    candidate_evaluations: int
    constraint_checks: int
    search_nodes: int
    backtracks: int
    recursive_calls: int
    execution_time_s: float


SELECT_VARIABLE = "SELECT_VARIABLE"
CHECK = "CHECK"
ASSIGN = "ASSIGN"
DOMAIN_PRUNE = "DOMAIN_PRUNE"
DOMAIN_WIPEOUT = "DOMAIN_WIPEOUT"
BACKTRACK = "BACKTRACK"
SOLUTION = "SOLUTION"
FINISH = "FINISH"

FC_EVENT_TYPES = (
    SELECT_VARIABLE,
    CHECK,
    ASSIGN,
    DOMAIN_PRUNE,
    DOMAIN_WIPEOUT,
    BACKTRACK,
    SOLUTION,
    FINISH,
)


@dataclass(frozen=True)
class ForwardCheckingStats:
    """عکس لحظه‌ای شمارنده‌ها برای یک رویداد نمایش."""

    attempted_assignments: int
    constraint_checks: int
    domain_prunings: int
    mrv_selections: int
    backtracks: int
    search_nodes: int
    recursive_calls: int
    algorithm_time_s: float


@dataclass(frozen=True)
class ForwardCheckingEvent:
    """یک تصمیم واقعی جستجو برای نمایش روی صفحه.

    board و domains هر دو snapshot هستند؛ تغییر بعدی جستجو آن‌ها را عوض
    نمی‌کند. pruned خانه‌هایی است که همین الان از دامنه حذف شده‌اند.
    """

    event_type: str
    row: int
    column: int
    board: tuple[int, ...]
    domains: tuple[frozenset[int], ...]
    pruned: tuple[tuple[int, int, str], ...]
    explanation: str
    stats: ForwardCheckingStats
    conflict: Optional[tuple[int, int]] = None
    conflict_kind: Optional[str] = None
    wiped_row: Optional[int] = None


class _Clock:
    """ساعت الگوریتم؛ هنگام yield به UI متوقف می‌شود."""

    def __init__(self) -> None:
        self.total = 0.0
        self._mark = time.perf_counter()

    def pause(self) -> float:
        now = time.perf_counter()
        self.total += now - self._mark
        self._mark = now
        return self.total

    def resume(self) -> None:
        self._mark = time.perf_counter()


def select_mrv_row(
    domains: Sequence[Collection[int]],
    assignment: Sequence[int],
) -> Optional[int]:
    """هیوریستیک MRV: ردیف مقدارنگرفته با کوچک‌ترین دامنه را برگردان.

    از اندیس کوچک به بزرگ می‌گردیم. فقط وقتی اندازهٔ دامنه «سخت کوچک‌تر»
    باشد ردیف عوض می‌شود. پس در تساوی، ردیف با اندیس کمتر می‌ماند.
    اگر همهٔ ردیف‌ها پر باشند None برمی‌گردد.
    """
    chosen: Optional[int] = None
    best_size: Optional[int] = None
    for row, column in enumerate(assignment):
        if column >= 0:
            continue
        size = len(domains[row])
        if best_size is None or size < best_size:
            chosen = row
            best_size = size
    return chosen


def propagate_conflicts(
    domains: Sequence[Collection[int]],
    row: int,
    column: int,
    assignment: Sequence[int],
) -> tuple[list[set[int]], int, bool]:
    """قلب Forward Checking: از دامنه‌های آینده مقدارهای متعارض را حذف کن.

    ورودی را عوض نمی‌کند؛ یک کپی می‌سازد. ردیف‌های پرشده و خود ردیف
    فعلی دست‌نخورده می‌مانند. خروجی:
        1) دامنه‌های جدید
        2) تعداد مقایسه‌های ستون/قطر
        3) آیا دامنه‌ای خالی شد (wipeout)
    با اولین دامنهٔ خالی متوقف می‌شود.
    """
    updated = [set(values) for values in domains]
    checks = 0
    wiped = False
    for other, values in enumerate(updated):
        if other == row or assignment[other] >= 0:
            continue
        doomed: list[int] = []
        for value in values:
            checks += 1
            if value == column:
                doomed.append(value)
                continue
            checks += 1
            if abs(value - column) == abs(other - row):
                doomed.append(value)
        for value in doomed:
            values.discard(value)
        if not values:
            wiped = True
            break
    return updated, checks, wiped


def _require_size(size: int) -> None:
    if isinstance(size, bool) or not isinstance(size, int) or size < 1:
        raise ValueError("N باید یک عدد صحیح مثبت باشد.")


def _consistent(
    assignment: Sequence[int], row: int, column: int
) -> tuple[bool, int, Optional[tuple[int, str]]]:
    """ببین این کاندید با وزیرهای از قبل گذاشته‌شده سازگار است یا نه.

    خروجی: (سازگار؟، تعداد بررسی قید، دلیل تعارض یا None)
    اگر ستون خراب باشد قطر همان مقدار دوباره شمرده نمی‌شود.
    """
    checks = 0
    for other, other_column in enumerate(assignment):
        if other == row or other_column < 0:
            continue
        checks += 1
        if other_column == column:
            return False, checks, (other, "column")
        checks += 1
        if abs(other_column - column) == abs(other - row):
            return False, checks, (other, "diagonal")
    return True, checks, None


def _frozen_domains(domains: Sequence[Collection[int]]) -> tuple[frozenset[int], ...]:
    """دامنه‌ها را برای ذخیره داخل رویداد، غیرقابل‌تغییر کن."""
    return tuple(frozenset(values) for values in domains)


def _pruned_cells(
    before: Sequence[Collection[int]],
    after: Sequence[Collection[int]],
    queen_row: int,
    queen_column: int,
) -> tuple[tuple[int, int, str], ...]:
    """لیست خانه‌هایی که در این هرس از دامنه حذف شده‌اند را بساز."""
    removed: list[tuple[int, int, str]] = []
    for row, (old, new) in enumerate(zip(before, after)):
        if row == queen_row:
            continue
        for value in sorted(set(old) - set(new)):
            reason = "column" if value == queen_column else "diagonal"
            removed.append((row, value, reason))
    return tuple(removed)


def _empty_row(
    domains: Sequence[Collection[int]], assignment: Sequence[int], placed_row: int
) -> int:
    """اولین ردیف مقدارنگرفته که دامنه‌اش خالی شده را پیدا کن."""
    for row, values in enumerate(domains):
        if row == placed_row or assignment[row] >= 0:
            continue
        if len(values) == 0:
            return row
    return placed_row


def solve_forward_checking(size: int) -> ForwardCheckingResult:
    """نسخهٔ بدون نمایش: فقط نتیجه را برای معیارسنجی برگردان."""
    runner = _search(size, visual=False)
    try:
        next(runner)
    except StopIteration as stop:
        result = stop.value
        if isinstance(result, ForwardCheckingResult):
            return result
        raise RuntimeError("جستجوی بررسی پیشرو نتیجه‌ای برنگرداند.") from stop
    raise RuntimeError("جستجوی بدون نمایش نباید رویدادی تولید کند.")


def iter_forward_checking(size: int) -> Iterator[ForwardCheckingEvent]:
    """نسخهٔ نمایشی: همان الگوریتم را رویدادبه‌رویداد بده."""
    yield from _search(size, visual=True)


def _search(size: int, visual: bool) -> Iterator[ForwardCheckingEvent]:
    """هستهٔ مشترک جستجوی MRV + Forward Checking.

    visual=False:
        رویدادی ساخته نمی‌شود؛ نتیجه از StopIteration.value برمی‌گردد.
        معیارسنج همین حالت را می‌خواهد.
    visual=True:
        هر تصمیم واقعی yield می‌شود و ساعت الگوریتم بین رویدادها می‌ایستد.
    """
    _require_size(size)
    started = time.perf_counter()
    assignment = [-1] * size
    domains: list[set[int]] = [set(range(size)) for _ in range(size)]
    counters = {
        "candidate_evaluations": 0,
        "constraint_checks": 0,
        "search_nodes": 0,
        "backtracks": 0,
        "recursive_calls": 0,
        "domain_prunings": 0,
        "mrv_selections": 0,
    }
    clock = _Clock()

    def stats() -> ForwardCheckingStats:
        return ForwardCheckingStats(
            attempted_assignments=counters["candidate_evaluations"],
            constraint_checks=counters["constraint_checks"],
            domain_prunings=counters["domain_prunings"],
            mrv_selections=counters["mrv_selections"],
            backtracks=counters["backtracks"],
            search_nodes=counters["search_nodes"],
            recursive_calls=counters["recursive_calls"],
            algorithm_time_s=clock.total,
        )

    def emit(
        event_type: str,
        row: int,
        column: int,
        explanation: str,
        pruned: tuple[tuple[int, int, str], ...] = (),
        conflict: Optional[tuple[int, int]] = None,
        conflict_kind: Optional[str] = None,
        wiped_row: Optional[int] = None,
    ) -> Iterator[ForwardCheckingEvent]:
        clock.pause()
        yield ForwardCheckingEvent(
            event_type=event_type,
            row=row,
            column=column,
            board=tuple(assignment),
            domains=_frozen_domains(domains),
            pruned=pruned,
            explanation=explanation,
            stats=stats(),
            conflict=conflict,
            conflict_kind=conflict_kind,
            wiped_row=wiped_row,
        )
        clock.resume()

    def search() -> Iterator[bool]:
        counters["recursive_calls"] += 1
        row = select_mrv_row(domains, assignment)
        if row is None:
            return True
        counters["search_nodes"] += 1
        counters["mrv_selections"] += 1
        if visual:
            yield from emit(
                SELECT_VARIABLE,
                row,
                -1,
                (
                    f"MRV ردیف {_fa(row)} را انتخاب کرد؛ "
                    f"{_fa(len(domains[row]))} مقدار مجاز مانده است. "
                    "اگر چند ردیف برابر باشند، اندیس کوچک‌تر برداشته می‌شود."
                ),
            )
        for column in sorted(domains[row]):
            counters["candidate_evaluations"] += 1
            compatible, used_checks, conflict = _consistent(assignment, row, column)
            counters["constraint_checks"] += used_checks
            if visual:
                if conflict is None:
                    reason = "با وزیرهای قبلی سازگار است."
                    conflict_cell = None
                    kind = None
                elif conflict[1] == "column":
                    reason = f"رد شد، چون ردیف {_fa(conflict[0])} همین ستون را دارد."
                    conflict_cell = (conflict[0], assignment[conflict[0]])
                    kind = "column"
                else:
                    reason = f"رد شد، چون با وزیر ردیف {_fa(conflict[0])} روی یک قطر است."
                    conflict_cell = (conflict[0], assignment[conflict[0]])
                    kind = "diagonal"
                yield from emit(
                    CHECK,
                    row,
                    column,
                    f"بررسی ردیف {_fa(row)} ستون {_fa(column)}: {reason}",
                    conflict=conflict_cell,
                    conflict_kind=kind,
                )
            if not compatible:
                continue
            assignment[row] = column
            if visual:
                yield from emit(
                    ASSIGN,
                    row,
                    column,
                    f"وزیر در ردیف {_fa(row)} و ستون {_fa(column)} قرار گرفت.",
                )
            saved = [set(values) for values in domains]
            updated, propagated, wiped = propagate_conflicts(
                domains, row, column, assignment
            )
            counters["constraint_checks"] += propagated
            pruned = _pruned_cells(saved, updated, row, column) if visual else ()
            if visual and pruned:
                counters["domain_prunings"] += len(pruned)
                domains[:] = updated
                sample_row, sample_column, sample_reason = pruned[0]
                reason_text = "ستون مشترک" if sample_reason == "column" else "قطر مشترک"
                yield from emit(
                    DOMAIN_PRUNE,
                    row,
                    column,
                    (
                        f"بررسی پیشرو {_fa(len(pruned))} مقدار را از دامنه‌های آینده حذف کرد. "
                        f"نمونه: ردیف {_fa(sample_row)} ستون {_fa(sample_column)} "
                        f"به‌خاطر {reason_text} با ردیف {_fa(row)}."
                    ),
                    pruned=pruned,
                )
            if wiped:
                if not visual:
                    domains[:] = updated
                empty = _empty_row(domains if visual else updated, assignment, row)
                if visual:
                    yield from emit(
                        DOMAIN_WIPEOUT,
                        row,
                        column,
                        (
                            f"دامنهٔ ردیف {_fa(empty)} خالی شد. "
                            "هیچ ستون مجازی برای این ردیف نماند، پس باید برگشت."
                        ),
                        wiped_row=empty,
                    )
                domains[:] = saved
                assignment[row] = -1
                counters["backtracks"] += 1
                if visual:
                    yield from emit(
                        BACKTRACK,
                        row,
                        column,
                        (
                            f"انتساب ردیف {_fa(row)} برداشته شد "
                            "و دامنه‌های قبلی بازیابی شدند."
                        ),
                    )
                continue
            domains[:] = updated
            if (yield from search()):
                return True
            domains[:] = saved
            assignment[row] = -1
            counters["backtracks"] += 1
            if visual:
                yield from emit(
                    BACKTRACK,
                    row,
                    column,
                    (
                        f"شاخهٔ ردیف {_fa(row)} به جواب نرسید. "
                        "انتساب برداشته شد و دامنه‌ها بازیابی شدند."
                    ),
                )
        return False

    solved = yield from search()
    if visual and solved:
        last_row = size - 1
        while last_row >= 0 and assignment[last_row] < 0:
            last_row -= 1
        last_column = assignment[last_row] if last_row >= 0 else -1
        yield from emit(
            SOLUTION,
            last_row,
            last_column,
            "راه‌حل پیدا شد. هیچ دو وزیری ستون یا قطر مشترک ندارند.",
        )
    if visual:
        closing = (
            "جستجو پایان یافت. اولین راه‌حل نگه داشته شد."
            if solved
            else "جستجو پایان یافت. راه‌حلی پیدا نشد."
        )
        yield from emit(FINISH, -1, -1, closing)
    elapsed = time.perf_counter() - started
    return ForwardCheckingResult(
        solution=tuple(assignment) if solved else None,
        success=solved,
        candidate_evaluations=counters["candidate_evaluations"],
        constraint_checks=counters["constraint_checks"],
        search_nodes=counters["search_nodes"],
        backtracks=counters["backtracks"],
        recursive_calls=counters["recursive_calls"],
        execution_time_s=elapsed,
    )
