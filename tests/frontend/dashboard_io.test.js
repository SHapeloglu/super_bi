/**
 * dashboard_io.js birim testi. Çalıştırma: node tests/frontend/dashboard_io.test.js
 */
const assert = require("node:assert/strict");
const { toExportObject, parseImport } = require("../../frontend/dashboard_io.js");

let passed = 0;
function check(name, fn) {
  fn();
  passed++;
}

const dash = {
  dashboard_id: "abc123",
  name: "Satış",
  scale: "a4l",
  page_w_mm: 297,
  page_h_mm: 210,
  objects: [
    { id: "w1", type: "table", x: 10, y: 10, w: 100, h: 60, title: "Tablo", query_id: "{\"conn_id\":\"c1\"}", color: "#112233", extra: "atılır" },
    { id: "w2", type: "funnel", x: 120, y: 10, w: 80, h: 80, title: "", query_id: null, color: "" },
  ],
};

check("dışa aktarım: format, sürüm ve dashboard_id atılır", () => {
  const out = toExportObject(dash);
  assert.equal(out.format, "superbi-dashboard");
  assert.equal(out.version, 1);
  assert.equal(out.name, "Satış");
  assert.equal("dashboard_id" in out, false);
  assert.equal("extra" in out.objects[0], false);
  assert.equal(out.objects[1].color, "#378ADD");
});

check("dışa aktarım → içe aktarım gidiş-dönüş", () => {
  const text = JSON.stringify(toExportObject(dash));
  const { body, warnings } = parseImport(text);
  assert.equal(body.name, "Satış");
  assert.equal(body.page_w_mm, 297);
  assert.equal(body.objects.length, 2);
  assert.equal(body.objects[0].query_id, "{\"conn_id\":\"c1\"}");
  assert.equal(body.objects[0].color, "#112233");
  assert.equal(body.objects[1].type, "funnel");
  assert.equal(warnings.length, 1, "query_id varsa bağlantı uyarısı");
});

check("veri bağlantısı yoksa uyarı yok", () => {
  const text = JSON.stringify(toExportObject({ ...dash, objects: [dash.objects[1]] }));
  assert.equal(parseImport(text).warnings.length, 0);
});

const base = (over) => JSON.stringify({ format: "superbi-dashboard", version: 1, name: "X", page_w_mm: 297, page_h_mm: 210, objects: [], ...over });

check("geçersiz JSON reddedilir", () => {
  assert.throws(() => parseImport("{bozuk"), /geçerli bir JSON/);
});

check("yanlış biçim reddedilir", () => {
  assert.throws(() => parseImport(JSON.stringify({ format: "baska" })), /SuperBI dashboard dosyası değil/);
  assert.throws(() => parseImport("null"), /SuperBI dashboard dosyası değil/);
});

check("sürüm kontrolü", () => {
  assert.throws(() => parseImport(base({ version: 2 })), /Desteklenmeyen dosya sürümü/);
});

check("ad ve sayfa boyutu kontrolü", () => {
  assert.throws(() => parseImport(base({ name: "   " })), /adı eksik/);
  assert.throws(() => parseImport(base({ page_w_mm: 10 })), /Sayfa boyutu geçersiz/);
  assert.throws(() => parseImport(base({ page_h_mm: "210" })), /Sayfa boyutu geçersiz/);
});

check("widget türü ve kimliği kontrolü", () => {
  const obj = (over) => ({ id: "a", type: "kpi", x: 0, y: 0, w: 10, h: 10, ...over });
  assert.throws(() => parseImport(base({ objects: [obj({ type: "<script>" })] })), /desteklenmiyor/);
  assert.throws(() => parseImport(base({ objects: [obj({ id: "" })] })), /kimliği geçersiz/);
  assert.throws(() => parseImport(base({ objects: [obj({}), obj({})] })), /Yinelenen/);
});

check("konum ve boyut kontrolü", () => {
  const obj = (over) => ({ id: "a", type: "kpi", x: 0, y: 0, w: 10, h: 10, ...over });
  assert.throws(() => parseImport(base({ objects: [obj({ w: -1 })] })), /w değeri geçersiz/);
  assert.throws(() => parseImport(base({ objects: [obj({ x: "5" })] })), /x değeri geçersiz/);
});

check("renk biçimi doğrulanır, geçersizse varsayılan", () => {
  const obj = { id: "a", type: "kpi", x: 0, y: 0, w: 10, h: 10, color: "javascript:x" };
  assert.equal(parseImport(base({ objects: [obj] })).body.objects[0].color, "#378ADD");
});

check("bilinmeyen alanlar atılır, ad kırpılır", () => {
  const { body } = parseImport(base({ name: "a".repeat(300), objects: [{ id: "a", type: "text", x: 0, y: 0, w: 5, h: 5, evil: "<img>" }] }));
  assert.equal(body.name.length, 200);
  assert.equal("evil" in body.objects[0], false);
});

console.log(`dashboard_io: ${passed} kontrol geçti`);
