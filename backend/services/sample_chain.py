# -*- coding: utf-8 -*-
"""样链共享真源：列表/详情/复核三面只读这一根链，禁止各页自刷假绿。

- read_chain：正式样链（ripen_sample）+ 封档集合 + 链完整性判定；
- reconcile：样链凭证跨表双写联查（ripen_sample ↔ sample_ledger）；
- 现行（head，可写当前样）与历史（封档集合）读引用不同，显式分开。
"""
from __future__ import annotations

from typing import Any

from db import connect

TAKE = "take"
SEAL = "seal"
REJECT = "reject"
AMEND = "amend"


def _rows_for(ripen_no: str) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM ripen_sample WHERE ripen_no=? ORDER BY seq ASC, id ASC", (ripen_no,)
        ).fetchall()
    return [dict(r) for r in rows]


def _vouchers(ripen_no: str) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM sample_ledger WHERE ripen_no=? ORDER BY id ASC", (ripen_no,)
        ).fetchall()
    return [dict(r) for r in rows]


def read_chain(ripen_no: str) -> dict[str, Any]:
    """读一根成熟批的完整样链。chain_ok 为真才算链齐。"""
    samples = _rows_for(ripen_no)
    reasons: list[str] = []
    if not samples:
        reasons.append("该成熟批尚无任何采样")

    open_rows = [s for s in samples if not s["sealed"]]
    sealed_rows = [s for s in samples if s["sealed"]]
    if len(open_rows) > 1:
        reasons.append(f"存在{len(open_rows)}条可写样（新样有、前次未封），链分叉")
    head = open_rows[-1] if open_rows else (sealed_rows[-1] if sealed_rows else None)

    # 链环完整性：seq 连续、prev_id 回指正确、除首样外前序必须已封档
    prev: dict[str, Any] | None = None
    for i, s in enumerate(samples):
        if s["seq"] != i + 1:
            reasons.append(f"seq 不连续：第{i + 1}环读到 seq={s['seq']}")
        if i == 0:
            if s["prev_id"] is not None:
                reasons.append("首样 prev_id 必须为空")
        else:
            if s["prev_id"] != (prev or {}).get("id"):
                reasons.append(f"样 {s['id']} 的 prev_id 未回指前序样")
            if prev is not None and not prev["sealed"]:
                reasons.append(f"前序样 {prev['id']} 未封档即出现新样 {s['id']}")
        if s["sealed"] and not (s.get("seal_reason") or "").strip():
            reasons.append(f"封档样 {s['id']} 缺封档拒因/原因")
        prev = s

    # 凭证联查：每笔正式样至少有一张 take 凭证；封档样还要有 seal 凭证
    vouchers = _vouchers(ripen_no)
    take_ids = {v["sample_id"] for v in vouchers if v["event"] == TAKE and v["sample_id"] is not None}
    seal_ids = {v["sample_id"] for v in vouchers if v["event"] == SEAL and v["sample_id"] is not None}
    for s in samples:
        if s["id"] not in take_ids:
            reasons.append(f"样 {s['id']} 缺 take 凭证（账册双写漏笔）")
        if s["sealed"] and s["id"] not in seal_ids:
            reasons.append(f"封档样 {s['id']} 缺 seal 凭证")

    return {
        "ripen_no": ripen_no,
        "samples": samples,
        "head": head,                      # 现行引用：可写当前样（或全封后的末环）
        "head_id": head["id"] if head else None,
        "head_sealed": bool(head and head["sealed"]),  # 签发门闩：当前样必须已封档只读
        "sealed_set": sealed_rows,         # 历史引用：封档集合
        "open_set": open_rows,
        "reasons": reasons,
        "seal_reasons": [v["detail"] for v in vouchers if v["event"] == SEAL and v.get("detail")],
        "reject_reasons": [v["detail"] for v in vouchers if v["event"] == REJECT and v.get("detail")],
        "chain_ok": not reasons,
    }


def reconcile(ripen_no: str) -> dict[str, Any]:
    """样链凭证对账：正式样表与审计账册跨表联查，双向找漏笔/悬笔。"""
    samples = _rows_for(ripen_no)
    vouchers = _vouchers(ripen_no)
    take_v = [v for v in vouchers if v["event"] == TAKE]
    seal_v = [v for v in vouchers if v["event"] == SEAL]

    sample_ids = {s["id"] for s in samples}
    take_by_sample = {v["sample_id"]: v for v in take_v}
    sealed_ids = {s["id"] for s in samples if s["sealed"]}
    seal_by_sample = {v["sample_id"]: v for v in seal_v}

    missing: list[int] = []
    for s in samples:
        if s["id"] not in take_by_sample:
            missing.append(s["id"])
    for sid in sealed_ids:
        if sid not in seal_by_sample:
            missing.append(sid)

    dangling: list[int] = []
    for v in take_v + seal_v:
        if v["sample_id"] is None or v["sample_id"] not in sample_ids:
            dangling.append(v["id"])

    # 凭证号唯一性：同一 event 不得复用 voucher
    seen: set[str] = set()
    dup: list[str] = []
    for v in vouchers:
        key = f"{v['event']}:{v['voucher']}"
        if key in seen:
            dup.append(v["voucher"])
        seen.add(key)

    return {
        "ripen_no": ripen_no,
        "sample_rows": len(samples),
        "ledger_seal_rows": len(take_v) + len(seal_v),
        "missing_voucher": sorted(set(missing)),
        "dangling_voucher": dangling,
        "duplicate_voucher": sorted(set(dup)),
        "ok": not missing and not dangling and not dup and bool(samples),
    }
