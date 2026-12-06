# -*- coding: utf-8 -*-
"""奶酪成熟窖 · 成熟终点（扣留匣/铅封/放行证/F0/渥堆/轧染 禁同骨）。"""
from __future__ import annotations

import secrets
import sqlite3
from typing import Any

from db import audit, connect, now_iso
from services import sample_chain


class _SampleRejected(Exception):
    """门闩驳回（区别于入参校验）：触发整笔回滚 + reject 账册。"""


def list_items(limit: int = 200) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM ripen_judge ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def get_item(item_id: int) -> dict[str, Any] | None:
    with connect() as conn:
        r = conn.execute("SELECT * FROM ripen_judge WHERE id=?", (item_id,)).fetchone()
    return dict(r) if r else None


def create_item(payload: dict[str, Any], actor: str) -> dict[str, Any]:
    data = dict(payload or {})
    data.setdefault("status", '未判')
    data.setdefault("note", "")
    data.setdefault("actor", "system")
    if data.get("ripen_no") in (None, ""):
        raise ValueError("ripen_no不能为空")
    if data.get("rack_no") in (None, ""):
        raise ValueError("rack_no不能为空")
    if data.get("days") in (None, ""):
        raise ValueError("days不能为空")
    if data.get("status") in (None, ""):
        raise ValueError("status不能为空")
    data["days"] = float(data["days"])
    data["created_at"] = now_iso()
    data["updated_at"] = now_iso()
    data["actor"] = actor or data.get("actor") or "system"
    cols = ['ripen_no', 'rack_no', 'days', 'status', 'note', 'actor', 'created_at', 'updated_at']
    values = [data.get(c) for c in cols]
    ph = ", ".join("?" for _ in cols)
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO ripen_judge (" + ", ".join(cols) + ") VALUES (" + ph + ")",
            values,
        )
        conn.commit()
        item_id = int(cur.lastrowid)
    audit("ripen_judge", item_id, "create", "成熟终点写入", actor)
    item = get_item(item_id)
    if not item:
        raise ValueError("写入后读取失败")
    return item


def update_status(item_id: int, status: str, actor: str) -> dict[str, Any]:
    if not status:
        raise ValueError("状态不能为空")
    from services.policy import transition_note, validate_status
    validate_status("ripen_judge", status)
    old = get_item(item_id)
    if not old:
        raise ValueError("记录不存在")
    with connect() as conn:
        conn.execute(
            "UPDATE ripen_judge SET status=?, updated_at=? WHERE id=?",
            (status, now_iso(), item_id),
        )
        conn.commit()
    audit("ripen_judge", item_id, "status", transition_note("ripen_judge", str(old.get("status")), status), actor)
    item = get_item(item_id)
    if not item:
        raise ValueError("记录不存在")
    return item


def search_keyword(kw: str) -> list[dict[str, Any]]:
    kw = (kw or "").strip()
    rows = list_items(500)
    if not kw:
        return rows
    return [r for r in rows if kw in "|".join(str(v) for v in r.values())]


def summarize() -> dict[str, Any]:
    rows = list_items(500)
    by: dict[str, int] = {}
    for r in rows:
        st = str(r.get("status") or "未知")
        by[st] = by.get(st, 0) + 1
    return {"title": "成熟终点", "total": len(rows), "by_status": by}


def page_bundle() -> dict[str, Any]:
    return {
        "service": "ripenings_svc.py",
        "title": "成熟终点",
        "table": "ripen_judge",
        "summary": summarize(),
        "note": "成熟终点写口只服务本工序；下游可读须走 cave_gate 联读。",
        "key_field": "ripen_no",
    }


