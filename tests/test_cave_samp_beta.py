# -*- coding: utf-8 -*-
"""乙：假绿防线——racks/crates/gate 必须读真实封档集合，半修（只插新样不封前次）不得刷绿。

手工造“半修”脏态（绕过正式写口，直连库）：
  - 前次样仍可写，新样照样插行（新样有、前次仍可写）；
  - 凭证账册漏写。
此时 ripenings_svc / racks_svc / cave_gate 三处的链判必须全部亮红，
crates 页可以“有新样徽”但链态不得为绿。禁止单点救齐三红。
"""
from __future__ import annotations

import pytest

from samp_support import RIPE_NO, boot_tmp


def _healthy_chain(ripenings_svc):
    first = ripenings_svc.take_sample({"ripen_no": RIPE_NO, "ph": 6.1, "note": "首采"}, "dispatcher")
    ripenings_svc.seal_sample(first["id"], "达标封档", "dispatcher")
    second = ripenings_svc.take_sample({"ripen_no": RIPE_NO, "ph": 6.8, "note": "二采"}, "dispatcher")
    return first, second


def _fabricate_half_fix(db):
    """模拟半修：拆掉唯一可写样门闩，插新样却不封前次，且漏凭证。"""
    with db.connect() as conn:
        # 只删那道部分唯一索引（约束自动索引不可删，也不该碰）
        conn.execute("DROP INDEX IF EXISTS idx_ripen_sample_open")
        prev = conn.execute(
            "SELECT * FROM ripen_sample WHERE ripen_no=? ORDER BY id DESC LIMIT 1", (RIPE_NO,)
        ).fetchone()
        # 前次样保持 sealed=0（未封），再硬插一条新样
        conn.execute(
            "INSERT INTO ripen_sample(ripen_no, seq, prev_id, ph, note, sealed, seal_reason, "
            "actor, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (RIPE_NO, prev["seq"] + 1, prev["id"], 7.7, "半修硬插新样", 0, None,
             "intruder", prev["created_at"], prev["updated_at"]),
        )
        # 故意不写 sample_ledger：凭证缺失
        conn.commit()


def test_half_fix_keeps_all_three_reads_red(tmp_path, monkeypatch):
    db = boot_tmp(tmp_path, monkeypatch)
    from services import ripenings_svc, racks_svc, crates_svc, cave_gate

    first = ripenings_svc.take_sample({"ripen_no": RIPE_NO, "ph": 6.1}, "dispatcher")
    _fabricate_half_fix(db)

    # 1) ripenings_svc 链判：双可写样 -> 红
    chain = ripenings_svc.read_sample_chain(RIPE_NO)
    assert chain["chain_ok"] is False
    assert chain["reasons"], "必须给出红因，不能静默"
    open_rows = [s for s in chain["samples"] if s["sealed"] == 0]
    assert len(open_rows) == 2, "半修态：新样有、前次仍可写"

    # 2) racks_svc 窖位上架读样链：不得把可改前次刷成链齐假绿
    ready = racks_svc.sample_readiness(RIPE_NO)
    assert ready["chain_ok"] is False
    assert ready["reasons"]

    # 3) cave_gate 复核附页：同链同红
    snap = cave_gate.snapshot(RIPE_NO)
    gate_chain = snap["sample_chains"][RIPE_NO]
    assert gate_chain["chain_ok"] is False
    assert gate_chain["reasons"]

    # 4) crates 木箱签发：可见新样徽，但链态必须仍红，且正式签发被门闩拒
    badge = crates_svc.sample_badge(RIPE_NO)
    assert badge["has_new_sample"] is True
    assert badge["chain_ok"] is False
    with pytest.raises(ValueError):
        crates_svc.create_item(
            {"crate_no": "CRAT-X1", "ripen_no": RIPE_NO, "box_code": "BOX-X1", "status": "草稿"},
            "dispatcher",
        )


def test_missing_voucher_is_red_not_green(tmp_path, monkeypatch):
    db = boot_tmp(tmp_path, monkeypatch)
    from services import ripenings_svc, sample_chain, racks_svc

    _healthy_chain(ripenings_svc)
    # 删掉一条凭证：样行还在、账册缺笔 -> 对账必须红
    with db.connect() as conn:
        conn.execute("DELETE FROM sample_ledger WHERE event IN ('take','seal') LIMIT 1")
        conn.commit()

    recon = sample_chain.reconcile(RIPE_NO)
    assert recon["ok"] is False
    assert recon["missing_voucher"], "缺凭证必须被跨表联查抓出"
    assert racks_svc.sample_readiness(RIPE_NO)["chain_ok"] is False


def test_healthy_chain_is_green_everywhere(tmp_path, monkeypatch):
    boot_tmp(tmp_path, monkeypatch)
    from services import ripenings_svc, racks_svc, crates_svc, cave_gate

    first, second = _healthy_chain(ripenings_svc)

    assert ripenings_svc.read_sample_chain(RIPE_NO)["chain_ok"] is True
    assert racks_svc.sample_readiness(RIPE_NO)["chain_ok"] is True
    badge = crates_svc.sample_badge(RIPE_NO)
    # 链结构齐、有新样，但末环仍可写 -> 新样徽在、尚不可签发
    assert badge["chain_ok"] is True and badge["has_new_sample"] is True
    assert badge["can_sign"] is False and badge["head_sealed"] is False
    with pytest.raises(ValueError):
        crates_svc.create_item(
            {"crate_no": "CRAT-WRITE", "ripen_no": RIPE_NO, "box_code": "BOX-W", "status": "草稿"},
            "dispatcher",
        )

    # 末环封档只读之后，木箱签发才放行
    ripenings_svc.seal_sample(second["id"], "终点封档", "dispatcher")
    assert crates_svc.sample_badge(RIPE_NO)["can_sign"] is True
    item = crates_svc.create_item(
        {"crate_no": "CRAT-OK1", "ripen_no": RIPE_NO, "box_code": "BOX-OK1", "status": "草稿"},
        "dispatcher",
    )
    assert item["crate_no"] == "CRAT-OK1"
    # 复核附页链仍齐
    snap = cave_gate.snapshot(RIPE_NO)
    assert snap["sample_chains"][RIPE_NO]["chain_ok"] is True


def test_no_sample_at_all_is_red_for_downstream(tmp_path, monkeypatch):
    boot_tmp(tmp_path, monkeypatch)
    from services import racks_svc, crates_svc, cave_gate

    assert racks_svc.sample_readiness(RIPE_NO)["chain_ok"] is False
    snap = cave_gate.snapshot(RIPE_NO)
    assert snap["sample_chains"][RIPE_NO]["chain_ok"] is False
    assert crates_svc.sample_badge(RIPE_NO)["has_new_sample"] is False
