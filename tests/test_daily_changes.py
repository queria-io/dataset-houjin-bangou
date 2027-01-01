"""日次 CSV から現行台帳と変更履歴への反映を検証する。"""

import csv
from pathlib import Path

import duckdb
from jinja2 import Environment, FileSystemLoader, StrictUndefined

ROOT = Path(__file__).resolve().parents[1]


def row(seq, number, process, date, *, name="試験法人", correct="0", hidden="0"):
    fields = [""] * 30
    fields[0:3] = [str(seq), number, process]
    fields[4] = date
    if process == "99":
        return fields  # 削除は latest も hihyoji も空
    fields[3], fields[5], fields[6] = correct, date, name
    fields[23], fields[29] = "1", hidden
    if process == "21":
        fields[18:21] = [date, "11", "0000000000009"]
    return fields


def test_incremental_changes(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    removed, closed, hidden, restored, renamed = [f"{n:013d}" for n in range(1, 6)]
    day1, day2 = "2026-11-04", "2026-11-05"
    batches = {
        "diff_20261104.csv": [
            row(1, removed, "01", day1),
            row(2, closed, "01", day1),
            row(3, hidden, "01", day1),
            row(4, restored, "21", day1),
            row(5, renamed, "01", day1),
        ],
        "diff_20261105.csv": [
            row(1, removed, "11", day2),
            row(2, removed, "99", day2),
            row(3, closed, "21", day2),
            row(4, hidden, "01", day2, correct="1", hidden="1"),
            row(5, restored, "22", day2),
            row(9, renamed, "11", day2, name="訂正前"),
            row(10, renamed, "11", day2, name="訂正後", correct="1"),
        ],
    }
    for path, rows in batches.items():
        with open(path, "w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows(rows)
    env = Environment(loader=FileSystemLoader(ROOT), undefined=StrictUndefined)
    env.globals.update(
        config=lambda **kw: "",
        var=lambda key, default: list(batches) if key == "houjin_csv_paths" else default,
        ref=lambda name: name,
        is_incremental=lambda: True,
        this="existing_records",
        read_houjin_csv=env.get_template("macros/read_houjin_csv.sql").module.read_houjin_csv,
        lg_code_with_check_digit=env.get_template(
            "macros/lg_check_digit.sql"
        ).module.lg_code_with_check_digit,
    )
    with duckdb.connect() as db:
        db.execute("create table existing_records (_record_hash varchar)")
        for model in (
            "raw/raw_houjin_bangou",
            "raw/raw_houjin_bangou_records",
            "stg/stg_houjin_bangou",
            "stg/stg_houjin_bangou_records",
            "mart/mart_legal_entity_numbers",
            "mart/mart_legal_entity_number_changes",
        ):
            sql = env.get_template(f"models/legal_entities/{model}.sql").render()
            db.execute(f"create table {Path(model).name} as {sql}")

        assert db.execute(
            "select process, is_latest from stg_houjin_bangou where legal_entity_number = ?",
            [removed],
        ).fetchall() == [("99", None)]
        assert db.execute("""
            select legal_entity_number, process, is_closed, successor_legal_entity_number,
                   name, correct
            from mart_legal_entity_numbers order by legal_entity_number
        """).fetchall() == [
            (closed, "21", True, "0000000000009", "試験法人", "0"),
            (restored, "22", False, None, "試験法人", "0"),
            (renamed, "11", False, None, "訂正後", "1"),
        ]
        assert db.execute("""
            select legal_entity_number, process, name, previous_name
            from mart_legal_entity_number_changes
            where is_latest order by legal_entity_number
        """).fetchall() == [
            (closed, "21", "試験法人", None),
            (restored, "22", "試験法人", None),
            (renamed, "11", "訂正後", "試験法人"),
        ]
        assert db.execute("""
            select count(*) from mart_legal_entity_number_changes
            where legal_entity_number in (?, ?)
        """, [removed, hidden]).fetchone() == (0,)
