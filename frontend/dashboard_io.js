/**
 * dashboard_io.js — dashboard'u JSON dosyasına dönüştürme ve JSON dosyasını doğrulayıp kaydetme gövdesine çevirme (saf fonksiyonlar, DOM yok).
 * Tarayıcıda index.html bunu app.js'ten önce klasik script olarak yükler; window.SuperBIDashboardIo üzerinden erişilir.
 * Node.js'te require() ile de yüklenebilir (tests/frontend/dashboard_io.test.js).
 *
 * Dosya biçimi: { format: "superbi-dashboard", version: 1, name, scale, page_w_mm, page_h_mm, objects: [...] }
 * Not: query_id içindeki bağlantı kimlikleri (conn_id) sunucuya özgüdür; başka bir kurulumda içe aktarılan grafikler veri çekemeyebilir. Bu bir uyarı olarak döner.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.SuperBIDashboardIo = api;
})(typeof self !== "undefined" ? self : globalThis, function () {
  const FORMAT = "superbi-dashboard";
  const VERSION = 1;
  const WIDGET_TYPES = new Set([
    "kpi", "line", "area", "column", "bar", "scatter", "pie", "donut", "funnel",
    "table", "matrix", "map", "text",
  ]);
  const MAX_OBJECTS = 500;
  const MAX_NAME = 200;

  /**
   * Dashboard nesnesini dışa aktarım biçimine çevirir. Yalnız kalıcı alanlar alınır (dashboard_id ve geçici alanlar atılır).
   * Parametre dash: dashboard nesnesi ({name, scale, page_w_mm, page_h_mm, objects}). Dönüş: JSON'a hazır nesne.
   */
  function toExportObject(dash) {
    return {
      format: FORMAT,
      version: VERSION,
      name: String(dash.name || "Dashboard"),
      scale: dash.scale || "a4l",
      page_w_mm: Number(dash.page_w_mm),
      page_h_mm: Number(dash.page_h_mm),
      objects: (dash.objects || []).map((o) => ({
        id: String(o.id),
        type: o.type,
        x: Number(o.x),
        y: Number(o.y),
        w: Number(o.w),
        h: Number(o.h),
        title: o.title || "",
        query_id: o.query_id ?? null,
        color: o.color || "#378ADD",
      })),
    };
  }

  function isFiniteNumber(v) {
    return typeof v === "number" && Number.isFinite(v);
  }

  /**
   * İçe aktarılacak JSON metnini doğrular ve kaydetme gövdesine (POST /api/dashboards) çevirir.
   * Geçersizse Error fırlatır (mesaj Türkçe). Başarılıysa { body, warnings } döner.
   * Parametre text: dosyadan okunan metin.
   */
  function parseImport(text) {
    let data;
    try {
      data = JSON.parse(text);
    } catch (e) {
      throw new Error("Dosya geçerli bir JSON değil");
    }
    if (!data || typeof data !== "object" || data.format !== FORMAT) {
      throw new Error("Bu bir SuperBI dashboard dosyası değil");
    }
    if (data.version !== VERSION) {
      throw new Error(`Desteklenmeyen dosya sürümü: ${data.version}`);
    }
    const name = typeof data.name === "string" ? data.name.trim().slice(0, MAX_NAME) : "";
    if (!name) throw new Error("Dashboard adı eksik");
    const w = data.page_w_mm, h = data.page_h_mm;
    if (!isFiniteNumber(w) || !isFiniteNumber(h) || w < 50 || h < 50 || w > 2000 || h > 2000) {
      throw new Error("Sayfa boyutu geçersiz");
    }
    if (!Array.isArray(data.objects)) throw new Error("Widget listesi eksik");
    if (data.objects.length > MAX_OBJECTS) throw new Error(`En fazla ${MAX_OBJECTS} widget içe aktarılabilir`);

    const seen = new Set();
    const objects = data.objects.map((o, i) => {
      if (!o || typeof o !== "object") throw new Error(`${i + 1}. widget geçersiz`);
      if (typeof o.id !== "string" || !o.id || o.id.length > 64) throw new Error(`${i + 1}. widget kimliği geçersiz`);
      if (seen.has(o.id)) throw new Error(`Yinelenen widget kimliği: ${o.id}`);
      seen.add(o.id);
      if (!WIDGET_TYPES.has(o.type)) throw new Error(`${i + 1}. widget türü desteklenmiyor: ${o.type}`);
      for (const k of ["x", "y", "w", "h"]) {
        if (!isFiniteNumber(o[k]) || o[k] < 0) throw new Error(`${i + 1}. widget ${k} değeri geçersiz`);
      }
      if (o.query_id !== null && o.query_id !== undefined && typeof o.query_id !== "string") {
        throw new Error(`${i + 1}. widget veri ayarı geçersiz`);
      }
      return {
        id: o.id,
        type: o.type,
        x: o.x,
        y: o.y,
        w: o.w,
        h: o.h,
        title: typeof o.title === "string" ? o.title.slice(0, 200) : "",
        query_id: o.query_id ?? null,
        color: typeof o.color === "string" && /^#[0-9a-fA-F]{6}$/.test(o.color) ? o.color : "#378ADD",
      };
    });

    const warnings = [];
    if (objects.some((o) => o.query_id)) {
      warnings.push("Veri bağlantıları bu sunucuda farklı olabilir; grafikler veri çekemezse bağlantıyı yeniden seçin.");
    }

    return {
      body: {
        name,
        scale: typeof data.scale === "string" ? data.scale : "a4l",
        page_w_mm: w,
        page_h_mm: h,
        objects,
      },
      warnings,
    };
  }

  return { toExportObject, parseImport, WIDGET_TYPES: [...WIDGET_TYPES], FORMAT, VERSION };
});
