// Native dashboard filtreleri: bağlanabilirlik ve FilterDef üretimi (saf fonksiyonlar).
const assert = require("assert");
const WQ = require("../../frontend/widget_query.js");

const filter = { id: "f1", label: "Bölge", type: "select", source: { conn_id: "c1", table: "satis", column: "bolge" } };
const bound = { conn_id: "c1", table: "satis", labelCol: "bolge", valueCol: "tutar", agg: "sum", filterBindings: { f1: true } };
let n = 0;
const check = (name, fn) => { fn(); n++; console.log("ok -", name); };

check("aynı bağlantı ve tablo bağlanabilir", () => {
  assert.strictEqual(WQ.canBindFilter(bound, filter), true);
});
check("farklı tablo bağlanamaz", () => {
  assert.strictEqual(WQ.canBindFilter({ ...bound, table: "musteri" }, filter), false);
});
check("farklı bağlantı bağlanamaz", () => {
  assert.strictEqual(WQ.canBindFilter({ ...bound, conn_id: "c2" }, filter), false);
});
check("veri seti bağlı widget: aynı bağlantı ve ana tablo bağlanabilir", () => {
  const ds = { datasetId: "d1", datasetSource: { conn_id: "c1", table: "satis" } };
  assert.strictEqual(WQ.canBindFilter(ds, filter), true);
});
check("veri seti bağlı widget: farklı ana tablo bağlanamaz", () => {
  const ds = { datasetId: "d1", datasetSource: { conn_id: "c1", table: "musteri" } };
  assert.strictEqual(WQ.canBindFilter(ds, filter), false);
});
check("veri seti bağlı widget: datasetSource yoksa (eski kayıt) bağlanamaz", () => {
  assert.strictEqual(WQ.canBindFilter({ datasetId: "d1" }, filter), false);
});
check("veri seti bağlı widget için FilterDef tablosu datasetSource.table olur", () => {
  const ds = { datasetId: "d1", datasetSource: { conn_id: "c1", table: "satis" }, filterBindings: { f1: true } };
  assert.deepStrictEqual(WQ.buildFilterDefs(ds, [filter], { f1: "Kuzey" }),
    [{ table: "satis", column: "bolge", operator: "=", value: "Kuzey" }]);
});
check("bağlı ve değerli filtre tek '=' koşulu üretir", () => {
  const defs = WQ.buildFilterDefs(bound, [filter], { f1: "Kuzey" });
  assert.deepStrictEqual(defs, [{ table: "satis", column: "bolge", operator: "=", value: "Kuzey" }]);
});
check("değeri boş filtre uygulanmaz", () => {
  assert.deepStrictEqual(WQ.buildFilterDefs(bound, [filter], { f1: "" }), []);
  assert.deepStrictEqual(WQ.buildFilterDefs(bound, [filter], {}), []);
  assert.deepStrictEqual(WQ.buildFilterDefs(bound, [filter], { f1: null }), []);
});
check("bağlı olmayan filtre uygulanmaz", () => {
  const unbound = { ...bound, filterBindings: {} };
  assert.deepStrictEqual(WQ.buildFilterDefs(unbound, [filter], { f1: "Kuzey" }), []);
});
check("sayısal değer tipi korunur (0 geçerli bir değerdir)", () => {
  const numFilter = { id: "f2", label: "Yıl", type: "select", source: { conn_id: "c1", table: "satis", column: "yil" } };
  const cfg = { ...bound, filterBindings: { f2: true } };
  assert.deepStrictEqual(WQ.buildFilterDefs(cfg, [numFilter], { f2: 0 }),
    [{ table: "satis", column: "yil", operator: "=", value: 0 }]);
});
check("withFilters kopya üretir ve orijinali değiştirmez", () => {
  const out = WQ.withFilters(bound, [filter], { f1: "Güney" });
  assert.strictEqual(out.extraFilters.length, 1);
  assert.strictEqual(bound.extraFilters, undefined);
});
check("withFilters config yoksa null döner", () => {
  assert.strictEqual(WQ.withFilters(null, [filter], {}), null);
});

