/**
 * widget_query.js birim testi. Çalıştırma: node tests/frontend/widget_query.test.js
 */
const assert = require("node:assert/strict");
const { AGG_FORMULA, MAX_GROUPS, isServerAgg, buildAggregateBody, readAggregateRows } = require("../../frontend/widget_query.js");

let passed = 0;
function check(name, fn) {
  fn();
  passed++;
}

const base = { conn_id: "c1", base_table: "satis", joins: [], filters: [{ table: "satis", column: "bolge", operator: "=", value: "Kuzey" }], group_by: ["eski"], order_by: ["-eski"] };

check("sunucu toplaması yalnız tanımlı fonksiyonlar için", () => {
  for (const a of ["sum", "avg", "count", "min", "max"]) assert.equal(isServerAgg(a), true, a);
  assert.equal(isServerAgg("none"), false);
  assert.equal(isServerAgg(undefined), false);
  assert.equal(isServerAgg("constructor"), false);
});

check("gövde: GROUP BY etiket, dataset group/order alanları yerine yazılır", () => {
  const { body, aliases } = buildAggregateBody(base, "bolge", ["tutar"], "sum");
  assert.deepEqual(body.group_by, ["bolge"]);
  assert.deepEqual(body.order_by, []);
  assert.deepEqual(body.fields, { bolge: "dim" });
  assert.deepEqual(body.calculated_fields, [{ name: "__v0", formula: "SUM(tutar)" }]);
  assert.deepEqual(body.formula_only_columns, ["tutar"]);
  assert.deepEqual(aliases, ["__v0"]);
  assert.equal(body.sample, MAX_GROUPS);
  assert.equal(body.commit, false);
  assert.equal(body.mode, "memory");
});

check("filtreler korunur (WHERE sunucuda uygulanır)", () => {
  const { body } = buildAggregateBody(base, "bolge", ["tutar"], "avg");
  assert.deepEqual(body.filters, base.filters);
  assert.equal(body.conn_id, "c1");
  assert.equal(body.calculated_fields[0].formula, "AVG(tutar)");
});

check("çok seri: her değer kolonu için ayrı alias", () => {
  const { aliases, body } = buildAggregateBody(base, "bolge", ["tutar", "adet"], "count");
  assert.deepEqual(aliases, ["__v0", "__v1"]);
  assert.deepEqual(body.calculated_fields.map((c) => c.formula), ["COUNT(tutar)", "COUNT(adet)"]);
  assert.deepEqual(body.formula_only_columns, ["tutar", "adet"]);
});

check("desteklenmeyen toplama hata verir", () => {
  assert.throws(() => buildAggregateBody(base, "bolge", ["tutar"], "none"), /Desteklenmeyen toplama/);
});

check("yanıt okuma: etiket ve seri değerleri, metin sayılar 0", () => {
  const res = {
    columns: ["bolge", "__v0", "__v1"],
    rows: [["Güney", 1250.5, 3], ["Kuzey", "980", null], [null, 10, 1]],
  };
  const out = readAggregateRows(res, "bolge", ["__v0", "__v1"]);
  assert.deepEqual(out.labels, ["Güney", "Kuzey", "null"]);
  assert.deepEqual(out.seriesValues[0], [1250.5, 980, 10]);
  assert.deepEqual(out.seriesValues[1], [3, 0, 1]);
});

check("yanıtta etiket kolonu yoksa açık hata", () => {
  assert.throws(() => readAggregateRows({ columns: ["x", "__v0"], rows: [] }, "bolge", ["__v0"]), /Etiket kolonu/);
});

check("yanıtta toplam kolonu yoksa açık hata", () => {
  assert.throws(() => readAggregateRows({ columns: ["bolge"], rows: [] }, "bolge", ["__v0"]), /Toplam kolonları/);
});

check("formül eşlemesi tüm desteklenen toplamaları kapsar", () => {
  assert.deepEqual(AGG_FORMULA, { sum: "SUM", avg: "AVG", count: "COUNT", min: "MIN", max: "MAX" });
});

console.log(`widget_query: ${passed} kontrol geçti`);
