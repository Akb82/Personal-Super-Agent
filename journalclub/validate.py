#!/usr/bin/env python3
"""Проверка целостности journalclub/index.csv.

Проверяет: дубликаты дат, дубликаты gmail_message_id, пропущенные дни
в диапазоне, соответствие note_path дате, число строк = ожидаемому
числу писем (--expected).
"""
import argparse, csv, os, sys
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--index", default=os.path.join(HERE, "index.csv"))
    ap.add_argument("--expected", type=int, default=225,
                    help="ожидаемое число писем из Gmail")
    ap.add_argument("--check-notes", action="store_true",
                    help="также проверить наличие файлов заметок")
    args = ap.parse_args()

    with open(args.index, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    problems = []

    dates = [r["date"] for r in rows]
    seen, dups = set(), []
    for d in dates:
        if d in seen:
            dups.append(d)
        seen.add(d)
    if dups:
        problems.append(f"дубликаты дат ({len(dups)}): {sorted(set(dups))}")

    ids = [r["gmail_message_id"] for r in rows]
    id_dups = {i for i in ids if ids.count(i) > 1}
    if id_dups:
        problems.append(f"дубликаты gmail_message_id: {sorted(id_dups)}")

    parsed = sorted(date.fromisoformat(d) for d in dates)
    first, last = parsed[0], parsed[-1]
    span = (last - first).days + 1
    have = set(parsed)
    missing = [(first + timedelta(days=i)).isoformat()
               for i in range(span)
               if (first + timedelta(days=i)) not in have]
    if missing:
        problems.append(f"пропущенные дни ({len(missing)}): {missing}")

    bad_path = [r["date"] for r in rows
                if r["note_path"] != f"journalclub/notes/{r['date']}.md"]
    if bad_path:
        problems.append(f"note_path не соответствует дате: {bad_path}")

    if len(rows) != args.expected:
        problems.append(f"строк {len(rows)}, ожидалось {args.expected}")

    if args.check_notes:
        absent = [r["note_path"] for r in rows
                  if not os.path.exists(os.path.join(HERE, "..", r["note_path"]))]
        if absent:
            problems.append(f"нет файлов заметок ({len(absent)}): {absent[:5]} ...")

    print(f"строк в index.csv : {len(rows)}")
    print(f"ожидалось писем   : {args.expected}")
    print(f"диапазон дат      : {first} .. {last} ({span} дней)")
    print(f"уникальных дат    : {len(seen)}")
    print(f"уникальных id     : {len(set(ids))}")
    print(f"пропущенных дней  : {len(missing)}")
    print(f"уникальных topics : {len(sorted({t for r in rows for t in r['topic'].split(';')}))}")
    if args.check_notes:
        print(f"файлов заметок    : {len(rows) - len(absent)} из {len(rows)}")
    print()
    if problems:
        print("ПРОВЕРКА НЕ ПРОЙДЕНА:")
        for p in problems:
            print("  -", p)
        return 1
    print("ПРОВЕРКА ПРОЙДЕНА: дубликатов нет, пропусков нет, число строк совпадает.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
