# -*- coding: utf-8 -*-
"""
NLQ Kademe 1 - Ana Motor (kural tabanlı, LLM yok)

Desteklenen kalıplar:
  "En çok satan 5 ürün"          -> Top-N (yön: çok/az/yüksek/düşük ...)
  "Ürüne göre toplam satış"      -> gruplu toplam (en fazla GROUP_TOTAL_LIMIT satır)

Türkçe soru -> (başarılıysa) JSON plan, (başarısızsa) kullanıcıya gösterilecek açıklama.

table_profiles/relationships parametreleri çağıran tarafça
/api/analyze/{conn_id}/results çıktısından getirilip buraya GEÇİRİLMELİDİR
(bu modül kendi başına DB'ye gitmez). Planın çalıştırılması çağıranın işidir ve
mevcut /api/query/run yolundan geçer.
"""
from .intent_patterns import detect_top_n, detect_group_total
from .slot_filler import fill_slots
from .plan_builder import build_top_n_plan

# Soru anlaşılamadığında kullanıcıya gösterilen yardım metni; örnek kalıplar önerilir.
FALLBACK_MESSAGE = (
    "Bu soruyu anlayamadım. Şu kalıplardan birini deneyebilirsiniz:\n"
    "  • \"En çok satan 5 ürün\"\n"
    "  • \"En düşük stoklu 10 ürün\"\n"
    "  • \"Ürüne göre toplam satış\""
)

GROUPED_TOP_N_MESSAGE = (
    "\"Kategoriye göre en çok satan 3 ürün\" gibi gruplu Top-N soruları henüz desteklenmiyor; "
    "yanlış sonuç göstermemek için bu soru çalıştırılmadı. Gruplu toplam için "
    "\"Kategoriye göre toplam satış\" kalıbını deneyebilirsiniz."
)


class NLQResult:
    """NLQ işleminin sonucu. success True ise plan ve explanation dolu olur; değilse message kullanıcıya gösterilecek açıklamayı taşır."""
    __slots__ = ("success", "plan", "message", "intent", "slots", "explanation")

    def __init__(self, success, plan=None, message=None, intent=None, slots=None, explanation=None):
        """Sonuç nesnesini alanlarıyla oluşturur. Alanların hepsi isteğe bağlıdır (varsayılan None)."""
        self.success = success
        self.plan = plan
        self.message = message
        self.intent = intent
        self.slots = slots
        self.explanation = explanation


def _explain(intent, slots, grouped):
    """Kullanıcıya hangi tablo ve kolonun kullanıldığını gösteren kısa Türkçe açıklama üretir."""
    dim = f"{slots.dimension_schema + '.' if slots.dimension_schema else ''}{slots.dimension_table}.{slots.dimension_display_col}"
    met = f"{slots.metric_schema + '.' if slots.metric_schema else ''}{slots.metric_table}.{slots.metric_col}"
    hops = len(slots.join_path) if slots.join_path else 0
    birlesim = "tek tablo" if hops == 0 else f"{hops} adım birleştirme"
    if grouped:
        baslik = f"Gruplu toplam (en fazla {intent.n} satır)"
    else:
        baslik = f"En {'çok' if intent.direction == 'DESC' else 'az'} {intent.n} kayıt"
    return f"{baslik}. Boyut: {dim} · Ölçü (toplam): {met} · {birlesim}."


def process_question(text, table_profiles, relationships, conn_id):
    """
    Ana giriş noktası. Tek soru -> NLQResult.
    conn_id: hedef bağlantı kimliği (plan içine yazılır).
    """
    intent = detect_top_n(text)
    if intent is not None and intent.group_hint:
        # Gruplu Top-N desteklenmiyor. Ignore edip düz Top-N göstermek yanlış sonuç olurdu.
        return NLQResult(success=False, message=GROUPED_TOP_N_MESSAGE, intent=intent)
    is_grouped = False
    if intent is None:
        intent = detect_group_total(text)
        is_grouped = intent is not None
    if intent is None:
        return NLQResult(success=False, message=FALLBACK_MESSAGE)

    slots = fill_slots(intent, table_profiles, relationships)
    if slots is None:
        # Niyet anlaşıldı ama şemada eşleşme yoksa açıklamalı bir hata mesajı döner.
        return NLQResult(
            success=False,
            message=FALLBACK_MESSAGE + f"\n\n(Soru anlaşıldı ama \"{intent.dimension_hint}\" / "
                                        f"\"{intent.metric_hint}\" şemadaki tablo ve kolonlarla eşleştirilemedi. "
                                        f"Tabloları 'Analiz' ile taradığınızdan emin olun.)",
            intent=intent,
        )

    plan = build_top_n_plan(intent, slots, conn_id)
    return NLQResult(success=True, plan=plan, intent=intent, slots=slots,
                     explanation=_explain(intent, slots, grouped=is_grouped))
