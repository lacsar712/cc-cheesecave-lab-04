# -*- coding: utf-8 -*-
"""甲：缺封前整笔回滚新样——新样与封档必须同事务，前次未封则新样正式零增。

红线（禁止新样有、前次仍可写）：
  1. 前次样未封档时再采样 -> 拒，ripen_sample 正式零增；
  2. 拒因只进审计账册（sample_ledger），正式 sample/封档零改；
  3. 列表只见可改当前样，详情能读到封档拒因，复核（gate）读同一根样链；
  4. 已封档样只读，再次改写必须被拒。
"""
from __future__ import annotations

import pytest

from samp_support import RIPE_NO, boot_tmp


def _take(ripenings_svc, **over):
    payload = {"ripen_no": RIPE_NO, "ph": 6.1, "note": "首采"}
    payload.update(over)
    return ripenings_svc.take_sample(payload, "dispatcher")


def test_unsealed_previous_blocks_new_sample_and_rolls_back(tmp_path, monkeypatch):
    db = boot_tmp(tmp_path, monkeypatch)
    from services import ripenings_svc

    first = _take(ripenings_svc)
    assert first["sealed"] == 0, "首采应为可写当前样"

    with db.connect() as conn:
        before = conn.execute("SELECT COUNT(*) AS c FROM ripen_sample").fetchone()["c"]
        ledger_before = conn.execute("SELECT COUNT(*) AS c FROM sample_ledger").fetchone()["c"]

    # 前次样仍可写（未封）-> 第二采必须拒，而不是插一行新样
    with pytest.raises(ValueError) as ei:
        _take(ripenings_svc, ph=6.4, note="二采")
    assert "未封" in str(ei.value) or "封档" in str(ei.value)

    with db.connect() as conn:
        after = conn.execute("SELECT COUNT(*) AS c FROM ripen_sample").fetchone()["c"]
        ledger_after = conn.execute("SELECT COUNT(*) AS c FROM sample_ledger").fetchone()["c"]
        open_n = conn.execute(
            "SELECT COUNT(*) AS c FROM ripen_sample WHERE ripen_no=? AND sealed=0", (RIPE_NO,)
        ).fetchone()["c"]
        head = conn.execute(
            "SELECT * FROM ripen_sample WHERE ripen_no=? ORDER BY id DESC LIMIT 1", (RIPE_NO,)
        ).fetchone()

    # 正式 sample 零增、前次可写态仍开
    assert after == before
    assert open_n == 1, "前次样必须保持唯一可写态"
    assert dict(head)["ph"] == pytest.approx(6.1), "前次样数据不得被新采样意图改写"

    # 拒因只进审计账册：正式表零改、账册多一条 reject
    assert ledger_after == ledger_before + 1
    with db.connect() as conn:
        rej = conn.execute(
            "SELECT * FROM sample_ledger WHERE event='reject' ORDER BY id DESC LIMIT 1"
        ).fetchone()
    rej = dict(rej)
    assert rej["ripen_no"] == RIPE_NO
    assert RIPE_NO in rej["detail"] and ("封" in rej["detail"])
    assert rej["sample_id"] is None, "被回滚的采样意图不得占用正式 sample id"


def test_seal_then_take_is_one_chain_and_voucher_reconciles(tmp_path, monkeypatch):
    db = boot_tmp(tmp_path, monkeypatch)
    from services import ripenings_svc, sample_chain

    first = _take(ripenings_svc)
    sealed = ripenings_svc.seal_sample(first["id"], "酸度达标封档", "dispatcher")
    assert sealed["sealed"] == 1
    assert sealed["seal_reason"]

    # 前次已封 -> 新样允许落，且与前次同链（prev_id 回指、seq 递增）
    second = _take(ripenings_svc, ph=6.8, note="二采")
    assert second["seq"] == first["seq"] + 1
    assert second["prev_id"] == first["id"]
    assert second["sealed"] == 0

    chain = sample_chain.read_chain(RIPE_NO)
    assert [s["id"] for s in chain["samples"]] == [first["id"], second["id"]]
    assert chain["head_id"] == second["id"]
    assert chain["chain_ok"] is True
    assert chain["seal_reasons"], "封档拒因/原因必须能在样链详情读到"

    # 列表只见可改当前样（封档样不出现在列表）
    listed = ripenings_svc.list_current_samples()
    ids = [r["id"] for r in listed if r["ripen_no"] == RIPE_NO]
    assert ids == [second["id"]]

    # 样链凭证对账：跨表双写联查，sample 与 ledger 必须笔笔对得上
    recon = sample_chain.reconcile(RIPE_NO)
    assert recon["sample_rows"] == 2
    assert recon["ledger_seal_rows"] >= 2  # 每笔正式样意图都有凭证
    assert recon["missing_voucher"] == []
    assert recon["dangling_voucher"] == []
    assert recon["ok"] is True


def test_sealed_sample_is_readonly(tmp_path, monkeypatch):
    boot_tmp(tmp_path, monkeypatch)
    from services import ripenings_svc

    first = _take(ripenings_svc)
    ripenings_svc.seal_sample(first["id"], "封档", "dispatcher")
    with pytest.raises(ValueError) as ei:
        ripenings_svc.amend_sample(first["id"], {"ph": 9.9, "note": "篡改封档样"}, "dispatcher")
    assert "封档" in str(ei.value) or "只读" in str(ei.value)

    got = ripenings_svc.get_sample(first["id"])
    assert got["ph"] == pytest.approx(6.1), "封档样被改写即破只读"


def test_three_faces_share_one_chain(tmp_path, monkeypatch):
    db = boot_tmp(tmp_path, monkeypatch)
    from services import ripenings_svc, sample_chain, cave_gate

    first = _take(ripenings_svc)
    ripenings_svc.seal_sample(first["id"], "封档", "dispatcher")
    second = _take(ripenings_svc, ph=7.0)

    # 列表 / 详情 / 复核三面同链：同一个 head、同一组 seq
    listed = [r for r in ripenings_svc.list_current_samples() if r["ripen_no"] == RIPE_NO]
    assert len(listed) == 1 and listed[0]["id"] == second["id"]
    detail = ripenings_svc.get_sample(second["id"])
    assert detail["prev_id"] == first["id"]

    snap = cave_gate.snapshot(RIPE_NO)
    gate_chain = snap["sample_chains"][RIPE_NO]
    assert gate_chain["head_id"] == second["id"]
    assert [s["seq"] for s in gate_chain["samples"]] == [s["seq"] for s in sample_chain.read_chain(RIPE_NO)["samples"]]
