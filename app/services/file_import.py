"""
Excel (.xlsx) ve CSV dosyalarını okuyup veri seti için SQLite dosyasına dönüştürür.

Akış: bayt → ayrıştırma (CSV ya da ilk çalışma sayfası) → kolon adı temizleme → kolon tipi çıkarımı
→ SQLite dosyası. Bu modül HTTP ve bağlantı bilgisi bilmez; yalnız veriyi dönüştürür.

Güvenlik kararları:
  - Dosya boyutu, satır ve kolon sayısı sınırlıdır (MAX_* sabitleri).
  - xlsx bir zip dosyasıdır: açılmadan önce sıkıştırılmamış toplam boyut kontrol edilir (zip bombası).
  - Kolon adları SQL'e doğrudan girmez: yalnız [a-z0-9_] karakterlerine indirgenir ve çift tırnakla yazılır.
  - Hücre değerleri parametreli sorguyla yazılır; değer SQL metnine hiçbir zaman birleştirilmez.

Türkçe dosyalar için: noktalı virgül ayraç, Windows-1254 kodlama, virgül ondalık (1.234,56),
dd.mm.yyyy tarih biçimi desteklenir.
"""
from __future__ import annotations

import csv
import datetime as _dt
import io
import os
import re
import sqlite3
import unicodedata
import zipfile
from dataclasses import dataclass, field
from typing import Any, Optional

MAX_FILE_BYTES = 10 * 1024 * 1024        # sıkıştırılmış dosya üst sınırı
MAX_UNCOMPRESSED_BYTES = 100 * 1024 * 1024  # xlsx açıldığında toplam XML boyutu üst sınırı
MAX_ROWS = 200_000                        # veri satırı (başlık hariç)
MAX_COLUMNS = 200
MAX_CELL_CHARS = 10_000
MAX_CELLS = 2_000_000                     # satır × kolon üst sınırı (bellek)
SAMPLE_ROWS = 5

ALLOWED_EXTENSIONS = {".csv", ".xlsx"}
COLUMN_TYPES = ("integer", "real", "date", "text")


class FileImportError(ValueError):
    """Dosya kabul edilemez (biçim, boyut, sınır). Mesaj kullanıcıya gösterilebilir."""


@dataclass
class ImportedColumn:
    name: str            # SQL'de kullanılan temiz ad (örn. satis_tutari)
    label: str           # dosyadaki özgün başlık (örn. Satış Tutarı)
    type: str            # integer | real | date | text
    values: list = field(default_factory=list)


@dataclass
class ImportedTable:
    table: str
    columns: list[ImportedColumn]
    row_count: int

    def sample(self, n: int = SAMPLE_ROWS) -> list[list[Any]]:
        return [[c.values[i] for c in self.columns] for i in range(min(n, self.row_count))]


# ---------------------------------------------------------------------------
# İsim temizleme
# ---------------------------------------------------------------------------

_TR_MAP = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def safe_identifier(raw: str, used: set[str], fallback: str = "kolon") -> str:
    """Serbest metni SQL'de güvenle kullanılabilecek [a-z_][a-z0-9_]* adına çevirir; çakışmayı sayı ekleyerek çözer."""
    text = unicodedata.normalize("NFKD", (raw or "").translate(_TR_MAP))
    text = text.encode("ascii", "ignore").decode("ascii").lower()
    text = _NON_ALNUM.sub("_", text).strip("_")
    if not text:
        text = fallback
    if text[0].isdigit():
        text = f"k_{text}"
    base, n = text, 2
    while text in used:
        text = f"{base}_{n}"
        n += 1
    used.add(text)
    return text


# ---------------------------------------------------------------------------
# Hücre değeri yorumlama
# ---------------------------------------------------------------------------

_TR_NUM = re.compile(r"[+-]?(\d{1,3}(\.\d{3})+|\d+)(,\d+)?")   # 1.234.567,89 ya da 1234,5
_EN_NUM = re.compile(r"[+-]?\d+(\.\d+)?")                        # 1234.5
_THOUSANDS = re.compile(r"[+-]?\d{1,3}(\.\d{3})+")               # 1.234 (yalnız binlik ayraçlı)
_DATE_DMY = re.compile(r"(\d{1,2})[./](\d{1,2})[./](\d{4})")     # 31.12.2026 ya da 31/12/2026
_DATE_ISO = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})")           # 2026-12-31


