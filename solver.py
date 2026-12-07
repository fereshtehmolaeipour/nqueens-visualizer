"""عقب‌گرد (Backtracking) برای مسئلهٔ N وزیر به‌صورت CSP.

هدف این فایل
    مسئلهٔ چند وزیر را به‌عنوان یک مسئلهٔ ارضای قیود مدل می‌کند و با
    جستجوی عمق‌اول و عقب‌گرد، اولین جواب را پیدا می‌کند. خروجی یک
    generator است تا رابط کاربری بتواند هر تصمیم واقعی را یکی‌یکی نشان دهد.

مدل CSP
    متغیرها: Q0 .. Q(N-1)
        Qi یعنی ستون وزیر ردیف i.
    دامنه: {0, 1, ..., N-1}
    قیود برای هر دو ردیف i != j:
        1) Qi != Qj           (ستون مشترک ممنوع)
        2) |Qi-Qj| != |i-j|  (قطر مشترک ممنوع)
    چون در هر ردیف دقیقاً یک وزیر می‌گذاریم، تعارض ردیف اصلاً پیش نمی‌آید.
    مقدار -1 یعنی «هنوز مقدار نگرفته»؛ جزو دامنه نیست.

رویدادها
    CHECK    : این خانه در حال بررسی است
    REJECT   : قید ستون یا قطر شکسته شد
    PLACE    : وزیر گذاشته شد
    REMOVE   : وزیر برداشته شد (عقب‌گرد)
    SOLUTION : صفحه کامل و معتبر است
    FINISH   : جستجو تمام شد

نکتهٔ مهم
    جواب از قبل در کد ذخیره نشده. ترتیب همیشه از ردیف بالا و ستون چپ
    به راست است. با پیدا شدن اولین جواب، بقیهٔ درخت بررسی نمی‌شود.
"""

from __future__ import annotations

import time
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Optional

MIN_N = 4
MAX_N = 12

CHECK = "CHECK"
REJECT = "REJECT"
PLACE = "PLACE"
REMOVE = "REMOVE"
SOLUTION = "SOLUTION"
FINISH = "FINISH"

EVENT_TYPES = (CHECK, REJECT, PLACE, REMOVE, SOLUTION, FINISH)

_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def to_persian_digits(value: object) -> str:
    """رقم‌های غربی را به رقم فارسی تبدیل کن (برای متن‌های روی صفحه)."""
    return str(value).translate(_FA_DIGITS)


@dataclass(frozen=True)
class Statistics:
    """عکس لحظه‌ای از شمارنده‌های واقعی جستجو.

    checks:
        چند خانه به‌عنوان کاندید بررسی شده‌اند. روی خود رویداد CHECK،
        همان خانه‌ای که هنوز PLACE یا REJECT نشده هم شمرده می‌شود.
    rejects:
        کاندیدهایی که به‌خاطر ستون یا قطر مشترک رد شده‌اند.
    placements:
        چند بار وزیر روی صفحه نوشته شده (حتی اگر بعداً برداشته شود).
    removals:
        چند بار هنگام عقب‌گرد وزیر برداشته شده.
    recursive_calls:
        چند بار تابع جستجو صدا زده شده، از جمله فراخوانی‌ای که کامل بودن
        صفحه را تشخیص می‌دهد.
    depth:
        چند وزیر الان روی صفحه است. در جواب کامل برابر N است.
    solutions:
        چند جواب کامل پیدا شده. این حل‌کننده روی اولی می‌ایستد.
    algorithm_time_s:
        فقط زمان خود محاسبه. وقتی generator معلق است تا UI بکشد،
        آن انتظار اینجا حساب نمی‌شود.
    """

    checks: int
    rejects: int
    placements: int
    removals: int
    recursive_calls: int
    depth: int
    solutions: int
    algorithm_time_s: float


@dataclass(frozen=True)
class SolverEvent:
    """یک تصمیم واقعی از درخت عقب‌گرد.

    board یک کپی از صفحه در همان لحظه است. اگر بعداً جستجو عوض شود،
    این رویداد تغییر نمی‌کند. ردیف خالی با -1 نشان داده می‌شود.
    """

    event_type: str
    row: int
    column: int
    board: tuple[int, ...]
    explanation: str
    stats: Statistics
    conflict: Optional[tuple[int, int]] = None
    conflict_kind: Optional[str] = None


