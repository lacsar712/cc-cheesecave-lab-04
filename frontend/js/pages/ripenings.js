/* 奶酪成熟窖 · 成熟终点（含成熟采样样链门闩） */
(function () {
  const api = "/api/ripenings";
  const sapi = "/api/ripenings/samples";
  const title = "成熟终点";

  async function refresh() {
    const rows = await CC.get(api);
    CC.renderTable(document.getElementById("data-table"), rows.items || [], ["id", "status", "note"]);
    const sum = await CC.get(api + "/summary");
    document.getElementById("summary-box").textContent = JSON.stringify(sum, null, 2);
    await refreshSamples();
  }

  async function refreshSamples() {
    // 列表只见可改当前样（后端已过滤封档样）
    const data = await CC.get(sapi);
    CC.renderTable(
      document.getElementById("sample-table"),
      data.items || [],
      ["id", "ripen_no", "seq", "ph", "sealed", "note"]
    );
  }

  function bind() {
    CC.wireChrome();
    document.getElementById("btn-refresh").onclick = () => refresh().catch((e) => CC.flash(e, true));

    document.getElementById("action-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const fd = new FormData(e.target);
        const body = {};
        fd.forEach((v, k) => { body[k] = v; });
        await CC.post(api, body);
        CC.flash(title + "已写入", false);
        e.target.reset();
        await refresh();
      } catch (ex) { CC.flash(ex, true); }
    };

    // 采样：前次未封后端会整笔回滚并返回拒因
    document.getElementById("sample-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const fd = new FormData(e.target);
        const body = {};
        fd.forEach((v, k) => { body[k] = v; });
        await CC.post(sapi, body);
        CC.flash("采样已落账（前次已封才会落）", false);
        e.target.reset();
        await refreshSamples();
      } catch (ex) { CC.flash(ex, true); }
    };

    // 封档：把当前可写样封成只读，必须给封档原因
    document.getElementById("seal-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const fd = new FormData(e.target);
        const id = fd.get("sample_id");
        const reason = fd.get("reason");
        await CC.post(`${sapi}/${id}/seal`, { reason });
        CC.flash("样已封档只读", false);
        e.target.reset();
        await refreshSamples();
      } catch (ex) { CC.flash(ex, true); }
    };

    // 样链详情：封档集合 + 封档拒因 + 驳回拒因，三面同链
    document.getElementById("btn-chain").onclick = async () => {
      try {
        const ref = document.getElementById("chain-ref").value.trim();
        if (!ref) throw new Error("先填 ripen_no");
        const chain = await CC.get(`${sapi}/${encodeURIComponent(ref)}/chain`);
        CC.renderSampleChain(document.getElementById("chain-box"), chain);
      } catch (ex) { CC.flash(ex, true); }
    };

    document.getElementById("btn-cross").onclick = async () => {
      try {
        const ref = document.getElementById("cross-ref").value.trim();
        const out = await CC.get("/api/gate/snapshot?ref=" + encodeURIComponent(ref));
        document.getElementById("cross-out").textContent = JSON.stringify(out, null, 2);
        CC.renderReadiness(document.getElementById("readiness-box"), out.readiness);
      } catch (ex) { CC.flash(ex, true); }
    };
  }

  function start() {
    bind();
    setTimeout(async () => {
      try { await CC.boot(title); await refresh(); }
      catch (e) { CC.flash(e, true); }
    }, 50);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
