/**
 * widget_query.js — widget toplamları için sorgu gövdesi üretme ve yanıtı okuma (saf fonksiyonlar, DOM yok).
 * Amaç: toplamayı sunucuda (GROUP BY + SUM/AVG/COUNT/MIN/MAX) yaptırmak. Böylece sonuç tüm tablo üzerinden hesaplanır, en fazla 500 satırlık örnek üzerinden değil.
 * Tarayıcıda index.html bunu app.js'ten önce klasik script olarak yükler; window.SuperBIWidgetQuery üzerinden erişilir.
 * Node.js'te require() ile de yüklenebilir (tests/frontend/widget_query.test.js).
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.SuperBIWidgetQuery = api;
})(typeof self !== "undefined" ? self : globalThis, function () {
  // Widget'ın 'agg' değeri -> sunucu toplama fonksiyonu. Listede olmayan değerler (örn. 'none') sunucuda toplanmaz.
  const AGG_FORMULA = { sum: "SUM", avg: "AVG", count: "COUNT", min: "MIN", max: "MAX" };
  // Etiket başına en fazla kaç grup alınır. Bunun üstündeki gruplar gösterilmez (bkz. belge).
  const MAX_GROUPS = 1000;

  /** Bu 'agg' değeri sunucuda toplanabilir mi? */
  function isServerAgg(agg) {
    return Object.prototype.hasOwnProperty.call(AGG_FORMULA, agg);
  }

  /**
   * Etiket başına toplama sorgusunun gövdesini üretir. base: resolveQueryBase çıktısı (conn_id, base_table, joins, filters...).
   * Her değer kolonu için bir hesaplanmış alan (__v0, __v1 ...) oluşur. Dataset'in kendi group_by/order_by alanları bu sorguda yerine yazılır.
   * Dönüş: { body, aliases } — body /api/query/run gövdesidir; aliases sonuçtaki toplam kolonlarının adlarıdır.
   */
  function buildAggregateBody(base, labelCol, valueCols, agg) {
    const fn = AGG_FORMULA[agg];
    if (!fn) throw new Error(`Desteklenmeyen toplama: ${agg}`);
    const calc = valueCols.map((vc, i) => ({ name: `__v${i}`, formula: `${fn}(${vc})` }));
    return {
      body: {
        ...base,
        fields: { [labelCol]: "dim" },
        group_by: [labelCol],
        order_by: [],
        calculated_fields: calc,
        formula_only_columns: valueCols.slice(),
        sample: MAX_GROUPS,
        commit: false,
        mode: "memory",
      },
      aliases: calc.map((c) => c.name),
    };
  }

  /**
   * Toplama yanıtını etiketler ve seri değerlerine çevirir. Etiket metne, değerler sayıya çevrilir (sayıya çevrilemeyen = 0).
   * Dönüş: { labels, seriesValues } — seriesValues her değer kolonu için etiket sırasında bir dizi.
   * Hata: etiket kolonu sonuçta yoksa Error fırlatır (sessizce yanlış sonuç vermemek için).
   */
  function readAggregateRows(res, labelCol, aliases) {
    const labelIdx = res.columns.indexOf(labelCol);
    if (labelIdx < 0) throw new Error(`Etiket kolonu sonuçta yok: ${labelCol}`);
    const valIdxs = aliases.map((a) => res.columns.indexOf(a));
    if (valIdxs.some((i) => i < 0)) throw new Error("Toplam kolonları sonuçta yok");
    const labels = res.rows.map((r) => String(r[labelIdx]));
    const seriesValues = valIdxs.map((idx) => res.rows.map((r) => Number(r[idx]) || 0));
    return { labels, seriesValues };
  }

  return { AGG_FORMULA, MAX_GROUPS, isServerAgg, buildAggregateBody, readAggregateRows };
});