class _Counters:
    """شمارنده‌های زنده‌ای که در طول جستجو زیاد می‌شوند.

    هر رویداد یک snapshot منجمد می‌گیرد تا بعداً عددها عوض نشوند.
    """

    def __init__(self) -> None:
        self.checks = 0
        self.rejects = 0
        self.placements = 0
        self.removals = 0
        self.recursive_calls = 0
        self.depth = 0
        self.solutions = 0
        self.algorithm_time_s = 0.0

    def snapshot(self) -> Statistics:
        """نسخهٔ غیرقابل‌تغییر از شمارنده‌های فعلی را برگردان."""
        return Statistics(
            checks=self.checks,
            rejects=self.rejects,
            placements=self.placements,
            removals=self.removals,
            recursive_calls=self.recursive_calls,
            depth=self.depth,
            solutions=self.solutions,
            algorithm_time_s=self.algorithm_time_s,
        )


class _AlgorithmClock:
    """ساعت الگوریتم: وقتی رویداد به UI داده می‌شود، ساعت متوقف می‌شود."""

    def __init__(self) -> None:
        self.total = 0.0
        self._mark = time.perf_counter()

    def pause(self) -> float:
        """زمان تا الان را جمع کن و قبل از yield کردن، ساعت را نگه دار."""
        now = time.perf_counter()
        self.total += now - self._mark
        self._mark = now
        return self.total

    def resume(self) -> None:
        """بعد از اینکه UI رویداد را گرفت، دوباره ساعت را روشن کن."""
        self._mark = time.perf_counter()


def find_conflict(
    assignment: Sequence[int], row: int, column: int
) -> Optional[tuple[int, int, str]]:
    """اگر خانهٔ (row, column) با وزیری قبلی تعارض دارد، همان وزیر را برگردان.

    فقط ردیف‌های 0 تا row-1 را می‌بیند، چون فقط آن‌ها مقدار دارند.
    اگر هم ستون و هم قطر خراب باشد، اول ستون گزارش می‌شود.
    خروجی: (ردیف_دیگر، ستون_دیگر، "column" یا "diagonal")
    """
    for other_row in range(row):
        other_column = assignment[other_row]
        if other_column < 0:
            continue
        if other_column == column:
            return other_row, other_column, "column"
        if abs(other_column - column) == abs(other_row - row):
            return other_row, other_column, "diagonal"
    return None


def is_valid_solution(board: Sequence[int]) -> bool:
    """اگر همهٔ قیود N وزیر برقرار باشند True برگردان.

    اندیس = ردیف، مقدار = ستون. هر ردیف باید یک ستون معتبر داشته باشد،
    ستون‌ها یکتا باشند، و هیچ دو وزیری روی یک قطر نباشند.

    >>> is_valid_solution((1, 3, 0, 2))
    True
    >>> is_valid_solution((0, 0, 0, 0))
    False
    """
    size = len(board)
    if size == 0:
        return False
    for column in board:
        if isinstance(column, bool) or not isinstance(column, int):
            return False
        if column < 0 or column >= size:
            return False
    for row in range(size):
        for other in range(row + 1, size):
            if board[row] == board[other]:
                return False
            if abs(board[row] - board[other]) == abs(row - other):
                return False
    return True


def _require_positive_size(size: int) -> None:
    """اگر N عدد صحیح مثبت نباشد، خطا بده."""
    if isinstance(size, bool) or not isinstance(size, int) or size < 1:
        raise ValueError("N باید یک عدد صحیح مثبت باشد.")


def _check_explanation(row: int, column: int) -> str:
    """متن فارسی برای رویداد CHECK."""
    return (
        f"بررسی ردیف {to_persian_digits(row)}، ستون {to_persian_digits(column)}"
    )


def _reject_explanation(
    row: int,
    column: int,
    other_row: int,
    other_column: int,
    kind: str,
) -> str:
    """متن فارسی برای رویداد REJECT؛ دلیل ستون یا قطر را جدا می‌گوید."""
    if kind == "column":
        return (
            "رد شد: وزیر دیگری در همین ستون قرار دارد. "
            f"(Q{to_persian_digits(row)} با Q{to_persian_digits(other_row)})"
        )
    delta = abs(column - other_column)
    return (
        "رد شد: تعارض قطری شناسایی شد. "
        f"(|Δستون| = |Δردیف| = {to_persian_digits(delta)}، "
        f"Q{to_persian_digits(row)} با Q{to_persian_digits(other_row)})"
    )


