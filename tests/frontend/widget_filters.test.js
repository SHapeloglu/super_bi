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

console.log(`\n${n} kontrol geçti`);
