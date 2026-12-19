#!/usr/bin/env python3
"""根据子版本过滤表达式生成 GitHub Actions 的构建矩阵。

用法:
    python3 scripts/build_matrix.py <target> [filter]

输出的 matrix= / count= 行会追加到 $GITHUB_OUTPUT；失败时以非零状态退出。
"""

import json
import re
import sys
from pathlib import Path


def die(message: str) -> None:
    print(f"::error::{message}", file=sys.stderr)
    sys.exit(1)


def main() -> None:
    if len(sys.argv) < 2:
        die("usage: build_matrix.py <target> [filter]")

    target = sys.argv[1]
    spec = (sys.argv[2] if len(sys.argv) > 2 else "").strip().replace("，", ",").replace("、", ",")

    config_path = Path(__file__).resolve().parent.parent / "config" / "build-targets.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    if target not in config:
        die(f"unknown target {target!r}; available: {', '.join(config)}")

    all_entries = config[target]
    kernel = target.rsplit("-", 1)[-1]  # android15-6.6 -> 6.6

    def normalize(token: str) -> str:
        token = token.strip()
        if token.startswith(kernel + "."):  # 兼容 6.6.X / 6.6.lts / 6.6.127
            token = token[len(kernel) + 1:]
        return token

    tokens = [normalize(t) for t in re.split(r"[,\s]+", spec) if t.strip()]
    lowered = [t.lower() for t in tokens]

    if not tokens or "all" in lowered:
        if any(t != "all" for t in lowered):
            die("'all' cannot be combined with other filter tokens")
        selected = list(all_entries)
    else:
        want_lts = False
        numbers: set[str] = set()
        months: set[str] = set()
        invalid: list[str] = []
        for token in tokens:
            if token.lower() in ("lts", "x"):
                want_lts = True
            elif token.isdigit():
                numbers.add(token)
            elif re.fullmatch(r"\d{4}-\d{2}", token):
                months.add(token)
            else:
                invalid.append(token)
        if invalid:
            die(f"unknown filter token(s): {', '.join(invalid)}")
        selected = [
            entry for entry in all_entries
            if (want_lts and entry["os_patch_level"] == "lts")
            or entry["sub_level"] in numbers
            or entry["os_patch_level"] in months
        ]

    if not selected:
        die(f"filter {spec!r} matched nothing for {target}")

    for entry in selected:
        print(
            f"  {target}: {kernel}.{entry['sub_level']} ({entry['os_patch_level']})"
            + (f" revision={entry['revision']}" if entry.get("revision") else ""),
            file=sys.stderr,
        )

    print("matrix=" + json.dumps({"include": selected}, ensure_ascii=False, separators=(",", ":")))
    print("count=" + str(len(selected)))


if __name__ == "__main__":
    main()
