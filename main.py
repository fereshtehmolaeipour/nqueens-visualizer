"""نقطهٔ شروع برنامه.

این فایل کار خاصی از الگوریتم ندارد. فقط مسیر پوشه را به sys.path
اضافه می‌کند، هشدار قدیمی Tk روی macOS را خاموش می‌کند، و پنجره را از
ui.run_app باز می‌کند.

اجرا از همین پوشه:
    python3.14 main.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("TK_SILENCE_DEPRECATION", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from ui import run_app


def main() -> None:
    """پنجرهٔ اصلی را باز کن و وارد حلقهٔ رویداد Tkinter شو."""
    run_app()


if __name__ == "__main__":
    main()
