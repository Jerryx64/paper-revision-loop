"""Local feedback queue. No network, Git, or publication operations."""

import argparse
import json
import re
import sqlite3
import sys
import unicodedata
from contextlib import closing
from pathlib import Path


SKILL = Path(__file__).resolve().parents[1]
APP_ID = 0x50524C31  # PRL1
BATCH_SIZE = 3


class Invalid(ValueError):
    """Safe to display without revealing arguments, paths or raw exceptions."""


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Invalid("参数不完整或不受支持，请查看 --help。")


def arguments(argv):
    parser = Parser(allow_abbrev=False, add_help=False)
    parser.add_argument("--ledger", required=True)
    commands = parser.add_subparsers(dest="action", required=True)
    add = commands.add_parser("add", allow_abbrev=False, add_help=False)
    for field in ("key", "source", "lesson", "test"):
        add.add_argument("--" + field, required=True)
    add.add_argument("--baseline", action="store_true")
    commands.add_parser("status", allow_abbrev=False, add_help=False).add_argument(
        "--all", action="store_true"
    )
    commands.add_parser("batch", add_help=False)
    close = commands.add_parser("close", allow_abbrev=False, add_help=False)
    close.add_argument("--keys", required=True, nargs=BATCH_SIZE)
    close.add_argument("--commit", required=True)
    return parser.parse_args(argv)


def ledger_path(value):
    raw = Path(value).expanduser()
    if (not value.strip() or value == ":memory:" or value.lower().startswith("file:")
            or str(raw).startswith(("//", "\\\\"))):
        raise Invalid("请指定技能目录外的本地台账文件。")
    path = raw.resolve()
    if raw.absolute().is_relative_to(SKILL) or path.is_relative_to(SKILL):
        raise Invalid("台账必须保存在技能目录之外。")
    if path.exists() and (not path.is_file() or path.stat().st_nlink > 1):
        raise Invalid("台账须为独立的普通文件。")
    return path


def init_db(db):
    app_id = db.execute("PRAGMA application_id").fetchone()[0]
    if app_id == APP_ID:
        return
    if app_id or db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
        raise Invalid("文件已有其他用途，未写入。")
    db.execute(f"PRAGMA application_id = {APP_ID}")
    db.execute("""CREATE TABLE rules (
        id INTEGER PRIMARY KEY, key TEXT UNIQUE NOT NULL, source TEXT NOT NULL,
        lesson TEXT NOT NULL, test TEXT NOT NULL, state TEXT NOT NULL, sha TEXT
    )""")
    db.execute("""CREATE TABLE mentions (
        rule INTEGER NOT NULL REFERENCES rules(id), alias TEXT NOT NULL,
        normalized TEXT NOT NULL, source TEXT NOT NULL,
        UNIQUE(rule, alias, normalized, source)
    )""")


def register(db, args):
    source, lesson, test = (s.strip() for s in (args.source, args.lesson, args.test))
    if not re.fullmatch("[a-z]+(-[a-z]+)*", args.key):
        raise Invalid("键仅允许小写英文字母，单词间用单个连字符。")
    normalized = unicodedata.normalize("NFKC", lesson).casefold()
    normalized = " ".join(normalized.split()).rstrip("。.!?").strip()
    if not (source and normalized and test):
        raise Invalid("来源、规则和验收方法均须有内容。")
    matches = db.execute(
        "SELECT DISTINCT rule FROM mentions WHERE alias=? OR normalized=?",
        (args.key, normalized),
    ).fetchall()
    if len(matches) > 1:
        raise Invalid("键和规则文本分别指向两条记录，请人工确认。")
    if matches:
        rule_id = matches[0][0]
    else:
        state = "baseline" if args.baseline else "pending"
        rule_id = db.execute(
            "INSERT INTO rules(key,source,lesson,test,state) VALUES (?,?,?,?,?)",
            (args.key, source, lesson, test, state),
        ).lastrowid
    db.execute("INSERT OR IGNORE INTO mentions VALUES (?,?,?,?)",
               (rule_id, args.key, normalized, source))
    key, state = db.execute("SELECT key,state FROM rules WHERE id=?", (rule_id,)).fetchone()
    added = not matches
    return dict(key=key, state=state, added=added,
                counted=added and state == "pending", duplicate=not added)


def records(db, *, all_rules=False):
    query = "SELECT id,key,source,lesson,test,state,sha FROM rules "
    query += "ORDER BY id" if all_rules else f"WHERE state='pending' ORDER BY id LIMIT {BATCH_SIZE}"
    result = []
    for rule_id, key, source, lesson, test, state, sha in db.execute(query):
        mentions = db.execute(
            "SELECT source,alias FROM mentions WHERE rule=? ORDER BY rowid", (rule_id,)
        ).fetchall()
        result.append(dict(key=key, source=source, lesson=lesson, test=test, state=state,
                           commit=sha, sources=list(dict.fromkeys(s for s, _ in mentions)),
                           aliases=list(dict.fromkeys(k for _, k in mentions if k != key))))
    return result


def pending(db):
    return db.execute("SELECT COUNT(*) FROM rules WHERE state='pending'").fetchone()[0]


def run(args, result):
    path = ledger_path(args.ledger)
    write = args.action in ("add", "close")
    if args.action == "add":
        path.parent.mkdir(parents=True, exist_ok=True)
    elif not path.exists():
        if args.action == "close":
            raise Invalid("台账不存在，无法关闭批次。")
        return
    mode = {"add": "rwc", "close": "rw"}.get(args.action, "ro")
    with closing(sqlite3.connect(path.as_uri() + "?mode=" + mode, uri=True, timeout=10)) as db:
        with db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            if args.action == "add":
                init_db(db)
            elif db.execute("PRAGMA application_id").fetchone()[0] != APP_ID:
                raise Invalid("无法识别台账格式。")
            result["pending"] = pending(db)
            if args.action == "add":
                result.update(register(db, args))
            elif args.action == "status" and args.all:
                result["records"] = records(db, all_rules=True)
            elif args.action == "batch" and result["pending"] >= BATCH_SIZE:
                result["records"] = records(db)
            elif args.action == "close":
                if args.keys != [item["key"] for item in records(db)]:
                    raise Invalid("仅可按顺序关闭最早的完整三条，请重新执行 batch。")
                if not re.fullmatch("[a-fA-F0-9]{40}", args.commit) or args.commit == "0" * 40:
                    raise Invalid("请提供已核验的完整 40 位十六进制提交号。")
                sha = args.commit.lower()
                db.executemany("UPDATE rules SET state='closed',sha=? WHERE key=?",
                               [(sha, key) for key in args.keys])
                result.update(closed=args.keys, commit=sha)
            count = pending(db)
        result["pending"] = count


def main(argv):
    result = dict(ok=True, pending=0, records=[])
    try:
        if "--help" in argv or "-h" in argv:
            result["usage"] = [
                "--ledger FILE add --key KEY --source SOURCE --lesson LESSON --test TEST [--baseline]",
                "--ledger FILE status [--all]",
                "--ledger FILE batch",
                "--ledger FILE close --keys A B C --commit SHA",
            ]
        else:
            run(arguments(argv), result)
    except Invalid as error:
        result = dict(ok=False, pending=result["pending"], records=[], error=str(error))
    except (OSError, sqlite3.Error, RuntimeError, ValueError):
        result = dict(ok=False, pending=result["pending"], records=[],
                      error="无法读写台账，请检查路径、文件格式、权限或占用情况。")
    result["ready"] = result["pending"] >= BATCH_SIZE
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["ok"] else 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main(sys.argv[1:]))