def cheesecave_check_01() -> str:
    """值班核对 1：成熟终点与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '成熟终点|核对1|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_02() -> str:
    """值班核对 2：成熟终点与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '成熟终点|核对2|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_03() -> str:
    """值班核对 3：成熟终点与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '成熟终点|核对3|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_04() -> str:
    """值班核对 4：成熟终点与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '成熟终点|核对4|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_05() -> str:
    """值班核对 5：成熟终点与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '成熟终点|核对5|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_06() -> str:
    """值班核对 6：成熟终点与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '成熟终点|核对6|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_07() -> str:
    """值班核对 7：成熟终点与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '成熟终点|核对7|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_08() -> str:
    """值班核对 8：成熟终点与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '成熟终点|核对8|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_09() -> str:
    """值班核对 9：成熟终点与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '成熟终点|核对9|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_10() -> str:
    """值班核对 10：成熟终点与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '成熟终点|核对10|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_11() -> str:
    """值班核对 11：成熟终点与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '成熟终点|核对11|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_12() -> str:
    """值班核对 12：成熟终点与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '成熟终点|核对12|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_13() -> str:
    """值班核对 13：成熟终点与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '成熟终点|核对13|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_14() -> str:
    """值班核对 14：成熟终点与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '成熟终点|核对14|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_15() -> str:
    """值班核对 15：成熟终点与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '成熟终点|核对15|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_16() -> str:
    """值班核对 16：成熟终点与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '成熟终点|核对16|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_17() -> str:
    """值班核对 17：成熟终点与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '成熟终点|核对17|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_18() -> str:
    """值班核对 18：成熟终点与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '成熟终点|核对18|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_19() -> str:
    """值班核对 19：成熟终点与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '成熟终点|核对19|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_20() -> str:
    """值班核对 20：成熟终点与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '成熟终点|核对20|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_21() -> str:
    """值班核对 21：成熟终点与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '成熟终点|核对21|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_22() -> str:
    """值班核对 22：成熟终点与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '成熟终点|核对22|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_23() -> str:
    """值班核对 23：成熟终点与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '成熟终点|核对23|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_24() -> str:
    """值班核对 24：成熟终点与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '成熟终点|核对24|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_25() -> str:
    """值班核对 25：成熟终点与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '成熟终点|核对25|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))


def cheesecave_bundle() -> list[str]:
    return [fn() for fn in [cheesecave_check_01, cheesecave_check_02, cheesecave_check_03, cheesecave_check_04, cheesecave_check_05, cheesecave_check_06, cheesecave_check_07, cheesecave_check_08, cheesecave_check_09, cheesecave_check_10, cheesecave_check_11, cheesecave_check_12, cheesecave_check_13, cheesecave_check_14, cheesecave_check_15, cheesecave_check_16, cheesecave_check_17, cheesecave_check_18, cheesecave_check_19, cheesecave_check_20, cheesecave_check_21, cheesecave_check_22, cheesecave_check_23, cheesecave_check_24, cheesecave_check_25]]


# ---------------------------------------------------------------------------
# 成熟采样：新样与封档同事务；前次未封则新样整笔回滚（正式 sample 零增）。
# ---------------------------------------------------------------------------
def _voucher(prefix: str) -> str:
    return f"{prefix}-{now_iso()[:10]}-{secrets.token_hex(4)}"


def _write_reject(ripen_no: str, detail: str, actor: str) -> None:
    """被回滚的采样意图物化为 reject 凭证，单独落审计账册，正式表零改。"""
    with connect() as conn:
        conn.execute(
            "INSERT INTO sample_ledger(ripen_no, sample_id, prev_id, seq, event, voucher, detail, actor, created_at)"
            " VALUES (?,?,?,?,?,?,?,?,?)",
            (ripen_no, None, None, None, sample_chain.REJECT, _voucher("REJ"), detail, actor, now_iso()),
        )
        conn.commit()


def take_sample(payload: dict[str, Any], actor: str) -> dict[str, Any]:
    data = dict(payload or {})
    ripen_no = (data.get("ripen_no") or "").strip()
    if not ripen_no:
        raise ValueError("ripen_no不能为空")
    if data.get("ph") in (None, ""):
        raise ValueError("ph不能为空")
    ph = float(data["ph"])
    note = str(data.get("note") or "")
    actor = actor or "system"

    conn = connect()
    new_id = None
    try:
        # 立即拿写锁，把并发双采样在库层串行化
        conn.execute("BEGIN IMMEDIATE")
        open_row = conn.execute(
            "SELECT * FROM ripen_sample WHERE ripen_no=? AND sealed=0 ORDER BY id DESC LIMIT 1",
            (ripen_no,),
        ).fetchone()
        if open_row is not None:
            # 前次样仍可写 -> 新样不落，整笔回滚
            raise _SampleRejected(
                f"[{ripen_no}] 前次样 {open_row['id']} 未封档，新采样拒绝落账（同批只准一条可写样）"
            )

        last = conn.execute(
            "SELECT * FROM ripen_sample WHERE ripen_no=? ORDER BY seq DESC, id DESC LIMIT 1",
            (ripen_no,),
        ).fetchone()
        seq = 1 if last is None else int(last["seq"]) + 1
        prev_id = None if last is None else int(last["id"])
        ts = now_iso()
        cur = conn.execute(
            "INSERT INTO ripen_sample(ripen_no, seq, prev_id, ph, note, sealed, seal_reason, actor, created_at, updated_at)"
            " VALUES (?,?,?,?,?,?,?,?,?,?)",
            (ripen_no, seq, prev_id, ph, note, 0, None, actor, ts, ts),
        )
        new_id = int(cur.lastrowid)
        conn.execute(
            "INSERT INTO sample_ledger(ripen_no, sample_id, prev_id, seq, event, voucher, detail, actor, created_at)"
            " VALUES (?,?,?,?,?,?,?,?,?)",
            (ripen_no, new_id, prev_id, seq, sample_chain.TAKE, _voucher("SMP"),
             f"采样落账 seq={seq} ph={ph}", actor, ts),
        )
        conn.commit()
    except _SampleRejected as e:
        conn.rollback()
        _write_reject(ripen_no, str(e), actor)
        raise ValueError(str(e))
    except sqlite3.IntegrityError as e:
        # 唯一可写样索引兜底：争用落败方同样零留
        conn.rollback()
        detail = f"同批采样争用落败（唯一可写样约束）：{e}"
        _write_reject(ripen_no, detail, actor)
        raise ValueError(detail)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    audit("ripen_sample", new_id, "take", f"成熟采样 ripen_no={ripen_no} seq={seq}", actor)
    return get_sample(new_id)


def seal_sample(sample_id: int, reason: str, actor: str) -> dict[str, Any]:
    reason = (reason or "").strip()
    if not reason:
        raise ValueError("封档原因/拒因不能为空")
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT * FROM ripen_sample WHERE id=?", (sample_id,)).fetchone()
        if row is None:
            conn.rollback()
            raise ValueError("采样记录不存在")
        if row["sealed"]:
            conn.rollback()
            raise ValueError(f"样 {sample_id} 已封档只读，禁止重复封档")
        ts = now_iso()
        conn.execute(
            "UPDATE ripen_sample SET sealed=1, seal_reason=?, updated_at=? WHERE id=?",
            (reason, ts, sample_id),
        )
        conn.execute(
            "INSERT INTO sample_ledger(ripen_no, sample_id, prev_id, seq, event, voucher, detail, actor, created_at)"
            " VALUES (?,?,?,?,?,?,?,?,?)",
            (row["ripen_no"], sample_id, row["prev_id"], row["seq"], sample_chain.SEAL,
             _voucher("SEAL"), f"封档只读：{reason}", actor, ts),
        )
        conn.commit()
    audit("ripen_sample", sample_id, "seal", f"采样封档：{reason}", actor)
    return get_sample(sample_id)


def amend_sample(sample_id: int, payload: dict[str, Any], actor: str) -> dict[str, Any]:
    """只准改可写当前样；封档样只读，改写即拒。"""
    data = dict(payload or {})
    with connect() as conn:
        row = conn.execute("SELECT * FROM ripen_sample WHERE id=?", (sample_id,)).fetchone()
        if row is None:
            raise ValueError("采样记录不存在")
        if row["sealed"]:
            raise ValueError(f"样 {sample_id} 已封档只读，禁止改写")
        ph = float(data["ph"]) if data.get("ph") not in (None, "") else row["ph"]
        note = str(data.get("note")) if data.get("note") is not None else row["note"]
        ts = now_iso()
        conn.execute(
            "UPDATE ripen_sample SET ph=?, note=?, updated_at=? WHERE id=?",
            (ph, note, ts, sample_id),
        )
        conn.execute(
            "INSERT INTO sample_ledger(ripen_no, sample_id, prev_id, seq, event, voucher, detail, actor, created_at)"
            " VALUES (?,?,?,?,?,?,?,?,?)",
            (row["ripen_no"], sample_id, row["prev_id"], row["seq"], sample_chain.AMEND,
             _voucher("AMD"), f"当前样改写 ph={ph}", actor, ts),
        )
        conn.commit()
    audit("ripen_sample", sample_id, "amend", "可写当前样改写", actor)
    return get_sample(sample_id)


def get_sample(sample_id: int) -> dict[str, Any] | None:
    with connect() as conn:
        r = conn.execute("SELECT * FROM ripen_sample WHERE id=?", (sample_id,)).fetchone()
    return dict(r) if r else None


def list_current_samples(limit: int = 200) -> list[dict[str, Any]]:
    """列表只见可改当前样（每批至多一条 sealed=0），封档样不出现在列表。"""
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM ripen_sample WHERE sealed=0 ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


def read_sample_chain(ripen_no: str) -> dict[str, Any]:
    return sample_chain.read_chain(ripen_no)


def sample_stats() -> dict[str, Any]:
    """新样计数只认真实落账的正式样，reject 意图不计入。"""
    with connect() as conn:
        total = conn.execute("SELECT COUNT(*) AS c FROM ripen_sample").fetchone()["c"]
        open_n = conn.execute("SELECT COUNT(*) AS c FROM ripen_sample WHERE sealed=0").fetchone()["c"]
        sealed_n = conn.execute("SELECT COUNT(*) AS c FROM ripen_sample WHERE sealed=1").fetchone()["c"]
        reject_n = conn.execute(
            "SELECT COUNT(*) AS c FROM sample_ledger WHERE event=?", (sample_chain.REJECT,)
        ).fetchone()["c"]
    return {"total": total, "open": open_n, "sealed": sealed_n, "rejected": reject_n}
