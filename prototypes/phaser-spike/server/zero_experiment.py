"""Create an independent experiment save from a V2 world database.

The copy uses the SQLite backup API and never touches the source. Stop the game
server first: it holds the database with an exclusive lock.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import time
from pathlib import Path


def _backup(source, target, mode):
    src = sqlite3.connect(source.as_uri() + mode, uri=bool(mode), timeout=5)
    try:
        dst = sqlite3.connect(target)
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()


def copy_save(source, target):
    source = Path(source).resolve(strict=True)
    target = Path(target).resolve()
    if target.exists():
        raise SystemExit("目标存档已存在，拒绝覆盖：" + str(target))
    if source == target:
        raise SystemExit("源与目标不能相同")
    target.parent.mkdir(parents=True, exist_ok=True)
    recovered = False
    try:
        try:
            _backup(source, target, "?mode=ro")
        except sqlite3.Error:
            # A killed server can leave a hot journal that a read-only handle
            # cannot roll back. Retry once, then allow recovery on the source.
            target.unlink(missing_ok=True)
            time.sleep(1.0)
            try:
                _backup(source, target, "?mode=ro")
            except sqlite3.Error:
                target.unlink(missing_ok=True)
                _backup(source, target, "")
                recovered = True
    except sqlite3.Error as error:
        target.unlink(missing_ok=True)
        raise SystemExit(
            "无法复制（游戏服务可能仍在运行，请先停止）：%s" % error) from error
    check = sqlite3.connect(target.as_uri() + "?mode=ro", uri=True)
    try:
        if check.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise SystemExit("复制后的完整性检查失败")
        row = check.execute("SELECT body FROM world WHERE id=1").fetchone()
        if not row:
            raise SystemExit("复制的存档没有世界状态")
        world = json.loads(row[0])
        history = check.execute("SELECT COUNT(*) FROM history").fetchone()[0]
    finally:
        check.close()
    return {
        "source": str(source),
        "target": str(target),
        "rev": world.get("rev"),
        "time": world.get("time"),
        "map": world.get("map"),
        "history_rows": history,
        "source_recovered": recovered,
        "objects": sum(len(m.get("items", {})) for m in world.get("maps", {}).values()),
    }


def main():
    parser = argparse.ArgumentParser(description="复制一份独立的 V2 实验存档")
    parser.add_argument("--source", required=True)
    parser.add_argument("--target", required=True)
    args = parser.parse_args()
    print(json.dumps(copy_save(args.source, args.target), ensure_ascii=False))


if __name__ == "__main__":
    main()
