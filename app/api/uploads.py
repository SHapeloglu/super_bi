"""
/api/uploads — Excel (.xlsx) ya da CSV dosyasını veri setine dönüştürülebilecek bir bağlantıya çevirir.

Yükleme bir SQLite dosyası üretir (bkz. app/services/file_import.py) ve bunu, DATALENS_SQLITE_ROOT altındaki
_uploads/ klasörüne yazar. Ardından bu dosya için, sahibi yükleyen kullanıcı olan bir SQLite bağlantısı kaydedilir.
Böylece veri seti, grafik, SBX, satır bazlı güvenlik ve paylaşım mevcut bağlantı akışıyla çalışır; ayrı bir yol yoktur.

Yetki: admin ve editor (veri seti oluşturabilen roller). Dosya yalnız uygulamanın kendi ürettiği SQLite'tır;
kullanıcı hiçbir yol belirtmez, sunucu yolu üretir. Bağlantı SQLite kurallarıyla salt okunur açılır.
"""
import logging
import os
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.core.connector_registry import ConnectorRegistry
from app.core.repository import ConnectionMeta, ConnectionRepository
from app.core.sqlite_policy import SQLitePolicyError, _sqlite_root
from app.deps import get_registry, get_repo, require_role
from app.services.file_import import MAX_FILE_BYTES, FileImportError, parse_upload, write_sqlite

router = APIRouter()
log = logging.getLogger(__name__)

UPLOAD_SUBDIR = "_uploads"


def _upload_dir() -> str:
    """Yüklenen SQLite dosyalarının klasörü. DATALENS_SQLITE_ROOT tanımlı değilse yükleme kapalıdır."""
    root = _sqlite_root()
    if root is None:
        raise HTTPException(status_code=503,
                            detail="Dosya yükleme kapalı (DATALENS_SQLITE_ROOT tanımlı değil)")
    path = os.path.join(root, UPLOAD_SUBDIR)
    os.makedirs(path, mode=0o750, exist_ok=True)
    return path


@router.post("", status_code=201)
def upload_file(
    file:     UploadFile = File(...),
    current                = Depends(require_role("admin", "editor")),
    registry: ConnectorRegistry    = Depends(get_registry),
    repo:     ConnectionRepository = Depends(get_repo),
):
    """
    .csv ya da .xlsx dosyasını yükler. Dönüş: bağlantı kimliği (conn_id), veri seti için tablo adı, satır sayısı,
    kolonlar (temiz ad, özgün başlık, tip) ve ilk birkaç satır. Veri seti oluşturmak için bu conn_id ve tablo
    adı POST /api/datasets'e verilir. Hata: biçim/sınır sorunu 422, boyut 413, yükleme kapalıysa 503.
    """
    upload_dir = _upload_dir()

    # Sınırın bir fazlasını okuyup aşımı tespit ederiz; tüm dosya belleğe alınmaz.
    data = file.file.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise HTTPException(status_code=413,
                            detail=f"Dosya boyutu sınırı aşıldı (en fazla {MAX_FILE_BYTES // (1024 * 1024)} MB)")

    try:
        table = parse_upload(file.filename or "", data)
    except FileImportError as e:
        raise HTTPException(status_code=422, detail=str(e))

    conn_id = str(uuid.uuid4())[:8]
    rel_path = os.path.join(UPLOAD_SUBDIR, f"{conn_id}.sqlite")
    abs_path = os.path.join(upload_dir, f"{conn_id}.sqlite")
    try:
        write_sqlite(abs_path, table)
    except (FileImportError, OSError) as e:
        log.warning("Yükleme SQLite yazımı başarısız: %s", e)
        raise HTTPException(status_code=500, detail="Dosya veri tabanına dönüştürülemedi")

    try:
        engine = registry.get_engine(conn_id, "sqlite", {"database": rel_path})
        ok, msg = registry.test_connection(engine)
    except SQLitePolicyError as e:
        _discard(registry, conn_id, abs_path)
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        log.warning("Yüklenen dosyaya bağlanılamadı: %s", e)
        _discard(registry, conn_id, abs_path)
        raise HTTPException(status_code=500, detail="Yüklenen dosyaya bağlanılamadı")
    if not ok:
        _discard(registry, conn_id, abs_path)
        raise HTTPException(status_code=500, detail="Yüklenen dosyaya bağlanılamadı")

    display_name = os.path.basename(file.filename or "yuklenen")[:120]
    repo.save(ConnectionMeta(
        conn_id=conn_id, owner_id=current.user_id, db_type="sqlite",
        host="", database=rel_path, name=display_name,
    ))

    return {
        "conn_id":   conn_id,
        "name":      display_name,
        "table":     table.table,
        "row_count": table.row_count,
        "columns":   [{"name": c.name, "label": c.label, "type": c.type} for c in table.columns],
        "sample":    table.sample(),
        "msg":       "Dosya yüklendi — bu bağlantı ve tablo ile veri seti oluşturabilirsiniz",
    }


def _discard(registry: ConnectorRegistry, conn_id: str, abs_path: str) -> None:
    """Kayıt tamamlanamadığında engine'i kapatır ve yarım kalan dosyayı siler."""
    registry.remove_engine(conn_id)
    try:
        os.remove(abs_path)
    except OSError:
        pass
