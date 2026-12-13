/**
 * title_style.js birim testi (başlık punto/font). Çalıştırma: node tests/frontend/title_style.test.js
 */
const assert = require("node:assert/strict");
const T = require("../../frontend/title_style.js");

let passed = 0;
function check(name, fn) {
  fn();
  passed++;
  console.log("PASS", name);
}

check("ayar yoksa 11px ve tema rengi", () => {
  assert.equal(T.titleStyle(null), "font-size:11px;color:var(--text)");
  assert.equal(T.titleStyle({}), "font-size:11px;color:var(--text)");
});

check("px girişi tam sayıya yuvarlanır ve sınırlandırılır", () => {
  assert.equal(T.normalizePx("14"), 14);
  assert.equal(T.normalizePx(13.6), 14);
  assert.equal(T.normalizePx(2), T.MIN_PX);
  assert.equal(T.normalizePx(500), T.MAX_PX);
  assert.equal(T.normalizePx(""), T.DEFAULT_PX);
  assert.equal(T.normalizePx(null), T.DEFAULT_PX);
  assert.equal(T.normalizePx("abc"), T.DEFAULT_PX);
});

check("eski titleFontSize presetleri px olarak okunur", () => {
  assert.equal(T.pxFromConfig({ titleFontSize: 16 }), 16);
  assert.equal(T.pxFromConfig({ titleFontSize: 10 }), 10);
});

check("titleFontPx, eski titleFontSize'a göre önceliklidir", () => {
  assert.equal(T.pxFromConfig({ titleFontPx: 20, titleFontSize: 10 }), 20);
});

check("whitelist'teki font CSS'e çevrilir; bilinmeyen değer yok sayılır", () => {
  assert.equal(T.familyCss("Georgia"), "Georgia, serif");
  assert.equal(T.familyCss(""), "");
  assert.equal(T.familyCss("evil; background:url(x)"), "");
  const style = T.titleStyle({ titleFontPx: 14, titleFontFamily: "evil; x" });
  assert.equal(style, "font-size:14px;color:var(--text)");
});

check("font ve renk stile eklenir", () => {
  const style = T.titleStyle({ titleFontPx: 18, titleFontFamily: "Arial", titleColor: "#ff0000" });
  assert.equal(style, "font-size:18px;font-family:Arial, Helvetica, sans-serif;color:#ff0000");
});

check("geçersiz renk değeri tema rengine düşer (CSS enjeksiyonu yok)", () => {
  assert.equal(T.titleStyle({ titleColor: "red;background:url(x)" }), "font-size:11px;color:var(--text)");
});

console.log(`\n${passed} kontrol geçti`);
