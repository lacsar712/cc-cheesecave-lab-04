# -*- coding: utf-8 -*-
"""争用：同成熟批双采样只一路——并发下恰好一个成功，失败方整笔零留。"""
from __future__ import annotations

import threading

from samp_support import RIPE_NO, boot_tmp


def test_concurrent_double_sampling_single_winner(tmp_path, monkeypatch):
    db = boot_tmp(tmp_path, monkeypatch)
    from services import ripenings_svc

    # 首样已封档：此时两个并发续采请求争同一根链的下一环，必须只一路成功
    first = ripenings_svc.take_sample({"ripen_no": RIPE_NO, "ph": 6.1, "note": "首采"}, "dispatcher")
    ripenings_svc.seal_sample(first["id"], "封档后续采", "dispatcher")

    errors: list[str] = []
    winners: list[int] = []
    barrier = threading.Barrier(2)
    lock = threading.Lock()

    def worker(ph: float):
        barrier.wait()  # 尽量让两个请求在同一瞬间打进来
        try:
            item = ripenings_svc.take_sample(
                {"ripen_no": RIPE_NO, "ph": ph, "note": f"并发采{ph}"}, "dispatcher"
            )
            with lock:
                winners.append(item["id"])
        except ValueError as e:
            with lock:
                errors.append(str(e))

    t1 = threading.Thread(target=worker, args=(6.5,))
    t2 = threading.Thread(target=worker, args=(6.9,))
    t1.start(); t2.start()
    t1.join(); t2.join()

    # 只一路成功
    assert len(winners) == 1, f"双采样必须只一路，实际胜者={winners}"
    assert len(errors) == 1

    with db.connect() as conn:
        total = conn.execute(
            "SELECT COUNT(*) AS c FROM ripen_sample WHERE ripen_no=?", (RIPE_NO,)
        ).fetchone()["c"]
        open_n = conn.execute(
            "SELECT COUNT(*) AS c FROM ripen_sample WHERE ripen_no=? AND sealed=0", (RIPE_NO,)
        ).fetchone()["c"]
        takes = conn.execute(
            "SELECT COUNT(*) AS c FROM sample_ledger WHERE event='take' AND ripen_no=?",
            (RIPE_NO,),
        ).fetchone()["c"]
        rejects = conn.execute(
            "SELECT COUNT(*) AS c FROM sample_ledger WHERE event='reject' AND ripen_no=?",
            (RIPE_NO,),
        ).fetchone()["c"]

    # 正式样恰为 2（封档首样 + 唯一胜者），可写样恰为 1
    assert total == 2
    assert open_n == 1
    assert takes == 2, "落败方不得留下正式 take 凭证"
    assert rejects == 1, "落败意图只能留一条 reject 账"


def test_serial_retry_after_seal_succeeds(tmp_path, monkeypatch):
    """争用落败后，先封前次再采，应能正常续链（证明门闩不误伤合法续采）。"""
    boot_tmp(tmp_path, monkeypatch)
    from services import ripenings_svc

    first = ripenings_svc.take_sample({"ripen_no": RIPE_NO, "ph": 6.1}, "dispatcher")
    try:
        ripenings_svc.take_sample({"ripen_no": RIPE_NO, "ph": 6.5}, "dispatcher")
        raised = False
    except ValueError:
        raised = True
    assert raised

    ripenings_svc.seal_sample(first["id"], "封后续采", "dispatcher")
    second = ripenings_svc.take_sample({"ripen_no": RIPE_NO, "ph": 6.9}, "dispatcher")
    assert second["prev_id"] == first["id"]
    assert second["seq"] == 2
