# -*- coding: utf-8 -*-
"""采样链测试共用支撑：每个用例独立临时库，避免模块级 DB_PATH 串库。"""
from __future__ import annotations

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

RIPE_NO = "RIPE-07"  # seed.py 播种的成熟批号


def boot_tmp(tmp_path, monkeypatch):
    monkeypatch.setenv("CHEESECAVE_DATA", str(tmp_path))
    import db
    monkeypatch.setattr(db, "DATA", tmp_path)
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "cheesecave.sqlite3")
    from seed import seed_data
    seed_data()
    return db
