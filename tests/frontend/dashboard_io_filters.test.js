// Dashboard JSON aktarımında native filtreler: dışa aktarma ve içe aktarma doğrulaması.
const assert = require("assert");
const IO = require("../../frontend/dashboard_io.js");

const filter = { id: "f1", label: "Bölge", type: "select", source: { conn_id: "c1", table: "satis", column: "bolge" } };
const base = { name: "D", scale: "a4l", page_w_mm: 297, page_h_mm: 210, objects: [] };
let n = 0;
const check = (name, fn) => { fn(); n++; console.log("ok -", name); };

check("dışa aktarımda filtreler yer alır", () => {
  const out = IO.toExportObject({ ...base, filters: [filter] });
  assert.deepStrictEqual(out.filters, [filter]);
});
check("filtresiz eski dosya içe aktarılır (filters boş)", () => {
  const text = JSON.stringify({ format: IO.FORMAT, version: 1, name: "Eski", page_w_mm: 297, page_h_mm: 210, objects: [] });
  const { body } = IO.parseImport(text);
  assert.deepStrictEqual(body.filters, []);
});
check("geçerli filtreler içe aktarılır ve uyarı üretir", () => {
  const text = JSON.stringify({ ...IO.toExportObject({ ...base, filters: [filter] }) });
  const { body, warnings } = IO.parseImport(text);
  assert.deepStrictEqual(body.filters, [filter]);
  assert.ok(warnings.length >= 1);
});
check("6 filtre reddedilir", () => {
  const many = Array.from({ length: 6 }, (_, i) => ({ ...filter, id: `f${i}` }));
  const text = JSON.stringify({ ...IO.toExportObject({ ...base, filters: many }) });
  assert.throws(() => IO.parseImport(text), /En fazla 5/);
});
check("yinelenen filtre kimliği reddedilir", () => {
  const text = JSON.stringify({ ...IO.toExportObject({ ...base, filters: [filter, filter] }) });
  assert.throws(() => IO.parseImport(text), /Yinelenen filtre kimliği/);
});
check("geçersiz filtre kimliği reddedilir", () => {
  const bad = { ...filter, id: "f 1" };
  const text = JSON.stringify({ ...IO.toExportObject({ ...base, filters: [bad] }) });
  assert.throws(() => IO.parseImport(text), /kimliği geçersiz/);
});
check("kaynak kolonu eksik filtre reddedilir", () => {
  const bad = { ...filter, source: { conn_id: "c1", table: "satis", column: "" } };
  const text = JSON.stringify({ ...IO.toExportObject({ ...base, filters: [bad] }) });
  assert.throws(() => IO.parseImport(text), /kaynağı eksik/);
});
check("date_range türü dışa/içe aktarmada korunur", () => {
  const dr = { ...filter, id: "d1", type: "date_range" };
  const text = JSON.stringify(IO.toExportObject({ ...base, filters: [dr] }));
  assert.strictEqual(JSON.parse(text).filters[0].type, "date_range");
  assert.strictEqual(IO.parseImport(text).body.filters[0].type, "date_range");
});
check("bilinmeyen filtre türü reddedilir", () => {
  const text = JSON.stringify({ ...IO.toExportObject({ ...base, filters: [filter] }) });
  const obj = JSON.parse(text); obj.filters[0].type = "bogus";
  assert.throws(() => IO.parseImport(JSON.stringify(obj)), /türü desteklenmiyor/);
});
check("multi_select türü dışa/içe aktarmada korunur", () => {
  const m = { ...filter, id: "m1", type: "multi_select" };
  const text = JSON.stringify(IO.toExportObject({ ...base, filters: [m] }));
  assert.strictEqual(JSON.parse(text).filters[0].type, "multi_select");
  assert.strictEqual(IO.parseImport(text).body.filters[0].type, "multi_select");
});

console.log(`\n${n} kontrol geçti`);
