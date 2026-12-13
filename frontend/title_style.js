/**
 * title_style.js — widget başlığı yazı stili (saf fonksiyonlar, DOM yok).
 * Başlık punto ve font ayarını tek yerde üretir; tüm widget türleri aynı başlık şeridini kullandığı için ayar hepsine uygulanır.
 * Ayarlar widget config'inde (query_id JSON'u içinde) saklanır: titleFontPx (px), titleFontFamily (listedeki bir değer), titleColor.
 * Eski kayıtlar: titleFontSize (10/12/16 presetleri) okunmaya devam eder; yoksa 11px.
 * Tarayıcıda index.html bunu app.js'ten önce klasik script olarak yükler; window.SuperBITitleStyle üzerinden erişilir.
 * Node.js'te require() ile de yüklenebilir (tests/frontend/title_style.test.js).
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.SuperBITitleStyle = api;
})(typeof self !== "undefined" ? self : globalThis, function () {
  const DEFAULT_PX = 11;
  const MIN_PX = 8;
  const MAX_PX = 48;

  // Seçilebilir fontlar. value boşsa uygulama varsayılanı (sistem) kullanılır; dış font yüklenmez.
  const FONTS = [
    { value: "", label: "Sistem varsayılanı", css: "" },
    { value: "Arial", label: "Arial", css: "Arial, Helvetica, sans-serif" },
    { value: "Verdana", label: "Verdana", css: "Verdana, Geneva, sans-serif" },
    { value: "Trebuchet MS", label: "Trebuchet MS", css: "'Trebuchet MS', sans-serif" },
    { value: "Georgia", label: "Georgia", css: "Georgia, serif" },
    { value: "Courier New", label: "Courier New", css: "'Courier New', monospace" },
  ];

  /** Verilen değeri MIN_PX..MAX_PX aralığında tam sayı px'e çevirir; geçersizse DEFAULT_PX. */
  function normalizePx(value) {
    const n = Math.round(Number(value));
    if (!Number.isFinite(n) || value === "" || value === null || value === undefined) return DEFAULT_PX;
    return Math.min(MAX_PX, Math.max(MIN_PX, n));
  }

  /** Kayıtlı config'ten px değerini okur: önce titleFontPx, sonra eski titleFontSize, yoksa varsayılan. */
  function pxFromConfig(cfg) {
    if (!cfg) return DEFAULT_PX;
    if (cfg.titleFontPx !== undefined && cfg.titleFontPx !== null) return normalizePx(cfg.titleFontPx);
    if (cfg.titleFontSize !== undefined && cfg.titleFontSize !== null) return normalizePx(cfg.titleFontSize);
    return DEFAULT_PX;
  }

  /** Font değerini whitelist'e göre CSS font-family ifadesine çevirir; bilinmeyen değer boş döner (varsayılan). */
  function familyCss(value) {
    const f = FONTS.find((x) => x.value === value);
    return f ? f.css : "";
  }

  /** Renk yalnızca #rrggbb biçimindeyse kullanılır; aksi halde tema rengi. */
  function colorCss(value) {
    return typeof value === "string" && /^#[0-9a-fA-F]{6}$/.test(value) ? value : "var(--text)";
  }

  /** Başlık span'ine uygulanacak inline stil metnini üretir. */
  function titleStyle(cfg) {
    const px = pxFromConfig(cfg);
    const family = familyCss(cfg && cfg.titleFontFamily);
    const parts = [`font-size:${px}px`];
    if (family) parts.push(`font-family:${family}`);
    parts.push(`color:${colorCss(cfg && cfg.titleColor)}`);
    return parts.join(";");
  }

  return { DEFAULT_PX, MIN_PX, MAX_PX, FONTS, normalizePx, pxFromConfig, familyCss, titleStyle };
});
