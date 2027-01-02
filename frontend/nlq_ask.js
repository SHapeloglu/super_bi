/**
 * Türkçe soru kutusu (kural tabanlı NLQ). Tarayıcıda index.html bunu app.js'ten önce
 * klasik script olarak yükler; window.SuperBINlq üzerinden erişilir.
 *
 * Akış: soru -> POST /api/nlq/plan (plan + SQL) -> plan, mevcut POST /api/query/run ile çalışır.
 * Böylece sahiplik, önbellek ve rol kuralları Sorgu Oluşturucu ile aynıdır.
 * Anlaşılmayan soruda sunucunun açıklaması olduğu gibi gösterilir; sorgu çalıştırılmaz.
 */
(function (root, factory) {
  const api = factory();
  root.SuperBINlq = api;
  if (typeof module === "object" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : globalThis, function () {
  /**
   * Plan nesnesinden /api/query/run gövdesini üretir: _meta (izleme alanı) atılır,
   * çalıştırma önbelleğe alınmadan ve canlı modda yapılır.
   */
  function runBodyFromPlan(plan, sample) {
    const body = {};
    for (const [k, v] of Object.entries(plan || {})) {
      if (k !== "_meta") body[k] = v;
    }
    body.commit = false;
    body.mode = "memory";
    if (sample) body.sample = sample;
    return body;
  }

  /**
   * Bir sonucu (columns, rows) DOM tablosuna çevirir. Hücreler text node olarak eklenir (HTML yorumlanmaz).
   * el: DOM yardımcı fonksiyonu (tag, attrs, children) -> element.
   */
  function resultTable(el, result) {
    const table = el("table");
    table.appendChild(el("thead", {}, el("tr", {}, result.columns.map((c) => el("th", {}, c)))));
    const tbody = el("tbody");
    for (const row of result.rows) {
      tbody.appendChild(el("tr", {}, row.map((v) => el("td", {}, v === null ? "NULL" : String(v)))));
    }
    table.appendChild(tbody);
    return table;
  }

  /**
   * Soru kutusunu container içine kurar.
   * opts: { el, api, toast, getConnId(): string, isShared(connId): boolean }
   */
  function mount(container, opts) {
    const { el, api, toast, getConnId, isShared } = opts;
    const input = el("input", { type: "text", maxlength: "300", placeholder: "Örn: En çok satan 5 ürün  ·  Ürüne göre toplam satış", style: "flex:1" });
    const askBtn = el("button", { class: "btn btn-primary btn-sm" }, "Sor");
    const out = el("div", { class: "nlq-output", style: "margin-top:10px" });

    input.addEventListener("keydown", (e) => { if (e.key === "Enter") askBtn.click(); });

    askBtn.addEventListener("click", async () => {
      const question = input.value.trim();
      const connId = getConnId();
      out.innerHTML = "";
      if (!question || !connId) { toast("Bir bağlantı seçin ve soru yazın", "info"); return; }
      if (isShared(connId)) {
        toast("Paylaşılan bağlantıda doğrudan çalıştırma yok; veri setini kaydedip Veri Setleri'nden çalıştırın", "info");
        return;
      }
      askBtn.disabled = true;
      try {
        const plan = await api.nlqPlan({ conn_id: connId, question });
        if (!plan.success) {
          out.appendChild(el("pre", { class: "sql-preview" }, plan.message));
          return;
        }
        out.appendChild(el("p", { class: "muted small" }, plan.message));
        out.appendChild(el("pre", { class: "sql-preview" }, plan.sql));
        const res = await api.runQuery(runBodyFromPlan(plan.plan));
        out.appendChild(el("div", { class: "row" }, [
          el("span", { class: "badge" }, `${res.row_count} satır`),
          el("span", { class: "badge" }, `${res.exec_ms} ms`),
        ]));
        out.appendChild(resultTable(el, res));
      } catch (e) {
        out.appendChild(el("pre", { class: "sql-preview" }, e && e.message ? e.message : "Soru çalıştırılamadı"));
      } finally {
        askBtn.disabled = false;
      }
    });

    container.appendChild(el("div", { class: "card nlq-box" }, [
      el("h3", {}, "Türkçe soru sor"),
      el("div", { class: "row" }, [input, askBtn]),
      out,
    ]));
  }

  return { runBodyFromPlan, mount };
});
