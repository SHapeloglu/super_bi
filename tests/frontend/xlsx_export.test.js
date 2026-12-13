/**
 * xlsx_export.js birim testi. Çalıştırma: node tests/frontend/xlsx_export.test.js
 * Zip yapısı (yerel/merkezi başlıklar, CRC, uzunluklar) bu dosyada elle ayrıştırılarak doğrulanır.
 */
const assert = require("node:assert/strict");
const { buildXlsx, crc32, sheetName, colLetter } = require("../../frontend/xlsx_export.js");

let passed = 0;
function check(name, fn) {
  fn();
  passed++;
}

// Test için minimal zip okuyucu: merkezi dizini (EOCD → central) okur ve her girdiyi döndürür; CRC ve yerel başlık tutarlılığını doğrular.
function readZip(bytes) {
  const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  let eocd = -1;
  for (let i = bytes.length - 22; i >= 0; i--) {
    if (dv.getUint32(i, true) === 0x06054b50) { eocd = i; break; }
  }
  assert.notEqual(eocd, -1, "EOCD bulunamadı");
  const count = dv.getUint16(eocd + 10, true);
  const cdOffset = dv.getUint32(eocd + 16, true);
  const entries = {};
  let p = cdOffset;
  const dec = new TextDecoder();
  for (let k = 0; k < count; k++) {
    assert.equal(dv.getUint32(p, true), 0x02014b50, "merkezi başlık imzası");
    const method = dv.getUint16(p + 10, true);
    const crc = dv.getUint32(p + 16, true);
    const size = dv.getUint32(p + 24, true);
    const nameLen = dv.getUint16(p + 28, true);
    const localOff = dv.getUint32(p + 42, true);
    const name = dec.decode(bytes.subarray(p + 46, p + 46 + nameLen));
    assert.equal(method, 0, `${name} STORE olmalı`);
    assert.equal(dv.getUint32(localOff, true), 0x04034b50, `${name} yerel başlık imzası`);
    const localNameLen = dv.getUint16(localOff + 26, true);
    const dataStart = localOff + 30 + localNameLen;
    const data = bytes.subarray(dataStart, dataStart + size);
    assert.equal(crc32(data), crc, `${name} CRC`);
    entries[name] = data;
    p += 46 + nameLen;
  }
  return entries;
}

const dec = new TextDecoder();

// CRC-32 bilinen değer (check = 0xCBF43926)
check("crc32 bilinen değer", () => {
  assert.equal(crc32(new TextEncoder().encode("123456789")), 0xcbf43926);
});

// Sütun harfleri
check("colLetter", () => {
  assert.equal(colLetter(0), "A");
  assert.equal(colLetter(25), "Z");
  assert.equal(colLetter(26), "AA");
  assert.equal(colLetter(701), "ZZ");
  assert.equal(colLetter(702), "AAA");
});

// Sayfa adı kuralları
check("sheetName", () => {
  assert.equal(sheetName("a/b:c[d]"), "a b c d");
  assert.equal(sheetName(""), "Sayfa1");
  assert.equal(sheetName(undefined), "Sayfa1");
  assert.equal(sheetName("'tırnak'").length > 0, true);
  assert.equal(sheetName("x".repeat(50)).length, 31);
  assert.equal(sheetName("Toplam Kontrol"), "Toplam Kontrol");
});

// Tam dosya: başlıklar, sayılar, boş hücre, özel karakterler, formül benzeri metin
const bytes = buildXlsx(
  ["Ad", "Tutar", "Onaylı", "Not"],
  [
    ["Ahmet & Co <A>", 3.5, true, "=1+1"],
    ["Çağla", null, false, ""],
    ["Ş\u0001x", -2, undefined, "'quote"],
  ],
  "Son kontroller"
);

check("zip girdileri ve sıra", () => {
  const entries = readZip(bytes);
  assert.deepEqual(Object.keys(entries).sort(), [
    "[Content_Types].xml",
    "_rels/.rels",
    "xl/_rels/workbook.xml.rels",
    "xl/styles.xml",
    "xl/workbook.xml",
    "xl/worksheets/sheet1.xml",
  ]);
});

const entries = readZip(bytes);
const sheet = dec.decode(entries["xl/worksheets/sheet1.xml"]);
const wb = dec.decode(entries["xl/workbook.xml"]);

check("XML kaçışı ve başlık kalın", () => {
  assert.ok(sheet.includes('<c r="A1" s="1" t="inlineStr"><is><t xml:space="preserve">Ad</t></is></c>'), "başlık A1");
  assert.ok(sheet.includes("Ahmet &amp; Co &lt;A&gt;"), "kaçış");
  assert.ok(!sheet.includes("Ahmet & Co"), "ham & kalmamalı");
});

check("sayı, boolean ve boş hücreler", () => {
  assert.ok(sheet.includes('<c r="B2"><v>3.5</v></c>'), "ondalık sayı");
  assert.ok(sheet.includes('<c r="C2" t="b"><v>1</v></c>'), "true");
  assert.ok(sheet.includes('<c r="C3" t="b"><v>0</v></c>'), "false");
  assert.ok(!sheet.includes('r="B3"'), "null hücre yazılmamalı");
  assert.ok(!sheet.includes('r="C4"'), "undefined hücre yazılmamalı");
  assert.ok(!sheet.includes('r="D3"'), "boş metin hücre yazılmamalı");
  assert.ok(sheet.includes('<c r="B4"><v>-2</v></c>'), "negatif sayı");
});

check("formül benzeri metin formül olmaz, kontrol karakteri silinir", () => {
  assert.ok(sheet.includes('<c r="D2" t="inlineStr"><is><t xml:space="preserve">=1+1</t></is></c>'), "=... metin");
  assert.ok(!sheet.includes("<f>"), "formül öğesi olmamalı");
  assert.ok(!sheet.includes("\u0001"), "kontrol karakteri silinmeli");
  assert.ok(sheet.includes("Ş"), "Türkçe harf korunmalı");
});

check("sayfa adı ve XML çerçevesi", () => {
  assert.ok(wb.includes('<sheet name="Son kontroller" sheetId="1" r:id="rId1"/>'), "sayfa adı");
  assert.ok(sheet.includes('<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'), "başlık sabitleme");
  assert.ok(sheet.startsWith('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'), "XML bildirimi");
});

check("boş veri: yalnız başlık", () => {
  const e = readZip(buildXlsx(["A"], [], ""));
  const s = dec.decode(e["xl/worksheets/sheet1.xml"]);
  assert.ok(s.includes('<row r="1">'));
  assert.ok(!s.includes('<row r="2">'));
  assert.ok(dec.decode(e["xl/workbook.xml"]).includes('name="Sayfa1"'));
});

check("sonlu olmayan sayılar boş hücre olur", () => {
  const e = readZip(buildXlsx(["A"], [[NaN], [Infinity], [7]], "s"));
  const s = dec.decode(e["xl/worksheets/sheet1.xml"]);
  assert.ok(!s.includes('r="A2"'));
  assert.ok(!s.includes('r="A3"'));
  assert.ok(s.includes('<c r="A4"><v>7</v></c>'));
});

console.log(`xlsx_export: ${passed} kontrol geçti`);
