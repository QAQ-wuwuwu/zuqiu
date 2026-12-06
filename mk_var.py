#!/usr/bin/env python3
"""按名字生成 player.cpp 变体：python mk_var.py ace16_l2w1_..._W3_WS2_BD1100 [...]"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "player.cpp"


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    text = SRC.read_text(encoding="utf-8")
    for name in sys.argv[1:]:
        new = re.sub(r'#define BOT_NAME "[^"]*"', f'#define BOT_NAME "{name}"', text, count=1)
        if new == text:
            raise SystemExit("没找到 BOT_NAME 定义")
        out = HERE / f"{name}.cpp"
        out.write_text(new, encoding="utf-8")
        print("wrote", out.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
