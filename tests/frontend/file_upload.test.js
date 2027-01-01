/**
 * file_upload.js birim testi. Çalıştırma: node tests/frontend/file_upload.test.js
 */
const assert = require("node:assert/strict");
const { typeLabel, defaultDatasetName, isAllowedFile, buildUploadDatasetBody } = require("../../frontend/file_upload.js");

let passed = 0;
function check(name, fn) {
  fn();
  passed++;
}

check("tip etiketleri Türkçe", () => {
  assert.equal(typeLabel("integer"), "Tam sayı");
  assert.equal(typeLabel("real"), "Ondalık");
  assert.equal(typeLabel("date"), "Tarih");
  assert.equal(typeLabel("text"), "Metin");
  assert.equal(typeLabel("blob"), "blob");
});

check("veri seti adı uzantıdan temizlenir", () => {
  assert.equal(defaultDatasetName("Satış Raporu.xlsx"), "Satış Raporu");
  assert.equal(defaultDatasetName("a.b.csv"), "a.b");
  assert.equal(defaultDatasetName(""), "Yeni veri seti");
  assert.equal(defaultDatasetName(undefined), "Yeni veri seti");
});

check("yalnız csv ve xlsx kabul edilir", () => {
  assert.equal(isAllowedFile("a.CSV"), true);
  assert.equal(isAllowedFile("b.xlsx"), true);
  assert.equal(isAllowedFile("c.xls"), false);
  assert.equal(isAllowedFile("d.csv.exe"), false);
  assert.equal(isAllowedFile(""), false);
});

check("veri seti gövdesi yükleme sonucundan kurulur", () => {
  const upload = {
    conn_id: "ab12cd34", table: "satislar", name: "satislar.csv",
    columns: [{ name: "bolge", label: "Bölge", type: "text" }, { name: "satis_tutari", label: "Satış Tutarı", type: "real" }],
  };
  const body = buildUploadDatasetBody(upload, "  Aylık satış  ");
  assert.deepEqual(body, {
    name: "Aylık satış", conn_id: "ab12cd34", base_table: "satislar",
    fields: { bolge: "dim", satis_tutari: "dim" }, joins: [], filters: [], group_by: [], order_by: [],
    schema_name: null, calculated_fields: [],
  });
  assert.equal(buildUploadDatasetBody(upload, "").name, "satislar");
});

console.log(`${passed} test geçti`);
