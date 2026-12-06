/* 奶酪成熟窖 · 上架入窖 */
(function () {
  const api = "/api/racks";
  const title = "上架入窖";
  async function refresh() {
    const rows = await CC.get(api);
    CC.renderTable(document.getElementById("data-table"), rows.items || [], ["id", "status", "note"]);
    const sum = await CC.get(api + "/summary");
    document.getElementById("summary-box").textContent = JSON.stringify(sum, null, 2);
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
    document.getElementById("btn-cross").onclick = async () => {
      try {
        const ref = document.getElementById("cross-ref").value.trim();
        const out = await CC.get("/api/gate/snapshot?ref=" + encodeURIComponent(ref));
        document.getElementById("cross-out").textContent = JSON.stringify(out, null, 2);
        CC.renderReadiness(document.getElementById("readiness-box"), out.readiness);
      } catch (ex) { CC.flash(ex, true); }
    };
    document.getElementById("btn-samp").onclick = async () => {
      try {
        const ref = document.getElementById("samp-ref").value.trim();
        if (!ref) throw new Error("先填 ripen_no");
        const ready = await CC.get("/api/racks/sample-readiness?ripen_no=" + encodeURIComponent(ref));
        const box = document.getElementById("samp-box");
        box.innerHTML = CC.sampleBadgeHtml({
          chain_ok: ready.chain_ok, has_new_sample: ready.head_id != null, reasons: ready.reasons
        }) + ` <span class="muted">样数=${ready.sample_count} head=${ready.head_id ?? "无"}</span>`;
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
