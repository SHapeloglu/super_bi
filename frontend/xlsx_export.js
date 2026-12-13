/**
 * xlsx_export.js — tek sayfalık gerçek .xlsx (Office Open XML) dosyası üretir. Bağımlılık yok; zip, sıkıştırmasız (STORE) yazılır.
 * Tarayıcıda index.html bunu klasik script olarak yükler; window.SuperBIXlsx üzerinden erişilir.
 * Node.js'te require() ile de yüklenebilir (tests/frontend/xlsx_export.test.js).
 *
 * Hücre kuralları: sayı → sayısal hücre; boolean → mantıksal hücre; null/undefined/"" → boş hücre; diğer her değer metin (inlineStr).
 * Metinler formül olarak değil metin olarak yazılır, bu yüzden "=" ile başlayan değerler formül olmaz.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.SuperBIXlsx = api;
})(typeof self !== "undefined" ? self : globalThis, function () {
  const encoder = new TextEncoder();

  // CRC-32 (zip için) tablosu.
  const CRC_TABLE = (() => {
    const t = new Uint32Array(256);
    for (let n = 0; n < 256; n++) {
      let c = n;
      for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
      t[n] = c >>> 0;
    }
    return t;
  })();

  /** Bayt dizisinin CRC-32 değerini hesaplar. */
  function crc32(bytes) {
    let c = 0xffffffff;
    for (let i = 0; i < bytes.length; i++) c = CRC_TABLE[(c ^ bytes[i]) & 0xff] ^ (c >>> 8);
    return (c ^ 0xffffffff) >>> 0;
  }

  /** XML metni için özel karakterleri kaçırır. */
  function xmlEscape(s) {
    return String(s).replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&apos;" })[ch]);
  }

  /** XML 1.0'da geçersiz kontrol karakterlerini siler (Excel dosyayı açamaz). */
  function cleanText(s) {
    return String(s).replace(/[\x00-\x08\x0b\x0c\x0e-\x1f]/g, "");
  }

  /** 0 tabanlı sütun indeksini Excel harfine çevirir (0→A, 25→Z, 26→AA). */
  function colLetter(i) {
    let s = "";
    let n = i + 1;
    while (n > 0) {
      const m = (n - 1) % 26;
      s = String.fromCharCode(65 + m) + s;
      n = Math.floor((n - 1) / 26);
    }
    return s;
  }

  /**
   * Sayfa adını Excel kurallarına uydurur: [ ] : * ? / \ karakterleri olmaz, en fazla 31 karakter, baş/sonda tek tırnak olmaz. Boşsa 'Sayfa1'.
   */
  function sheetName(name) {
    const s = cleanText(name || "")
      .replace(/[\[\]:*?\/\\]/g, " ")
      .replace(/^'+|'+$/g, "")
      .trim()
      .slice(0, 31);
    return s || "Sayfa1";
  }

  /** Tek bir hücrenin XML'ini üretir. Boş değerde boş metin döner (hücre yazılmaz). */
  function cellXml(ref, val, style) {
    const s = style ? ` s="${style}"` : "";
    if (val === null || val === undefined || val === "") return "";
    if (typeof val === "number") {
      return Number.isFinite(val) ? `<c r="${ref}"${s}><v>${val}</v></c>` : "";
    }
    if (typeof val === "boolean") return `<c r="${ref}"${s} t="b"><v>${val ? 1 : 0}</v></c>`;
    const text = xmlEscape(cleanText(String(val)));
    return `<c r="${ref}"${s} t="inlineStr"><is><t xml:space="preserve">${text}</t></is></c>`;
  }

  /**
   * Sayfa XML'ini üretir. İlk satır başlıktır: kalın yazılır ve kaydırmada sabit kalır. Sütun genişliği içeriğe göre (en fazla 60 karakter) ayarlanır.
   */
  function sheetXml(cols, rows) {
    const width = cols.length;
    const widths = cols.map((c) => Math.min(60, Math.max(8, String(c ?? "").length + 2)));
    const body = [];
    const headerCells = cols.map((c, i) => cellXml(`${colLetter(i)}1`, c, 1)).join("");
    body.push(`<row r="1">${headerCells}</row>`);
    rows.forEach((row, r) => {
      const rowNo = r + 2;
      let cells = "";
      for (let i = 0; i < width; i++) {
        const v = row[i];
        cells += cellXml(`${colLetter(i)}${rowNo}`, v, 0);
        const len = typeof v === "string" ? Math.min(60, v.length + 2) : 0;
        if (len > widths[i]) widths[i] = len;
      }
      body.push(`<row r="${rowNo}">${cells}</row>`);
    });
    const colsXml = widths.map((w, i) => `<col min="${i + 1}" max="${i + 1}" width="${w}" customWidth="1"/>`).join("");
    return (
      '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
      '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">' +
      '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>' +
      `<cols>${colsXml}</cols>` +
      `<sheetData>${body.join("")}</sheetData>` +
      "</worksheet>"
    );
  }

  const STYLES_XML =
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
    '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">' +
    '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>' +
    '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>' +
    '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>' +
    '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>' +
    '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>' +
    '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs>' +
    "</styleSheet>";

  const CONTENT_TYPES_XML =
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">' +
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>' +
    '<Default Extension="xml" ContentType="application/xml"/>' +
    '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>' +
    '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' +
    '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>' +
    "</Types>";

  const ROOT_RELS_XML =
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' +
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>' +
    "</Relationships>";

  const WORKBOOK_RELS_XML =
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' +
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>' +
    '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>' +
    "</Relationships>";

  function workbookXml(name) {
    return (
      '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
      '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">' +
      `<sheets><sheet name="${xmlEscape(name)}" sheetId="1" r:id="rId1"/></sheets>` +
      "</workbook>"
    );
  }

  /** Dosyaları sıkıştırmasız (STORE) bir zip arşivine yazar. files: [{ name, data: Uint8Array }]. */
  function zipStore(files) {
    const now = new Date();
    const dosTime = (now.getHours() << 11) | (now.getMinutes() << 5) | Math.floor(now.getSeconds() / 2);
    const dosDate = ((Math.max(1980, now.getFullYear()) - 1980) << 9) | ((now.getMonth() + 1) << 5) | now.getDate();
    const locals = [];
    const centrals = [];
    let offset = 0;

    for (const f of files) {
      const nameBytes = encoder.encode(f.name);
      const size = f.data.length;
      const crc = crc32(f.data);

      const lh = new DataView(new ArrayBuffer(30));
      lh.setUint32(0, 0x04034b50, true);
      lh.setUint16(4, 20, true);
      lh.setUint16(6, 0x0800, true); // UTF-8 ad bayrağı
      lh.setUint16(8, 0, true); // STORE
      lh.setUint16(10, dosTime, true);
      lh.setUint16(12, dosDate, true);
      lh.setUint32(14, crc, true);
      lh.setUint32(18, size, true);
      lh.setUint32(22, size, true);
      lh.setUint16(26, nameBytes.length, true);
      lh.setUint16(28, 0, true);
      locals.push(new Uint8Array(lh.buffer), nameBytes, f.data);

      const ch = new DataView(new ArrayBuffer(46));
      ch.setUint32(0, 0x02014b50, true);
      ch.setUint16(4, 20, true);
      ch.setUint16(6, 20, true);
      ch.setUint16(8, 0x0800, true);
      ch.setUint16(10, 0, true);
      ch.setUint16(12, dosTime, true);
      ch.setUint16(14, dosDate, true);
      ch.setUint32(16, crc, true);
      ch.setUint32(20, size, true);
      ch.setUint32(24, size, true);
      ch.setUint16(28, nameBytes.length, true);
      ch.setUint32(42, offset, true);
      centrals.push(new Uint8Array(ch.buffer), nameBytes);

      offset += 30 + nameBytes.length + size;
    }

    const cdSize = centrals.reduce((n, p) => n + p.length, 0);
    const eocd = new DataView(new ArrayBuffer(22));
    eocd.setUint32(0, 0x06054b50, true);
    eocd.setUint16(8, files.length, true);
    eocd.setUint16(10, files.length, true);
    eocd.setUint32(12, cdSize, true);
    eocd.setUint32(16, offset, true);

    const parts = [...locals, ...centrals, new Uint8Array(eocd.buffer)];
    const total = parts.reduce((n, p) => n + p.length, 0);
    const out = new Uint8Array(total);
    let pos = 0;
    for (const p of parts) {
      out.set(p, pos);
      pos += p.length;
    }
    return out;
  }

  /**
   * Başlık satırı ve veri satırlarından tek sayfalı bir .xlsx dosyasının baytlarını (Uint8Array) üretir.
   * Parametreler: cols = kolon adları; rows = satırlar (her satır değerlerin dizisi); name = sayfa adı (isteğe bağlı).
   */
  function buildXlsx(cols, rows, name) {
    const files = [
      { name: "[Content_Types].xml", data: encoder.encode(CONTENT_TYPES_XML) },
      { name: "_rels/.rels", data: encoder.encode(ROOT_RELS_XML) },
      { name: "xl/workbook.xml", data: encoder.encode(workbookXml(sheetName(name))) },
      { name: "xl/_rels/workbook.xml.rels", data: encoder.encode(WORKBOOK_RELS_XML) },
      { name: "xl/styles.xml", data: encoder.encode(STYLES_XML) },
      { name: "xl/worksheets/sheet1.xml", data: encoder.encode(sheetXml(cols || [], rows || [])) },
    ];
    return zipStore(files);
  }

  return { buildXlsx, crc32, sheetName, colLetter, xmlEscape };
});
