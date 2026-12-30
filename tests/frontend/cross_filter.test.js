// Native dashboard filtreleri Aşama 4: çapraz filtreleme saf yardımcı testleri.
const assert = require("assert");
const WQ = require("../../frontend/widget_query.js");

const selectF = { id: "f1", label: "Bölge", type: "select", source: { conn_id: "c1", table: "satis", column: "bolge" } };
const multiF = { id: "f2", label: "Kategori", type: "multi_select", source: { conn_id: "c1", table: "satis", column: "kategori" } };
const dateF = { id: "f3", label: "Tarih", type: "date_range", source: { conn_id: "c1", table: "satis", column: "tarih" } };
const filters = [selectF, multiF, dateF];

const manualCfg = { conn_id: "c1", table: "satis", labelCol: "bolge", valueCol: "tutar", agg: "sum", filterBindings: { f1: true } };
const dsCfg = { datasetId: "d1", datasetSource: { conn_id: "c1", table: "satis" }, labelCol: "kategori", filterBindings: { f2: true } };

let n = 0;
const check = (name, fn) => { fn(); n++; console.log("ok -", name); };

check("findCrossFilter aynı bağlantı/tablo/kolonda select filtresini bulur", () => {
  assert.strictEqual(WQ.findCrossFilter(manualCfg, filters, "bolge"), selectF);
});
check("findCrossFilter veri seti bağlı widget'ta multi_select filtresini bulur", () => {
  assert.strictEqual(WQ.findCrossFilter(dsCfg, filters, "kategori"), multiF);
});
check("findCrossFilter date_range filtresini çapraz filtrelemede atlar", () => {
  assert.strictEqual(WQ.findCrossFilter(manualCfg, filters, "tarih"), null);
});
check("findCrossFilter farklı tablo veya bağlantıda null döner", () => {
  assert.strictEqual(WQ.findCrossFilter({ ...manualCfg, table: "musteri" }, filters, "bolge"), null);
  assert.strictEqual(WQ.findCrossFilter({ ...manualCfg, conn_id: "c2" }, filters, "bolge"), null);
});
check("findCrossFilter eşleşmeyen kolonda null döner", () => {
  assert.strictEqual(WQ.findCrossFilter(manualCfg, filters, "sehir"), null);
});
check("matchFilterOption sayısal seçenek tipini korur (2026, 0)", () => {
  assert.strictEqual(WQ.matchFilterOption([0, 2025, 2026], "2026"), 2026);
  assert.strictEqual(WQ.matchFilterOption([0, 2025, 2026], "0"), 0);
  assert.strictEqual(WQ.matchFilterOption(["Kuzey", "Güney"], "Doğu"), "Doğu");
  assert.strictEqual(WQ.matchFilterOption(undefined, "Kuzey"), "Kuzey");
});
check("toggleCrossFilterValue select değerini seçer ve tekrar tıklayınca kaldırır", () => {
  assert.strictEqual(WQ.toggleCrossFilterValue(selectF, undefined, "Kuzey"), "Kuzey");
  assert.strictEqual(WQ.toggleCrossFilterValue(selectF, "Kuzey", "Güney"), "Güney");
  assert.strictEqual(WQ.toggleCrossFilterValue(selectF, "Kuzey", "Kuzey"), undefined);
  assert.strictEqual(WQ.toggleCrossFilterValue(selectF, 2026, "2026"), undefined);
});
check("toggleCrossFilterValue multi_select değer ekler/çıkarır ve boşalınca undefined döner", () => {
  assert.deepStrictEqual(WQ.toggleCrossFilterValue(multiF, undefined, "A"), ["A"]);
  assert.deepStrictEqual(WQ.toggleCrossFilterValue(multiF, ["A"], "B"), ["A", "B"]);
  assert.deepStrictEqual(WQ.toggleCrossFilterValue(multiF, ["A", "B"], "A"), ["B"]);
  assert.strictEqual(WQ.toggleCrossFilterValue(multiF, ["A"], "A"), undefined);
});
check("toggleCrossFilterValue date_range veya boş etikette mevcut değeri korur", () => {
  const dr = { from: "2026-01-01", to: "2026-01-31" };
  assert.strictEqual(WQ.toggleCrossFilterValue(dateF, dr, "2026-01-05"), dr);
  assert.strictEqual(WQ.toggleCrossFilterValue(selectF, "Kuzey", ""), "Kuzey");
});
check("buildFilterDefs çapraz filtre toggle sonucuyla doğru FilterDef üretir", () => {
  const v1 = WQ.toggleCrossFilterValue(selectF, undefined, "Kuzey");
  assert.deepStrictEqual(WQ.buildFilterDefs(manualCfg, filters, { f1: v1 }), [
    { table: "satis", column: "bolge", operator: "=", value: "Kuzey" },
  ]);
  const v2 = WQ.toggleCrossFilterValue(selectF, v1, "Kuzey");
  assert.deepStrictEqual(WQ.buildFilterDefs(manualCfg, filters, { f1: v2 }), []);
});

console.log(`Toplam ${n} çapraz filtre testi geçti.`);
