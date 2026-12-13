/**
 * cell_format.js — tablo hücresi metni biçimlendirme (saf fonksiyonlar, DOM yok).
 * Dashboard tablosunda uzun ISO tarih-saat değerleri ("2026-12-13T21:00:01.595382+00:00") sütunu taşırıyordu;
 * bu dosya onları kısa biçime ("2026-12-13 21:00:01") çevirir. Saat dilimi DÖNÜŞTÜRÜLMEZ: değer veritabanında ne ise o gösterilir.
 * Tarayıcıda index.html bunu app.js'ten önce klasik script olarak yükler; window.SuperBICellFormat üzerinden erişilir.
 * Node.js'te require() ile de yüklenebilir (tests/frontend/cell_format.test.js).
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.SuperBICellFormat = api;
})(typeof self !== "undefined" ? self : globalThis, function () {
  // Tarih-saat; saniyeden sonraki kesir ve saat dilimi (Z, +03:00, +0300) isteğe bağlıdır.
  // Saat 00-23, dakika ve saniye 00-59 aralığında. Tarih kısmı yalnız biçimi denetler (takvim geçerliliği değil).
  const ISO_DT = /^(\d{4})-(\d{2})-(\d{2})[T ]([01]\d|2[0-3]):([0-5]\d):([0-5]\d)(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?$/;

  /** ISO tarih-saat metnini kısaltır. Eşleşmezse (tarih tek başına, sayı, serbest metin) null döner. */
  function shortIsoDateTime(v) {
    if (typeof v !== "string") return null;
    const m = ISO_DT.exec(v.trim());
    if (!m) return null;
    return `${m[1]}-${m[2]}-${m[3]} ${m[4]}:${m[5]}:${m[6]}`;
  }

  /** Tablo hücresindeki değerin metni: null/undefined → boş, ISO tarih-saat → kısa biçim, diğerleri String(v). */
  function formatCell(v) {
    if (v === null || v === undefined) return "";
    const short = shortIsoDateTime(v);
    return short !== null ? short : String(v);
  }

  return { shortIsoDateTime, formatCell };
});
