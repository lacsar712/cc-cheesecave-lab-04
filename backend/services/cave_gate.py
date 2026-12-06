# -*- coding: utf-8 -*-
"""联读门闩 · 奶酪成熟窖。"""
from __future__ import annotations
from typing import Any
from db import connect
from services.sample_chain import read_chain


def _sample_chains(conn, ref: str) -> dict[str, dict[str, Any]]:
    # 复核附页：每个成熟批号读同一根封档集合，现行/历史引用由 read_chain 分开
    rows = conn.execute("SELECT DISTINCT ripen_no FROM ripen_judge ORDER BY ripen_no").fetchall()
    nos = [r["ripen_no"] for r in rows]
    if ref and ref not in nos:
        nos.append(ref)
    return {no: read_chain(no) for no in nos}


def snapshot(ref: str = "") -> dict[str, Any]:
    with connect() as conn:
        packs = {
        "milks": conn.execute("SELECT * FROM milk_tank ORDER BY id DESC LIMIT 8").fetchall(),
        "curds": conn.execute("SELECT * FROM curd_cut ORDER BY id DESC LIMIT 8").fetchall(),
        "presses": conn.execute("SELECT * FROM press_form ORDER BY id DESC LIMIT 8").fetchall(),
        "brines": conn.execute("SELECT * FROM brine_bath ORDER BY id DESC LIMIT 8").fetchall(),
        "racks": conn.execute("SELECT * FROM cave_rack ORDER BY id DESC LIMIT 8").fetchall(),
        "flips": conn.execute("SELECT * FROM flip_patrol ORDER BY id DESC LIMIT 8").fetchall(),
        "ripenings": conn.execute("SELECT * FROM ripen_judge ORDER BY id DESC LIMIT 8").fetchall(),
        "crates": conn.execute("SELECT * FROM crate_seal ORDER BY id DESC LIMIT 8").fetchall(),
        }
        sample_chains = _sample_chains(conn, ref)
    out = {k: [dict(r) for r in rows] for k, rows in packs.items()}
    checks = []
    for k, rows in out.items():
        ok = bool(rows)
        checks.append({
            "title": k,
            "ok": ok,
            "detail": ("已有记录" if ok else "尚无记录") + (f" · 引用={ref}" if ref else ""),
        })
    # 样链门闩：逐批核链，断链/半修/缺凭证一律红，红因原样透传
    for no, chain in sample_chains.items():
        checks.append({
            "title": f"sample_chain:{no}",
            "ok": chain["chain_ok"],
            "detail": "样链齐套" if chain["chain_ok"] else "样链异常：" + "；".join(chain["reasons"]),
        })
    from services.rules import rules_bundle
    return {
        "ref": ref,
        "pages": out,
        "sample_chains": sample_chains,
        "rules": rules_bundle(),
        "readiness": {
            "summary_zh": "联读齐套概览（含成熟样链封档核样）",
            "checks": checks,
        },
    }


def triage() -> dict[str, Any]:
    items = []
    snap = snapshot()
    for c in snap["readiness"]["checks"]:
        if not c["ok"]:
            items.append({"kind": "缺册", "ref": c["title"], "text": c["detail"]})
    from services.rules import all_rule_entries
    for e in all_rule_entries():
        if e.get("status") in {"草稿", "试焙", "试煮", "试凝", "试拆", "试配", "失败"}:
            items.append({"kind": "规则提示", "ref": e["slug"], "text": e["hint"]})
    return {"count": len(items), "items": items}


def board() -> dict[str, Any]:
    t = triage()
    from services.rules import rules_bundle
    return {"title": '奶酪成熟窖', "triage": t, "chain": '鲜奶收罐 → 凝乳切割 → 压榨成型 → 盐渍 → 上架入窖 → 翻转巡检 → 成熟终点 → 出窖封箱', "rules": rules_bundle()}