def _clean_numeric(s: str) -> str:
    """Sayı adayından boşluk ve para birimi simgesini ayıklar (1 234,50 → 1234,50)."""
    return s.replace("\u00a0", "").replace(" ", "").replace("₺", "")


def parse_date_text(s: str) -> Optional[str]:
    """dd.mm.yyyy, dd/mm/yyyy veya yyyy-mm-dd metnini ISO (yyyy-mm-dd) biçimine çevirir; olmazsa None."""
    s = s.strip()
    m = _DATE_ISO.fullmatch(s)
    if m:
        y, mo, d = (int(x) for x in m.groups())
    else:
        m = _DATE_DMY.fullmatch(s)
        if not m:
            return None
        d, mo, y = (int(x) for x in m.groups())
    try:
        return _dt.date(y, mo, d).isoformat()
    except ValueError:
        return None


def _column_number_mode(strings: list[str]) -> Optional[str]:
    """
    Metin kolonunun sayı biçimini seçer: 'tr' (1.234,56), 'en' (1234.56) ya da None (sayı değil).
    Karar kolon genelinde verilir ki aynı kolonda iki farklı yorum oluşmasın.
    Belirsiz durum: tüm noktalar üç haneli gruplarla ise (1.234) Türkçe binlik ayraç kabul edilir.
    """
    cleaned = [_clean_numeric(s) for s in strings]
    if all(_TR_NUM.fullmatch(c) for c in cleaned):
        return "tr"
    if all(_EN_NUM.fullmatch(c) for c in cleaned):
        return "en"
    return None


def _to_number(s: str, mode: str) -> float | int:
    c = _clean_numeric(s)
    if mode == "tr":
        c = c.replace(".", "").replace(",", ".")
    if "." in c:
        return float(c)
    return int(c)


# ---------------------------------------------------------------------------
# Kolon tipi çıkarımı
# ---------------------------------------------------------------------------

def _infer_column(label: str, name: str, raw: list[Any]) -> ImportedColumn:
    """Bir kolonun ham değerlerinden tipini ve dönüştürülmüş değerlerini çıkarır. Boş değerler NULL olur."""
    present = [v for v in raw if v is not None and not (isinstance(v, str) and v.strip() == "")]

    # xlsx'ten gelen tarih hücreleri
    if present and all(isinstance(v, (_dt.date, _dt.datetime)) for v in present):
        values = [_format_date_value(v) if v is not None and not (isinstance(v, str) and not v.strip()) else None
                  for v in raw]
        return ImportedColumn(name, label, "date", values)

    # xlsx'ten gelen sayılar (int/float); bool sayı sayılmaz
    if present and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in present):
        is_int = all(isinstance(v, int) or float(v).is_integer() for v in present)
        if is_int:
            return ImportedColumn(name, label, "integer",
                                  [None if _is_blank(v) else int(v) for v in raw])
        return ImportedColumn(name, label, "real",
                              [None if _is_blank(v) else float(v) for v in raw])

    texts = [str(v).strip() if not isinstance(v, str) else v.strip() for v in present]
    if not present:
        return ImportedColumn(name, label, "text", [None] * len(raw))

    mode = _column_number_mode(texts)
    if mode is not None:
        nums = [_to_number(t, mode) for t in texts]
        is_int = all(isinstance(n, int) for n in nums)
        typ = "integer" if is_int else "real"
        values = []
        for v in raw:
            if _is_blank(v):
                values.append(None)
            else:
                n = _to_number(str(v).strip() if isinstance(v, str) else str(v), mode)
                values.append(int(n) if is_int else float(n))
        return ImportedColumn(name, label, typ, values)

    dates = [parse_date_text(t) for t in texts]
    if all(d is not None for d in dates):
        values = [None if _is_blank(v) else parse_date_text(str(v).strip()) for v in raw]
        return ImportedColumn(name, label, "date", values)

    values = [None if _is_blank(v) else _clip_text(str(v)) for v in raw]
    return ImportedColumn(name, label, "text", values)


