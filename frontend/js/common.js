window.CC = {
  tokenKey: "cheesecave_token",
  getToken() { try { return sessionStorage.getItem(this.tokenKey) || ""; } catch (_) { return ""; } },
  setToken(token) {
    try {
      if (token) sessionStorage.setItem(this.tokenKey, token);
      else sessionStorage.removeItem(this.tokenKey);
    } catch (_) {}
  },
  headers(extra) {
    const h = Object.assign({}, extra || {});
    const token = this.getToken();
    if (token) h["X-Cheesecave-Token"] = token;
    return h;
  },
  wireChrome() {
    const btn = document.getElementById("btn-logout");
    if (btn && !btn.dataset.bound) {
      btn.dataset.bound = "1";
      btn.onclick = async () => {
        try { await this.post("/api/logout", {}); } catch (_) {}
        this.setToken("");
        location.href = "/login";
      };
    }
  },
  async boot(title) {
    this.wireChrome();
    let me = null;
    try { me = await this.get("/api/me"); } catch (_) { me = null; }
    if (!me || !me.user) { location.href = "/login"; return; }
    const banner = document.getElementById("session-banner");
    if (banner) banner.textContent = me.user.username + " · " + me.user.role + (title ? " · " + title : "");
    if (me.user.role !== "dispatcher") {
      document.querySelectorAll("[data-write-only]").forEach((el) => {
        el.style.opacity = .5;
        el.querySelectorAll("input,button,select").forEach(i => i.disabled = true);
      });
    }
    this.renderChainHint();
  },
  renderChainHint() {
    const box = document.getElementById("triage-hint");
    if (!box) return;
    this.get("/api/gate/triage").then((data) => {
      if (!data.items || !data.items.length) {
        box.innerHTML = '<span class="chip ok">当前无阻断提示</span>';
        return;
      }
      box.innerHTML = `<p class="muted">共 ${data.count} 条</p><ul>` +
        data.items.slice(0, 12).map(i => `<li><span class="chip warn">${i.kind}</span> ${i.ref} · ${i.text}</li>`).join("") +
        "</ul>";
    }).catch((e) => { box.textContent = e.message || String(e); });
  },
  renderReadiness(el, readiness) {
    if (!el || !readiness) return;
    el.innerHTML = `<p>${readiness.summary_zh || ""}</p>` + (readiness.checks || []).map(c =>
      `<div class="chip ${c.ok ? "ok" : "warn"}">${c.title}: ${c.ok ? "可继续" : "阻断"}</div> <span class="muted">${c.detail}</span><br/>`
    ).join("");
  },
  async get(url) {
    const r = await fetch(url, { credentials: "same-origin", headers: this.headers() });
    if (r.status === 401) { this.setToken(""); location.href = "/login"; throw new Error("未登录"); }
    return r.json();
  },
  async post(url, body) {
    const r = await fetch(url, {
      method: "POST", credentials: "same-origin",
      headers: this.headers({ "Content-Type": "application/json" }),
      body: JSON.stringify(body || {})
    });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.error || ("HTTP " + r.status));
    return data;
  },
  async api(method, url, body) {
    if (method === "GET") return this.get(url);
    const data = await this.post(url, body);
    if (data.token) this.setToken(data.token);
    return data;
  },
  renderTable(el, rows, prefer) {
    if (!el) return;
    if (!rows || !rows.length) { el.innerHTML = "<p class=\"muted\">暂无数据</p>"; return; }
    const keys = prefer && prefer.length ? [...new Set([...prefer, ...Object.keys(rows[0])])] : Object.keys(rows[0]);
    el.innerHTML = "<table><thead><tr>" + keys.map(k => `<th>${k}</th>`).join("") + "</tr></thead><tbody>" +
      rows.map(r => "<tr>" + keys.map(k => `<td>${r[k] ?? ""}</td>`).join("") + "</tr>").join("") + "</tbody></table>";
  },
  // 样链徽标：链齐绿、断链/半修/缺凭证红；has_new 只决定有没有“新样”角标，不参与绿判
  sampleBadgeHtml(badge) {
    const cls = badge.chain_ok ? "ok" : "warn";
    const mark = badge.has_new_sample ? '<span class="chip ok">新样</span>' : '<span class="chip">无样</span>';
    const why = (!badge.chain_ok && badge.reasons && badge.reasons.length)
      ? ` <span class="muted">${badge.reasons.join("；")}</span>` : "";
    return `<span class="chip ${cls}">样链：${badge.chain_ok ? "链齐" : "断链"}</span> ${mark}${why}`;
  },
  renderSampleChain(el, chain) {
    if (!el || !chain) return;
    const head = `<div>${this.sampleBadgeHtml({
      chain_ok: chain.chain_ok, has_new_sample: !!chain.head_id, reasons: chain.reasons
    })}</div>`;
    const rows = (chain.samples || []).map(s =>
      `<tr><td>${s.seq}</td><td>${s.id}</td><td>${s.prev_id ?? "—"}</td><td>${s.ph}</td>` +
      `<td>${s.sealed ? '<span class="chip ok">已封只读</span>' : '<span class="chip warn">可写当前样</span>'}</td>` +
      `<td class="muted">${s.seal_reason ?? ""}</td></tr>`).join("");
    const rejects = (chain.reject_reasons || []).map(r => `<li class="muted">${r}</li>`).join("");
    const seals = (chain.seal_reasons || []).map(r => `<li class="muted">${r}</li>`).join("");
    el.innerHTML = head +
      '<table><thead><tr><th>seq</th><th>样id</th><th>前环</th><th>ph</th><th>态</th><th>封档因</th></tr></thead><tbody>' +
      rows + "</tbody></table>" +
      (seals ? `<p class="muted">封档记录：</p><ul>${seals}</ul>` : "") +
      (rejects ? `<p class="muted">采样驳回（拒因）：</p><ul>${rejects}</ul>` : "");
  },
  flash(msg, err) {
    const bar = document.getElementById("flash-bar");
    if (!bar) { alert(msg); return; }
    bar.classList.remove("hidden");
    bar.classList.toggle("err", !!err);
    bar.textContent = String(msg && msg.message ? msg.message : msg);
  }
};
CC.wireChrome();
