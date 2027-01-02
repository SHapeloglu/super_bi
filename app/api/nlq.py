"""
/api/nlq — Türkçe soruyu mevcut sorgu planına çevirir (LLM yok, kural tabanlı).

  POST /api/nlq/plan  {conn_id, question} -> {success, message, explanation?, sql?, plan?}

Bu endpoint SORGU ÇALIŞTIRMAZ. Dönen 'plan', istemci tarafından mevcut
POST /api/query/run ile çalıştırılır; böylece bağlantı sahiplik kontrolü,
önbellek, geçmiş ve rol kuralları Sorgu Oluşturucu ile aynı yoldan geçer.

Plan yalnız bağlantının analiz sonuçlarındaki (FK ile doğrulanmış) ilişkilerle
birleştirilir; çıkarımsal (confidence < 1.0) ilişkiler join için kullanılmaz.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.api.analyze import get_analysis_results
from app.db.sqlite_store import SQLiteStore
from app.deps import get_current_user, get_repo, get_store
from app.core.repository import ConnectionRepository
from app.models.schemas import QueryRunRequest
from app.services.nlq.nlq_engine import process_question
from app.services.sql_builder import sql_builder

router = APIRouter()

# Yalnız FK kısıtıyla doğrulanmış ilişkiler join'e girer (confidence 1.0). Sezgisel ilişkiler yanlış satır çoğaltabilir.
MIN_JOIN_CONFIDENCE = 1.0


class NlqPlanRequest(BaseModel):
    """Türkçe soru isteği. conn_id analizi yapılmış bir bağlantı olmalıdır."""
    conn_id:  str = Field(min_length=1, max_length=64)
    question: str = Field(min_length=1, max_length=300)


@router.post("/plan")
def plan_question(
    body:    NlqPlanRequest,
    current                       = Depends(get_current_user),
    repo:    ConnectionRepository = Depends(get_repo),
    store:   SQLiteStore          = Depends(get_store),
):
    """
    Soruyu plana çevirir. Bağlantı başkasına aitse get_analysis_results 404 döner (varlık sızmaz).
    Anlaşılmayan soruda success=False ve kullanıcıya gösterilecek bir message döner; bu bir hata değildir.
    """
    analysis = get_analysis_results(body.conn_id, current, repo, store)
    profiles = analysis["profiles"]
    if not profiles:
        return {
            "success": False,
            "message": "Bu bağlantı için analiz sonucu yok. Önce Bağlantılar bölümünden tabloları analiz edin.",
        }

    relationships = [r for r in analysis["relationships"] if r["confidence"] >= MIN_JOIN_CONFIDENCE]
    result = process_question(body.question, profiles, relationships, body.conn_id)
    if not result.success:
        return {"success": False, "message": result.message}

    # Plan, çalıştırmadan önce mevcut istek şemasından geçirilir; şekil hatası burada 400 olur.
    plan = result.plan
    run_fields = {k: v for k, v in plan.items() if k != "_meta"}
    try:
        query = QueryRunRequest(**run_fields)
        meta = repo.get(body.conn_id)  # sahiplik get_analysis_results içinde zaten doğrulandı
        if meta is None:
            raise HTTPException(status_code=404, detail="Bağlantı bulunamadı")
        sql, _ = sql_builder.build(
            base_table=query.base_table,
            fields=query.fields,
            joins=query.joins,
            filters=query.filters,
            group_by=query.group_by,
            order_by=query.order_by,
            limit=query.sample,
            offset=0,
            calculated_fields=query.calculated_fields,
            formula_only_columns=query.formula_only_columns,
            db_type=meta.db_type,
            schema=query.schema_name,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {
        "success": True,
        "message": result.explanation,
        "sql":     sql.replace("\\:", ":"),
        "plan":    run_fields,
    }