const dr = { id: "d1", label: "Tarih", type: "date_range", source: { conn_id: "c1", table: "satis", column: "tarih" } };
const drCfg = { ...bound, filterBindings: { d1: true } };
check("nextDay: ay/yıl/artık yıl sınırları", () => {
  assert.strictEqual(WQ.nextDay("2024-01-31"), "2024-02-01");
  assert.strictEqual(WQ.nextDay("2024-02-28"), "2024-02-29");
  assert.strictEqual(WQ.nextDay("2023-02-28"), "2023-03-01");
  assert.strictEqual(WQ.nextDay("2024-12-31"), "2025-01-01");
});
check("nextDay: geçersiz girdi null döner", () => {
  for (const bad of ["", "2024-13-01", "2024-02-30", "abc", null, undefined, 5]) assert.strictEqual(WQ.nextDay(bad), null);
});
check("date_range: from+to => >= ve < ertesi gün", () => {
  assert.deepStrictEqual(WQ.buildFilterDefs(drCfg, [dr], { d1: { from: "2024-01-01", to: "2024-01-31" } }), [
    { table: "satis", column: "tarih", operator: ">=", value: "2024-01-01" },
    { table: "satis", column: "tarih", operator: "<", value: "2024-02-01" },
  ]);
});
check("date_range: yalnız bir uç verilirse yalnız o koşul", () => {
  assert.deepStrictEqual(WQ.buildFilterDefs(drCfg, [dr], { d1: { from: "2024-03-05", to: "" } }),
    [{ table: "satis", column: "tarih", operator: ">=", value: "2024-03-05" }]);
  assert.deepStrictEqual(WQ.buildFilterDefs(drCfg, [dr], { d1: { from: "", to: "2024-03-05" } }),
    [{ table: "satis", column: "tarih", operator: "<", value: "2024-03-06" }]);
});
check("date_range: geçersiz tarih ve düz string yok sayılır", () => {
  assert.deepStrictEqual(WQ.buildFilterDefs(drCfg, [dr], { d1: { from: "x", to: "2024-99-99" } }), []);
  assert.deepStrictEqual(WQ.buildFilterDefs(drCfg, [dr], { d1: "2024-01-01" }), []);
  assert.deepStrictEqual(WQ.buildFilterDefs(drCfg, [dr], { d1: { from: "", to: "" } }), []);
});
check("date_range: bağlı olmayan widget'a uygulanmaz", () => {
  assert.deepStrictEqual(WQ.buildFilterDefs(bound, [dr], { d1: { from: "2024-01-01", to: "2024-01-31" } }), []);
});

const ms = { id: "m1", label: "Bölge", type: "multi_select", source: { conn_id: "c1", table: "satis", column: "bolge" } };
const msCfg = { ...bound, filterBindings: { m1: true } };
check("multi_select: seçili değerler tek IN koşulu olur", () => {
  assert.deepStrictEqual(WQ.buildFilterDefs(msCfg, [ms], { m1: ["Kuzey", "Güney"] }),
    [{ table: "satis", column: "bolge", operator: "IN", value: ["Kuzey", "Güney"] }]);
});
check("multi_select: boş dizi, null öğe ve dizi olmayan değer yok sayılır", () => {
  assert.deepStrictEqual(WQ.buildFilterDefs(msCfg, [ms], { m1: [] }), []);
  assert.deepStrictEqual(WQ.buildFilterDefs(msCfg, [ms], { m1: [null, ""] }), []);
  assert.deepStrictEqual(WQ.buildFilterDefs(msCfg, [ms], { m1: "Kuzey" }), []);
  assert.deepStrictEqual(WQ.buildFilterDefs(msCfg, [ms], { m1: ["Kuzey", null] }),
    [{ table: "satis", column: "bolge", operator: "IN", value: ["Kuzey"] }]);
});
check("multi_select: sayısal 0 değeri korunur", () => {
  const numMs = { ...ms, source: { ...ms.source, column: "yil" } };
  assert.deepStrictEqual(WQ.buildFilterDefs(msCfg, [numMs], { m1: [0, 2024] }),
    [{ table: "satis", column: "yil", operator: "IN", value: [0, 2024] }]);
});
check("multi_select: bağlı olmayan widget'a uygulanmaz", () => {
  assert.deepStrictEqual(WQ.buildFilterDefs(bound, [ms], { m1: ["Kuzey"] }), []);
});

console.log(`\n${n} kontrol geçti`);
