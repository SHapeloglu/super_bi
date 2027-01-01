/**
 * file_upload.js — Excel/CSV yükleme sonucunu gösterim için hazırlayan saf yardımcılar (DOM yok).
 * Tarayıcıda index.html bunu app.js'ten önce klasik script olarak yükler; window.SuperBIFileUpload üzerinden erişilir.
 * Node.js'te require() ile de yüklenebilir (tests/frontend/file_upload.test.js).
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.SuperBIFileUpload = api;
})(typeof self !== "undefined" ? self : globalThis, function () {
  const TYPE_LABELS = { integer: "Tam sayı", real: "Ondalık", date: "Tarih", text: "Metin" };

  /** Sunucunun kolon tipini (integer | real | date | text) Türkçe etikete çevirir; bilinmeyen tip olduğu gibi döner. */
  function typeLabel(type) {
    return Object.prototype.hasOwnProperty.call(TYPE_LABELS, type) ? TYPE_LABELS[type] : String(type);
  }

  /** Dosya adından uzantıyı atıp veri seti için öneri adı üretir. Boşsa 'Yeni veri seti' döner. */
  function defaultDatasetName(fileName) {
    const base = String(fileName || "").replace(/\.[^.]+$/, "").trim();
    return base || "Yeni veri seti";
  }

  /** Dosya uzantısı desteklenenler arasında mı (.csv, .xlsx); büyük/küçük harf fark etmez. */
  function isAllowedFile(fileName) {
    return /\.(csv|xlsx)$/i.test(String(fileName || ""));
  }

  /**
   * Veri seti oluşturma isteğinin gövdesi. Tüm kolonlar 'dim' rolüyle seçilir; bu, arayüzün varsayılanıdır
   * (boş fields sunucuda 'görünür kolon yok' hatası verir).
   */
  function buildUploadDatasetBody(upload, name) {
    const fields = {};
    for (const c of upload.columns || []) fields[c.name] = "dim";
    return {
      name: (name || "").trim() || defaultDatasetName(upload.name),
      conn_id: upload.conn_id,
      base_table: upload.table,
      fields,
      joins: [],
      filters: [],
      group_by: [],
      order_by: [],
      schema_name: null,
      calculated_fields: [],
    };
  }

  return { typeLabel, defaultDatasetName, isAllowedFile, buildUploadDatasetBody };
});
