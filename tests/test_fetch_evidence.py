from datetime import date, datetime, timedelta
from pathlib import Path
from subprocess import TimeoutExpired
from unittest.mock import Mock

import pytest

import main
import webapi

ROW = ",".join(["1"] * 30) + "\n"
EMPTY = webapi.Page(0, 1, 1, "")


@pytest.mark.parametrize("pages", [
    [],
    [webapi.Page(2, 1, 2, ROW)],
    [webapi.Page(2, 1, 2, ROW.strip()), webapi.Page(2, 2, 2, ROW)],
    [webapi.Page(2, 1, 2, ROW), webapi.Page(2, 1, 2, ROW)],
    [webapi.Page(2, 1, 2, ROW), webapi.Page(3, 2, 2, ROW)],
    [webapi.Page(2, 1, 1, ROW)],
    [webapi.Page(1, 1, 1, "broken\n")],
    [webapi.Page(1, 1, 1, '"broken\n')],
])
def test_incomplete_pages(pages):
    assert not webapi.complete_diff(pages)


@pytest.mark.parametrize("middle", [[EMPTY], [webapi.Page(1, 1, 1, "")]])
def test_daily_requires_all_days(monkeypatch, tmp_path, middle):
    yesterday = datetime.now(main.JST).date() - timedelta(1)
    pages = [webapi.Page(2, i, 2, ROW) for i in [1, 2]]
    report = Mock()
    monkeypatch.setattr(main, "_report_fetch", report)
    monkeypatch.setattr(webapi, "diff_pages", Mock(side_effect=[pages, middle, [EMPTY]]))
    if middle != [EMPTY]:
        with pytest.raises(ValueError, match="Incomplete corporate data"):
            main.fetch_daily(None, "fake", tmp_path, yesterday - timedelta(3))
        assert webapi.diff_pages.call_count == 2
        report.assert_not_called()
        return
    paths = main.fetch_daily(None, "fake", tmp_path, yesterday - timedelta(3))
    assert len(paths) == 1
    assert Path(paths[0]).read_text() == ROW * 2
    assert not main.fetch_daily(None, "fake", tmp_path, yesterday)
    report.assert_called_once_with("diff", yesterday - timedelta(2), yesterday)


def test_full_fallback_uses_actual_csv_date(monkeypatch):
    report = Mock()
    monkeypatch.setattr(main, "_report_fetch", report)
    main._report_full("zip://all.zip/00_zenkoku_all_20260230.csv")
    main._report_full("zip://00_zenkoku_all_20261030.zip/other.csv")
    report.assert_not_called()
    monkeypatch.setenv("SYNC_MODE", "incremental")
    monkeypatch.setattr(main, "_max_source_date", lambda: None)
    monkeypatch.setattr(main, "download_full", lambda *_: "zip://all.zip/00_zenkoku_all_20261030.csv")
    monkeypatch.setattr(main, "_dbt", Mock())
    main.main()
    report.assert_called_once_with("full", date(2026, 10, 30), date(2026, 10, 30))


def test_notification_timeout_does_not_stop_build(monkeypatch):
    run = Mock(side_effect=TimeoutExpired("report", 6))
    monkeypatch.setattr(main.subprocess, "run", run)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(Path, "is_file", lambda _: True)
    main._report_fetch("diff", date(2026, 10, 1), date(2026, 10, 2))
    assert run.call_args.args[0][-5:] == ["fetched", ".", "2026-10-01", "2026-10-02", "diff"]