def _place_explanation(row: int, column: int) -> str:
    """متن فارسی برای رویداد PLACE."""
    return (
        "موقعیت امن پیدا شد. وزیر قرار گرفت. "
        f"(Q{to_persian_digits(row)} = {to_persian_digits(column)})"
    )


def _remove_explanation(row: int, column: int) -> str:
    """متن فارسی برای رویداد REMOVE."""
    return (
        "ادامه‌ای معتبر وجود ندارد. بازگشت به ردیف قبلی. "
        f"(برداشتن Q{to_persian_digits(row)} از ستون {to_persian_digits(column)})"
    )


def solve(size: int) -> Iterator[SolverEvent]:
    """اولین جواب را با عقب‌گرد پیدا کن و هر تصمیم را یکی‌یکی yield کن.

    برای هر ردیف از بالا به پایین:
        ستون‌های 0 تا N-1 را امتحان کن.
        اگر امن بود، بگذار و برای ردیف بعدی بازگشتی برو.
        اگر آن شاخه شکست خورد، وزیر را بردار و ستون بعدی را امتحان کن.
    وقتی N وزیر بدون تعارض روی صفحه باشند، جستجو تمام است.

    این تابع همان چیزی است که زبانهٔ نمایش برای عقب‌گرد می‌خواند،
    و معیارسنج هم بدون رسم، همین generator را مصرف می‌کند.
    """
    _require_positive_size(size)

    assignment = [-1] * size
    counters = _Counters()
    clock = _AlgorithmClock()

    def emit(
        event_type: str,
        row: int,
        column: int,
        explanation: str,
        conflict: Optional[tuple[int, int]] = None,
        conflict_kind: Optional[str] = None,
    ) -> Iterator[SolverEvent]:
        """یک رویداد بساز، ساعت را نگه دار، به UI بده، بعد دوباره ادامه بده."""
        counters.depth = sum(1 for value in assignment if value >= 0)
        counters.algorithm_time_s = clock.pause()
        event = SolverEvent(
            event_type=event_type,
            row=row,
            column=column,
            board=tuple(assignment),
            explanation=explanation,
            stats=counters.snapshot(),
            conflict=conflict,
            conflict_kind=conflict_kind,
        )
        yield event
        clock.resume()

    def search(row: int) -> Iterator[SolverEvent]:
        """جستجوی بازگشتی برای ردیف فعلی تا آخر صفحه."""
        counters.recursive_calls += 1
        if row == size:
            # همهٔ ردیف‌ها پر شده‌اند؛ این همان تشخیص جواب است.
            counters.solutions += 1
            last_column = assignment[size - 1]
            yield from emit(
                SOLUTION,
                size - 1,
                last_column,
                "راه‌حل پیدا شد! همه وزیرها قیود را برآورده می‌کنند.",
            )
            return True

        for column in range(size):
            counters.checks += 1
            yield from emit(CHECK, row, column, _check_explanation(row, column))
            conflict = find_conflict(assignment, row, column)
            if conflict is not None:
                other_row, other_column, kind = conflict
                counters.rejects += 1
                yield from emit(
                    REJECT,
                    row,
                    column,
                    _reject_explanation(row, column, other_row, other_column, kind),
                    conflict=(other_row, other_column),
                    conflict_kind=kind,
                )
                continue

            assignment[row] = column
            counters.placements += 1
            yield from emit(PLACE, row, column, _place_explanation(row, column))
            if (yield from search(row + 1)):
                # جواب کامل پیدا شده؛ این وزیر را نگه دار و برگرد بالا.
                return True

            # شاخه شکست خورد؛ عقب‌گرد واقعی همین جاست.
            assignment[row] = -1
            counters.removals += 1
            yield from emit(REMOVE, row, column, _remove_explanation(row, column))
        return False

    solved = yield from search(0)
    if solved:
        closing = "جستجو پایان یافت. اولین راه‌حل نگه داشته شد."
    else:
        closing = "جستجو پایان یافت. راه‌حلی پیدا نشد."
    yield from emit(FINISH, -1, -1, closing)