def _is_blank(v: Any) -> bool:
    return v is None or (isinstance(v, str) and v.strip() == "")


def _clip_text(s: str) -> str:
    return s[:MAX_CELL_CHARS]


def _format_date_value(v: Any) -> str:
    if isinstance(v, _dt.datetime):
        if v.time() == _dt.time(0, 0):
            return v.date().isoformat()
        return v.strftime("%Y-%m-%d %H:%M:%S")
    return v.isoformat()


# ---------------------------------------------------------------------------
# Ayrıştırıcılar
# ---------------------------------------------------------------------------

def _decode_csv(data: bytes) -> str:
    """UTF-8 (BOM'lu ya da BOM'suz) dener; olmazsa Windows-1254 (Türkçe Excel varsayılanı)."""
    for enc in ("utf-8-sig", "cp1254"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    raise FileImportError("Dosya kodlaması çözülemedi (UTF-8 ya da Windows-1254 bekleniyor)")


def _sniff_delimiter(first_lines: str) -> str:
    """Başlık satırında en çok geçen ayracı seçer. Eşitlikte Türkçe Excel'in varsayılanı olan ';' tercih edilir."""
    counts = {d: first_lines.count(d) for d in (";", ",", "\t", "|")}
    best = max(counts.values())
    if best == 0:
        return ","
    for d in (";", ",", "\t", "|"):
        if counts[d] == best:
            return d
    return ","


def _read_csv_rows(data: bytes) -> list[list[str]]:
    text = _decode_csv(data)
    if not text.strip():
        raise FileImportError("Dosya boş")
    lines = text.splitlines()
    delimiter = _sniff_delimiter(lines[0] if lines else "")
    reader = csv.reader(io.StringIO(text), delimiter=delimiter, quotechar='"', strict=True)
    rows: list[list[str]] = []
    try:
        for row in reader:
            if not any(c.strip() for c in row):
                continue
            rows.append(row)
            if len(rows) > MAX_ROWS + 1:
                raise FileImportError(f"Satır sayısı sınırı aşıldı (en fazla {MAX_ROWS} veri satırı)")
    except csv.Error as e:
        raise FileImportError(f"CSV biçimi okunamadı: {e}")
    return rows


def _check_xlsx_bomb(data: bytes) -> None:
    """xlsx (zip) içeriğinin açılmadan önce boyutunu kontrol eder: zip bombası ve bozuk arşiv reddedilir."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            total = sum(i.file_size for i in z.infolist())
            if total > MAX_UNCOMPRESSED_BYTES:
                raise FileImportError("Excel dosyasının açılmış boyutu çok büyük")
            if any(i.file_size > 0 and i.compress_size > 0 and i.file_size / i.compress_size > 500
                   for i in z.infolist()):
                raise FileImportError("Excel dosyası şüpheli biçimde sıkıştırılmış")
    except zipfile.BadZipFile:
        raise FileImportError("Excel dosyası bozuk (geçerli bir .xlsx değil)")


def _read_xlsx_rows(data: bytes) -> list[list[Any]]:
    _check_xlsx_bomb(data)
    from openpyxl import load_workbook  # geç import: yalnız xlsx yüklenirken gerekir

    try:
        wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception:
        raise FileImportError("Excel dosyası açılamadı")
    try:
        if not wb.worksheets:
            raise FileImportError("Excel dosyasında çalışma sayfası yok")
        ws = wb.worksheets[0]
        rows: list[list[Any]] = []
        for row in ws.iter_rows(values_only=True, max_col=MAX_COLUMNS + 1):
            if row is None or not any(not _is_blank(c) for c in row):
                continue
            # Salt okuma modu satırları sayfa genişliğine (kolon sayısı) kadar boş hücreyle doldurur; sondaki boşlar atılır.
            cells = list(row)
            while cells and _is_blank(cells[-1]):
                cells.pop()
            rows.append(cells)
            if len(rows) > MAX_ROWS + 1:
                raise FileImportError(f"Satır sayısı sınırı aşıldı (en fazla {MAX_ROWS} veri satırı)")
        return rows
    finally:
        wb.close()


def parse_upload(filename: str, data: bytes, table_hint: Optional[str] = None) -> ImportedTable:
    """Dosya adına ve içeriğine göre CSV ya da xlsx'i ayrıştırır, kolon tiplerini çıkarır."""
    if len(data) > MAX_FILE_BYTES:
        raise FileImportError(f"Dosya boyutu sınırı aşıldı (en fazla {MAX_FILE_BYTES // (1024 * 1024)} MB)")
    if not data:
        raise FileImportError("Dosya boş")

    ext = os.path.splitext(filename or "")[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise FileImportError("Yalnız .csv ve .xlsx dosyaları desteklenir")

    if ext == ".xlsx":
        if not data.startswith(b"PK\x03\x04"):
            raise FileImportError("Dosya içeriği .xlsx biçiminde değil")
        rows = _read_xlsx_rows(data)
    else:
        rows = _read_csv_rows(data)

    if not rows:
        raise FileImportError("Dosyada veri yok")
    header, body = rows[0], rows[1:]
    if not body:
        raise FileImportError("Dosyada başlık dışında veri satırı yok")
    if len(body) > MAX_ROWS:
        raise FileImportError(f"Satır sayısı sınırı aşıldı (en fazla {MAX_ROWS} veri satırı)")

    width = len(header)
    if width == 0 or width > MAX_COLUMNS:
        raise FileImportError(f"Kolon sayısı 1 ile {MAX_COLUMNS} arasında olmalı")
    if len(body) * width > MAX_CELLS:
        raise FileImportError("Dosya çok büyük (satır × kolon sınırı aşıldı)")
    for i, row in enumerate(body, start=2):
        if len(row) > width:
            # Fazla hücreler sessizce atılmaz: veri kaybı olmaması için reddedilir.
            raise FileImportError(f"{i}. satırda başlıktan fazla hücre var")

    used: set[str] = set()
    columns: list[ImportedColumn] = []
    for idx in range(width):
        label = str(header[idx] if idx < len(header) and header[idx] is not None else "").strip()
        raw_vals = []
        for row in body:
            raw_vals.append(row[idx] if idx < len(row) else None)
        name = safe_identifier(label, used, fallback=f"kolon_{idx + 1}")
        columns.append(_infer_column(label or f"Kolon {idx + 1}", name, raw_vals))

    base_stem = os.path.splitext(os.path.basename(filename or ""))[0]
    table = safe_identifier(table_hint or base_stem, set(), fallback="veri")
    return ImportedTable(table=table, columns=columns, row_count=len(body))


# ---------------------------------------------------------------------------
# SQLite yazımı
# ---------------------------------------------------------------------------

_SQL_TYPES = {"integer": "INTEGER", "real": "REAL", "date": "TEXT", "text": "TEXT"}


def write_sqlite(path: str, table: ImportedTable) -> None:
    """Veriyi yeni bir SQLite dosyasına yazar. Kolon ve tablo adları yalnız safe_identifier çıktısıdır; değerler parametreli."""
    if os.path.exists(path):
        raise FileImportError("Hedef dosya zaten var")
    con = sqlite3.connect(path)
    try:
        cols_sql = ", ".join(f'"{c.name}" {_SQL_TYPES[c.type]}' for c in table.columns)
        con.execute(f'CREATE TABLE "{table.table}" ({cols_sql})')
        placeholders = ", ".join("?" for _ in table.columns)
        insert = f'INSERT INTO "{table.table}" VALUES ({placeholders})'
        batch: list[tuple] = []
        for i in range(table.row_count):
            batch.append(tuple(c.values[i] for c in table.columns))
            if len(batch) >= 1000:
                con.executemany(insert, batch)
                batch.clear()
        if batch:
            con.executemany(insert, batch)
        con.commit()
    finally:
        con.close()
    try:
        os.chmod(path, 0o640)
    except OSError:
        pass
