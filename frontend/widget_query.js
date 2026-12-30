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

  /**
   * Bir widget'ın dashboard filtresine bağlanıp bağlanamayacağını söyler. Yalnız manuel bağlantı kullanan widget'lar,
   * ve yalnız filtrenin kaynağıyla aynı bağlantı ve tablodaki widget'lar bağlanabilir (veri seti bağlı widget'lar MVP'de hariç).
   */
  function canBindFilter(config, filter) {
    if (!config || !filter || !filter.source) return false;
    // Veri seti bağlı widget: veri setinin bağlantısı ve ana tablosu (datasetSource, veri seti seçilirken yazılır) filtreyle aynı olmalı.
    if (config.datasetId) {
      const src = config.datasetSource;
      return !!src && src.conn_id === filter.source.conn_id && src.table === filter.source.table;
    }
    return config.conn_id === filter.source.conn_id && config.table === filter.source.table;
  }

  /** Widget'ın sorgu tablosu: veri seti bağlıysa datasetSource.table, değilse config.table. */
  function queryTable(config) {
    if (!config) return undefined;
    return config.datasetId ? (config.datasetSource && config.datasetSource.table) : config.table;
  }

  const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;

  /**
   * 'YYYY-MM-DD' tarihinin ertesi gününü aynı biçimde döner (UTC; saat dilimi kayması olmaz). Geçersizse null.
   * Tarih aralığının üst sınırı '< ertesi gün' olarak kullanılır: böylece zaman damgalı kolonlarda bitiş gününün tüm kayıtları dahil olur.
   */
  function nextDay(iso) {
    if (typeof iso !== "string" || !ISO_DATE.test(iso)) return null;
    const d = new Date(`${iso}T00:00:00Z`);
    if (Number.isNaN(d.getTime()) || d.toISOString().slice(0, 10) !== iso) return null;
    d.setUTCDate(d.getUTCDate() + 1);
    return d.toISOString().slice(0, 10);
  }

  /**
   * Bir widget için aktif filtrelerden FilterDef listesi üretir. Yalnız bağlı (filterBindings), bağlanabilir,
   * değeri dolu filtreler girer. Koşul: kolon = filtrenin kaynak kolonu, operatör '='.
   * Değer boş ("" / null / undefined) ise filtre uygulanmaz (filtre yok).
   */
  function buildFilterDefs(config, filters, values) {
    const out = [];
    if (!config || !config.filterBindings || !Array.isArray(filters)) return out;
    for (const f of filters) {
      if (!config.filterBindings[f.id]) continue;
      if (!canBindFilter(config, f)) continue;
      const v = values ? values[f.id] : undefined;
      if (v === undefined || v === null || v === "") continue;
      const table = queryTable(config);
      if (f.type === "date_range") {
        // Değer: { from, to } (YYYY-MM-DD, ikisi de isteğe bağlı). Geçersiz tarih yok sayılır.
        if (typeof v !== "object") continue;
        if (v.from && ISO_DATE.test(v.from)) out.push({ table, column: f.source.column, operator: ">=", value: v.from });
        const upper = nextDay(v.to);
        if (upper) out.push({ table, column: f.source.column, operator: "<", value: upper });
        continue;
      }
      if (f.type === "multi_select") {
        // Değer: seçili değerler dizisi. Boş dizi = filtre yok; null/undefined öğeler atılır (IN listesi NULL kabul etmez).
        if (!Array.isArray(v)) continue;
        const list = v.filter((x) => x !== null && x !== undefined && x !== "");
        if (!list.length) continue;
        out.push({ table, column: f.source.column, operator: "IN", value: list });
        continue;
      }
      out.push({ table, column: f.source.column, operator: "=", value: v });
    }
    return out;
  }

  /**
   * Widget ayarının kopyasına aktif filtre koşullarını 'extraFilters' olarak ekler. Kopya kaydedilmez; yalnız sorgu anında kullanılır.
   */
  function withFilters(config, filters, values) {
    if (!config) return config;
    return { ...config, extraFilters: buildFilterDefs(config, filters, values) };
  }


  /**
   * Çapraz filtreleme (Aşama 4): tıklanan grafik etiketine karşılık gelen dashboard filtresini bulur.
   * Yalnız 'select' veya 'multi_select' türünde, aynı bağlantı/tabloda (canBindFilter) ve aynı kolondaki filtre eşleşir.
   */
  function findCrossFilter(config, filters, labelCol) {
    if (!config || !labelCol || !Array.isArray(filters)) return null;
    for (const f of filters) {
      if (!f || !f.source) continue;
      if (f.type !== "select" && f.type !== "multi_select") continue;
      if (!canBindFilter(config, f)) continue;
      if (f.source.column === labelCol) return f;
    }
    return null;
  }

  /**
   * ECharts tıklama etiketi her zaman metin (string) gelir; filtre seçenekleri yüklüyse
   * sayısal değer tipini (ör. 2026, 0) korumak için eşleşen ham seçeneği döner.
   */
  function matchFilterOption(options, clickedLabel) {
    if (Array.isArray(options)) {
      const hit = options.find((o) => String(o) === String(clickedLabel));
      if (hit !== undefined) return hit;
    }
    return clickedLabel;
  }

  /**
   * Grafik tıklamasından sonra filtrenin yeni değerini hesaplar (toggle).
   * - select: aynı değer tekrar tıklanırsa undefined (temizle), farklıysa yeni değer.
   * - multi_select: varsa çıkar (boşalırsa undefined), yoksa ekle.
   * - diğer türler (ör. date_range): mevcut değeri değiştirme.
   */
  function toggleCrossFilterValue(filter, currentValue, clickedValue) {
    if (!filter || clickedValue === undefined || clickedValue === null || clickedValue === "") {
      return currentValue;
    }
    if (filter.type === "select") {
      if (currentValue !== undefined && currentValue !== null && String(currentValue) === String(clickedValue)) {
        return undefined;
      }
      return clickedValue;
    }
    if (filter.type === "multi_select") {
      const list = Array.isArray(currentValue) ? currentValue.slice() : [];
      const idx = list.findIndex((x) => String(x) === String(clickedValue));
      if (idx >= 0) list.splice(idx, 1);
      else list.push(clickedValue);
      return list.length ? list : undefined;
    }
    return currentValue;
  }

  return {
    AGG_FORMULA, MAX_GROUPS, isServerAgg, buildAggregateBody, readAggregateRows,
    canBindFilter, queryTable, nextDay, buildFilterDefs, withFilters,
    findCrossFilter, matchFilterOption, toggleCrossFilterValue,
  };
});
