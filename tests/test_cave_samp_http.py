# -*- coding: utf-8 -*-
"""HTTP 端到端：采样口权限、门闩拒签、列表/详情/复核三面同链（经 http_core.handle）。"""
from __future__ import annotations

from samp_support import RIPE_NO, boot_tmp


def _login(role="dispatcher"):
    from auth import login
    return login(role, "cheesecave")


def _call(method, path, token, body=None):
    from http_core import handle
    headers = {"X-Cheesecave-Token": token} if token else {}
    return handle(method, path, body, {}, headers)


def test_sample_http_flow_and_gate(tmp_path, monkeypatch):
    boot_tmp(tmp_path, monkeypatch)
    tok = _login("dispatcher")

    # 未登录拒绝
    st, *_ = _call("POST", "/api/ripenings/samples", None, {"ripen_no": RIPE_NO, "ph": 6.1})
    assert st == 403

    # 首采
    st, b, *_ = _call("POST", "/api/ripenings/samples", tok, {"ripen_no": RIPE_NO, "ph": 6.1})
    assert st == 200
    import json
    first = json.loads(b)["item"]
    sid = first["id"]

    # 前次未封再采 -> 400，正式零增
    st2, b2, *_ = _call("POST", "/api/ripenings/samples", tok, {"ripen_no": RIPE_NO, "ph": 6.4})
    assert st2 == 400
    assert "封" in json.loads(b2)["error"]

    # 列表只见可写当前样
    st, b, *_ = _call("GET", "/api/ripenings/samples", tok)
    listed = json.loads(b)
    assert [i["id"] for i in listed["items"]] == [sid]
    assert listed["stats"]["rejected"] == 1

    # 详情含链与封档拒因位
    st, b, *_ = _call("GET", f"/api/ripenings/samples/{sid}", tok)
    assert json.loads(b)["item"]["id"] == sid
    st, b, *_ = _call("GET", f"/api/ripenings/samples/{RIPE_NO}/chain", tok)
    chain = json.loads(b)
    # 单条结构完整、凭证齐全的可写当前样本身就是健康链（封不封不影响结构判定）
    assert chain["chain_ok"] is True
    assert chain["head_id"] == sid

    # 封档后续采
    st, *_ = _call("POST", f"/api/ripenings/samples/{sid}/seal", tok, {"reason": "达标封档"})
    assert st == 200
    st, b, *_ = _call("POST", "/api/ripenings/samples", tok, {"ripen_no": RIPE_NO, "ph": 6.8})
    second = json.loads(b)["item"]
    assert second["prev_id"] == sid

    # 对账联查
    st, b, *_ = _call("GET", f"/api/ripenings/samples/{RIPE_NO}/reconcile", tok)
    recon = json.loads(b)
    assert recon["ok"] is True and recon["missing_voucher"] == []

    # 窖位门闩读同一根链
    st, b, *_ = _call("GET", f"/api/racks/sample-readiness?ripen_no={RIPE_NO}", tok)
    assert json.loads(b)["chain_ok"] is True

    # 木箱新样徽：链齐但末环未封 -> 有新样徽、不可签
    st, b, *_ = _call("GET", f"/api/crates/sample-badge?ripen_no={RIPE_NO}", tok)
    badge = json.loads(b)
    assert badge["has_new_sample"] is True and badge["chain_ok"] is True
    assert badge["can_sign"] is False
    st, b, *_ = _call("POST", "/api/crates", tok,
                      {"crate_no": "CRAT-EARLY", "ripen_no": RIPE_NO, "box_code": "BOX-E", "status": "草稿"})
    assert st == 400, "可写态签发必须被门闩拒"

    # 末环封档只读之后，签发放行
    st, *_ = _call("POST", f"/api/ripenings/samples/{second['id']}/seal", tok, {"reason": "终点封档"})
    assert st == 200
    st, b, *_ = _call("GET", f"/api/crates/sample-badge?ripen_no={RIPE_NO}", tok)
    assert json.loads(b)["can_sign"] is True
    st, b, *_ = _call("POST", "/api/crates", tok,
                      {"crate_no": "CRAT-H1", "ripen_no": RIPE_NO, "box_code": "BOX-H1", "status": "草稿"})
    assert st == 200

    # 复核附页同链
    st, b, *_ = _call("GET", f"/api/gate/snapshot?ref={RIPE_NO}", tok)
    snap = json.loads(b)
    assert snap["sample_chains"][RIPE_NO]["head_id"] == second["id"]
    assert snap["sample_chains"][RIPE_NO]["chain_ok"] is True


def test_observer_cannot_write_sample(tmp_path, monkeypatch):
    boot_tmp(tmp_path, monkeypatch)
    tok = _login("observer")
    st, *_ = _call("POST", "/api/ripenings/samples", tok, {"ripen_no": RIPE_NO, "ph": 6.1})
    assert st == 403
