#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""奥弗成熟采样 · 并发双请求脚本（同成熟批双采样只一路）。

只依赖标准库，经 HTTP 打真实服务：
  python -I concurrent_sampling.py --base http://127.0.0.1:14100 \
      --user dispatcher --pass cheesecave --ripen RIPE-07

前置：该 ripen 的当前样须已封档（脚本可选 --seal-last 先封末环）。
判定：两个并发 POST 恰好一个 200、一个 400；正式样只增 1，reject 账 +1。
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import sys
import urllib.error
import urllib.request


def _req(base: str, method: str, path: str, token: str | None, body: dict | None = None):
    url = base.rstrip("/") + path
    data = json.dumps(body or {}).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("X-Cheesecave-Token", token)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:14100")
    ap.add_argument("--user", default="dispatcher")
    ap.add_argument("--password", default="cheesecave")
    ap.add_argument("--ripen", required=True)
    ap.add_argument("--seal-last", action="store_true", help="先把当前可写样封档，再并发续采")
    args = ap.parse_args()

    st, login = _req(args.base, "POST", "/api/login", None,
                     {"username": args.user, "password": args.password})
    if st != 200:
        print("登录失败", st, login)
        return 2
    token = login["token"]

    if args.seal_last:
        st, data = _req(args.base, "GET", "/api/ripenings/samples", token)
        cur = next((i for i in data.get("items", []) if i["ripen_no"] == args.ripen), None)
        if cur is None:
            print("无可封档当前样，先采样")
            return 2
        st, _ = _req(args.base, "POST", f"/api/ripenings/samples/{cur['id']}/seal",
                     token, {"reason": "并发脚本先封档"})
        print("封档", cur["id"], "->", st)

    def one(ph: float):
        return _req(args.base, "POST", "/api/ripenings/samples", token,
                    {"ripen_no": args.ripen, "ph": ph, "note": f"并发{ph}"})

    with cf.ThreadPoolExecutor(max_workers=2) as ex:
        f1 = ex.submit(one, 6.5)
        f2 = ex.submit(one, 6.9)
        r1, r2 = f1.result(), f2.result()

    print("请求A:", r1[0], r1[1].get("item", {}).get("id") or r1[1].get("error"))
    print("请求B:", r2[0], r2[1].get("item", {}).get("id") or r2[1].get("error"))

    codes = sorted([r1[0], r2[0]])
    ok = codes == [200, 400]
    print("只一路成功:", "PASS" if ok else "FAIL")

    st, chain = _req(args.base, "GET",
                     f"/api/ripenings/samples/{args.ripen}/chain", token)
    open_n = len(chain.get("open_set", []))
    print("可写当前样数量:", open_n, "(应为1)")
    st, recon = _req(args.base, "GET",
                     f"/api/ripenings/samples/{args.ripen}/reconcile", token)
    print("凭证对账:", "PASS" if recon.get("ok") else "FAIL", recon)
    return 0 if ok and open_n == 1 and recon.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
