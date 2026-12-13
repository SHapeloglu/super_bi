/**
 * cell_format.js birim testi (tablo hücresi tarih kısaltma). Çalıştırma: node tests/frontend/cell_format.test.js
 */
const assert = require("node:assert/strict");
const { shortIsoDateTime, formatCell } = require("../../frontend/cell_format.js");

let passed = 0;
function check(name, actual, expected) {
  assert.deepEqual(actual, expected, name);
  passed++;
}

// Kısaltma: kesir ve saat dilimi düşer, saat dilimi dönüştürülmez
check("mikrosaniye + +00:00 düşer",
  shortIsoDateTime("2026-12-13T21:00:01.595382+00:00"), "2026-12-13 21:00:01");
check("Z ile biten",
  shortIsoDateTime("2026-12-13T21:00:01Z"), "2026-12-13 21:00:01");
check("boşluklu ayraç da kabul",
  shortIsoDateTime("2026-12-13 21:00:01"), "2026-12-13 21:00:01");
check("+0300 biçimi",
  shortIsoDateTime("2026-12-13T21:00:01+0300"), "2026-12-13 21:00:01");
check("baştaki/sondaki boşluk temizlenir",
  shortIsoDateTime("  2026-12-13T21:00:01.5+00:00 "), "2026-12-13 21:00:01");

// Eşleşmeyenler olduğu gibi kalır
check("yalnız tarih kısaltılmaz", shortIsoDateTime("2026-12-13"), null);
check("sayı kısaltılmaz", shortIsoDateTime(12345), null);
check("serbest metin kısaltılmaz", shortIsoDateTime("OK"), null);
check("geçersiz saat kısaltılmaz", shortIsoDateTime("2026-12-13T99:00:01"), null);

// Hücre metni
check("null boş", formatCell(null), "");
check("undefined boş", formatCell(undefined), "");
check("sayı metne çevrilir", formatCell(42), "42");
check("0 korunur", formatCell(0), "0");
check("metin olduğu gibi", formatCell("FR-SEC-01"), "FR-SEC-01");
check("tarih hücresi kısalır", formatCell("2026-12-13T21:00:01.595382+00:00"), "2026-12-13 21:00:01");

console.log(`cell_format.test.js: ${passed} kontrol geçti`);
