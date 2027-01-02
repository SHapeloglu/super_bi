# -*- coding: utf-8 -*-
"""
NLQ kural kalıpları ve /api/nlq/plan uç noktası testleri (LLM yok).

Çalıştırma: cd <repo> && venv/bin/python -m pytest -q tests/unit/test_nlq_rules.py
"""
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import nlq as nlq_api
from app.deps import get_current_user, get_repo, get_store
from app.models.schemas import QueryRunRequest
from app.services.nlq.intent_patterns import detect_group_total, detect_top_n
from app.services.nlq.nlq_engine import GROUPED_TOP_N_MESSAGE, process_question
from tests.unit.test_nlq_contract import _analyze_profiles, _relationships


# --- kalıp tanıma -----------------------------------------------------------

def test_gruplu_toplam_yonlendirme_ve_limit():
    intent = detect_group_total("Ürüne göre toplam satış")
    assert intent is not None
    assert intent.dimension_hint == "Ürün"
    assert intent.metric_hint == "satış"
    assert intent.direction == "DESC"
    assert intent.n == 100


def test_gruplu_toplam_ek_ve_noktalama():
    assert detect_group_total("kategoriye göre toplam stok?").dimension_hint == "kategori"
    assert detect_group_total("Tedarikçiye göre toplam maliyet.").dimension_hint == "Tedarikçi"


def test_gruplu_toplam_gerekmeyen_sorularda_none():
    assert detect_group_total("toplam satış") is None
    assert detect_group_total("ürüne göre satış") is None
    assert detect_group_total("merhaba") is None


def test_top_n_kalibi_degismedi():
    intent = detect_top_n("en çok satan 5 ürün")
    assert intent is not None and intent.n == 5 and intent.direction == "DESC"


# --- motor ------------------------------------------------------------------

def test_gruplu_top_n_reddedilir_sessiz_yanlis_sonuc_yok():
    sonuc = process_question("Kategoriye göre en çok satan 3 ürün", _analyze_profiles(), _relationships(), "c1")
    assert not sonuc.success
    assert sonuc.message == GROUPED_TOP_N_MESSAGE


def test_gruplu_toplam_plani_ve_aciklamasi():
    sonuc = process_question("Ürüne göre toplam satış", _analyze_profiles(), _relationships(), "c1")
    assert sonuc.success, sonuc.message
    assert sonuc.plan["group_by"] == ["Name"]
    assert sonuc.plan["sample"] == 100
    assert sonuc.plan["order_by"] == ["-linetotal_toplam"]
    assert "Gruplu toplam" in sonuc.explanation
    assert "Sales.SalesOrderDetail.LineTotal" in sonuc.explanation


def test_anlasilmayan_soru_acik_mesaj():
    sonuc = process_question("bana bir şiir yaz", _analyze_profiles(), _relationships(), "c1")
    assert not sonuc.success
    assert "anlayamadım" in sonuc.message


def test_tablo_eslesmezse_acik_mesaj():
    sonuc = process_question("Müşteriye göre toplam ciro", _analyze_profiles(), _relationships(), "c1")
    assert not sonuc.success
    assert "eşleştirilemedi" in sonuc.message


# --- uç nokta ---------------------------------------------------------------

class _Repo:
    def get(self, conn_id):
        return SimpleNamespace(conn_id=conn_id, db_type="postgresql", owner_id="u1")


def _client(monkeypatch, profiles=None, relationships=None, raise_404=False):
    def fake_analysis(conn_id, current, repo, store):
        if raise_404:
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail="Bağlantı bulunamadı")
        return {"profiles": profiles if profiles is not None else _analyze_profiles_api(),
                "relationships": relationships if relationships is not None else _rels_api()}
    monkeypatch.setattr(nlq_api, "get_analysis_results", fake_analysis)

    app = FastAPI()
    app.include_router(nlq_api.router, prefix="/api/nlq")
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(user_id="u1", role="viewer")
    app.dependency_overrides[get_repo] = lambda: _Repo()
    app.dependency_overrides[get_store] = lambda: None
    return TestClient(app)


def _analyze_profiles_api():
    """get_analysis_results çıktısı biçiminde profiller (normalize edilmemiş)."""
    return [
        {"table_name": p["table_name"], "row_count": p["row_count"],
         "grain_columns": p["grain_columns"], "columns": p["columns"], "analyzed_at": p["analyzed_at"]}
        for p in _analyze_profiles()
    ]


def _rels_api():
    return [{**r, "verified": True} for r in _relationships()]


def test_uc_nokta_plan_doner_ve_sql_uretir(monkeypatch):
    client = _client(monkeypatch)
    r = client.post("/api/nlq/plan", json={"conn_id": "c1", "question": "en çok satan 5 ürün"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["success"] is True
    assert "_meta" not in body["plan"]
    QueryRunRequest(**body["plan"])  # çalıştırma şemasına uyar
    assert body["plan"]["sample"] == 5
    assert "LIMIT 5" in body["sql"]
    assert "SUM(LineTotal)" in body["sql"]


def test_uc_nokta_anlasilmayan_soru_200_ve_success_false(monkeypatch):
    client = _client(monkeypatch)
    r = client.post("/api/nlq/plan", json={"conn_id": "c1", "question": "selam nasılsın"})
    assert r.status_code == 200
    assert r.json()["success"] is False
    assert "anlayamadım" in r.json()["message"]


def test_uc_nokta_analiz_yoksa_acik_mesaj(monkeypatch):
    client = _client(monkeypatch, profiles=[])
    r = client.post("/api/nlq/plan", json={"conn_id": "c1", "question": "en çok satan 5 ürün"})
    assert r.json()["success"] is False
    assert "analiz" in r.json()["message"].lower()


def test_uc_nokta_baskasinin_baglantisi_404(monkeypatch):
    client = _client(monkeypatch, raise_404=True)
    r = client.post("/api/nlq/plan", json={"conn_id": "baska", "question": "en çok satan 5 ürün"})
    assert r.status_code == 404


def test_uc_nokta_cikarimsal_iliski_join_icin_kullanilmaz(monkeypatch):
    # confidence < 1.0 ilişki yoksa iki tablo arasında join yolu bulunamaz ve kullanıcıya açıklama döner.
    zayif = [{**r, "confidence": 0.7, "source": "inferred"} for r in _rels_api()]
    client = _client(monkeypatch, relationships=zayif)
    r = client.post("/api/nlq/plan", json={"conn_id": "c1", "question": "en çok satan 5 ürün"})
    assert r.json()["success"] is False


def test_uc_nokta_bos_soru_reddedilir(monkeypatch):
    client = _client(monkeypatch)
    r = client.post("/api/nlq/plan", json={"conn_id": "c1", "question": ""})
    assert r.status_code == 422
