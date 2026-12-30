# Native dashboard filtreleri — tasarım notu

Durum: uygulandı (Aşama 1-3: tekil seçim, veri seti bağlı widget'lar, tarih aralığı, çoklu seçim; canlıda 2026-12-14). §1-10 ilk taslaktır, gerçekleşen davranış için §11-13. Tarih: 2026-12-14. Kaynak: Superset karşılaştırması (`task.md` 🔜, `backlog.md`). Bu not kod yazmadan önce kapsamı ve kararları sabitler.

## 1. Amaç

Dashboard'da tek bir filtre (ör. bölge, tarih aralığı) seçildiğinde, filtrenin bağlı olduğu widget'lar aynı koşulla yeniden hesaplanır. Gösterim modunda izleyici filtreyi değiştirebilir; düzenleme modunda editör filtre tanımlar ve widget'lara bağlar.

## 2. Mevcut durum (kod doğrulaması)

- Widget verisi `fetchWidgetData` ile çekiliyor. Sorgu 500 satır örnek (`sample: 500`) alıyor ve **toplama istemci tarafında** yapılıyor (`app.js`, `agg`). Yani KPI ve grafik toplamları tüm tablo değil, en fazla 500 satır üzerinden hesaplanıyor. Bu kod içinde de belgelenmiş bir sınır, ama filtre bunu ağırlaştırır: filtre sonrası örnek küçülür ve toplam yanlış çıkabilir.
- Sorgu API'si `filters` kabul ediyor (`FilterDef`: `table`, `column`, `operator`, `value`, `value2`). Değerler parametre olarak gidiyor (SQL enjeksiyonu yok), operatörler whitelist'ten geçiyor.
- Önbellek anahtarı SQL metni ve parametrelerden üretiliyor (`query_executor._make_cache_key`). Filtre değişince SQL ve parametre değişir, dolayısıyla eski sonuç yanlışlıkla dönmez.
- Dashboard kaydında widget'lar `objects` JSON'unda; widget veri ayarı `query_id` alanında JSON metni olarak tutuluyor. Yeni alan için şema değişikliği gerekebilir.

## 3. Ön koşul (filtreden önce yapılmalı)

**SQL tarafında toplama.** Widget toplamları `GROUP BY` ile veritabanında hesaplanmalı, 500 satır örneğinden değil. Bu olmadan filtre sonuçları güvenilir değildir. Backend'de `group_by` ve toplama desteği zaten var (`QueryRequest.group_by`, dataset tarafında kullanılıyor); widget yolunun bunu kullanacak şekilde değiştirilmesi gerekiyor. Ayrı PR olarak yapılmalı ve mevcut KPI/grafik sonuçlarının kaynak sorguyla eşleştiği testle doğrulanmalı (Faz 2.5 ilkesi).

## 4. Kapsam (ilk sürüm — MVP)

- Dashboard başına en fazla **5 filtre**.
- Filtre türleri: **tekil seçim** (select) ve **tarih aralığı** (date_range). Çoklu seçim ikinci sürüm.
- Her filtre tek bir kolona (bir veri seti/tablo) bağlı.
- Filtre çubuğu düzenleme ve gösterim modunda üstte görünür; gösterimde değer değiştirilebilir, düzenlemede yalnız tanım yapılır.
- Filtre değerleri kaydedilmez; sayfa her açıldığında varsayılan (boş = filtre yok) ile başlar. Kalıcı varsayılan ikinci sürüm.
- Çapraz filtreleme (grafiğe tıklayınca diğerlerini filtrelemek) **ikinci sürüm**. MVP'de drill-to-detail zaten var.

Kapsam dışı: filtrelerin ölçü (measure) düzeyinde çalışması (semantik katman, Faz 2), zamanlanmış raporlarda filtre.

## 5. Veri modeli

**Dashboard filtreleri:** `dashboards` tablosuna `filters_json TEXT` (varsayılan `'[]'`), `add_column_if_missing` ile eklenir (mevcut migration yöntemi). Her filtre:

```json
{ "id": "f1", "label": "Bölge", "type": "select",
  "source": { "conn_id": "...", "table": "satis", "column": "bolge" } }
```

Tarih aralığı filtresinde `type: "date_range"`.

**Widget bağlaması:** Widget'ın veri ayarına (`query_id` JSON'u) `filterBindings` eklenir:

```json
{ "conn_id": "...", "table": "satis", "labelCol": "bolge", "valueCol": "tutar",
  "agg": "sum", "filterBindings": { "f1": "bolge" } }
```

Bağlama, filtrenin kolonunun widget'ın tablosunda olması gerekir; değilse bağlama atlanır ve widget'ta uyarı görünür (hata değil).

## 6. Davranış

1. Gösterimde kullanıcı filtre değerini seçer.
2. Her widget için, bağlı olduğu ve değeri dolu filtreler `FilterDef` olarak sorguya eklenir (`table` = widget'ın tablosu, `column` = bağlı kolon).
3. Tarih aralığı: `>=` ve `<=` (iki koşul). Tekil seçim: `=`; birden çok değer gerekirse `IN` (ikinci sürüm).
4. Filtre değerleri sorguda parametre olarak gider; önbellek anahtarı değiştiği için her kombinasyon ayrı önbelleğe girer.
5. Sorgular paralel çalışır; filtre değişince yalnız bağlı widget'lar yenilenir.
6. Filtre seçenekleri (select) için bir `DISTINCT` sorgu (en fazla 200 değer). Bu sorgu da RLS ve yetki kurallarından geçer.

## 7. Güvenlik ve yetki

- Filtre yalnız WHERE koşulu ekler; erişimi genişletemez. Satır bazlı yetki (RLS) sunucuda sorgu seviyesinde uygulanmaya devam eder; filtre ona eklenir, onu atlamaz.
- Filtre tanımını (dashboard düzenleme) yalnız editör ve admin yapabilir; viewer değer seçebilir.
- Filtre kolonu, widget'ın bağlı olduğu bağlantıda ve tabloda olmalı; sunucu bunu sorgu sırasında zaten doğrular (bilinmeyen kolon 400).
- Paylaşılan bağlantılarda (`use` izni) filtre seçenekleri yalnız izinli tablodan gelir.

## 8. Test planı

- Birim (JS): bağlama → `FilterDef` dönüşümü; kolon yoksa bağlamanın atlanması; tarih aralığı iki koşul üretmesi.
- Backend: `sql_builder` ile tarih aralığı ve tekil seçim WHERE üretimi; geçersiz operatör reddi (mevcut testler genişletilir).
- Doğruluk: filtreli KPI toplamı, aynı koşulla doğrudan SQL sonucuyla eşleşmeli (ön koşuldan sonra).
- Tarayıcı (e2e, yerel): filtre değişince yalnız bağlı widget'ların değeri değişir; gösterimde filtre çubuğu görünür, düzenlemede tanım yapılabilir; viewer tanım yapamaz.
- Mevcut gösterim, XLSX, drill-down ve güvenlik testleri çalışmaya devam eder.

## 9. Aşamalar

| Aşama | İçerik | Boyut | Bağımlılık |
|---|---|---|---|
| 0 | Widget toplamlarını SQL `GROUP BY` ile yap; doğruluk testi | M | yok |
| 1 | Filtre modeli (`filters_json`), tekil seçim, düzenleme UI'ı, gösterim çubuğu | M | 0 |
| 2 | Tarih aralığı filtresi | S | 1 |
| 3 | Filtre seçeneklerini (DISTINCT) getiren uç nokta ve önbellek | S | 1 |
| 4 | Çapraz filtreleme (grafik tıklama) | M | 1, 3 |

## 10. Karar bekleyen konular

1. **Varsayılan kapsam:** Filtre yalnız açıkça bağlanan widget'ları mı etkiler (önerim: evet, açık bağlama), yoksa aynı tablodaki tüm widget'ları mı?
2. **Çapraz filtreleme MVP'de mi?** Önerim: hayır, aşama 4.
3. **Aşama 0 önceliği:** Önce SQL toplama düzeltmesi (önerim: evet, filtre öncesi zorunlu). Bu tek başına mevcut KPI doğruluğunu da iyileştirir.
4. **Filtre değerlerinin kalıcılığı:** MVP'de yok (önerim); istenirse ikinci sürüm.

## 11. Uygulama notu — Aşama 1 (2026-12-14)

Bu bölüm gerçekleşen hali ve tasarımdan sapmaları kayda geçirir.

- **Yapılan:** `dashboards.filters_json` kolonu (migration), API'de `filters` alanı (en fazla 5, benzersiz kimlik, yalnız `select` türü), düzenleme modunda filtre tanımı (bağlantı > tablo > kolon), widget ayarında "Dashboard filtreleri" bağlama kutuları, gösterim modunda filtre çubuğu (seçenekler DISTINCT, en fazla 200 değer), dashboard JSON dışa/içe aktarımında filtreler.
- **Sapma 1 — bağlama biçimi:** `filterBindings` alanı `{f1: <kolon>}` yerine `{f1: true}` olarak tutulur. Filtrenin kolonu her zaman kendi kaynak kolonudur; widget ile aynı bağlantı ve tablo şartı aranır (`canBindFilter`). Kolon-eşleme UI'ı ikinci sürüme bırakıldı.
- **Sapma 2 — veri seti bağlı widget'lar:** Veri setiyle çalışan widget'lar MVP'de bağlanamaz (tablo kaynağı istemci tarafında bilinmiyor). Kutu devre dışı ve nedeni yazılı gösterilir.
- **Sapma 3 — geri al:** Filtre tanımı değişiklikleri Ctrl+Z geçmişine girmez (geçmiş yalnız widget nesnelerini izler). Widget bağlama değişiklikleri geçmişe girer.
- **Sorgu:** Aktif filtre koşulları `resolveQueryBase` üzerinden `filters` listesine eklenir (kayıtlı ayara yazılmaz). Bu sayede KPI/grafik toplama, tablo ve drill-down aynı koşulu kullanır.
- **Doğrulama:** `tests/frontend/widget_filters.test.js` (10), `tests/frontend/dashboard_io_filters.test.js` (7), `tests/unit/test_dashboard_filters.py` (7); e2e: gösterimde filtre seçimi (yalnız bağlı KPI değişir, "Tümü" ile geri döner) ve düzenlemede tanım + bağlama + kaydetme.
- **Kalan (Aşama 2+):** tarih aralığı filtresi, çoklu seçim, veri seti bağlı widget'lar, çapraz filtreleme, filtre değerlerinin kalıcılığı.

### Güncelleme — veri seti bağlı widget'lar (PR #51)

Sapma 2 kapandı: veri setiyle çalışan widget'lar da bağlanabilir. Widget ayarı seçilen veri setinin `datasetSource` (`conn_id` + `base_table`) bilgisini taşır; `canBindFilter` filtre kaynağını bununla karşılaştırır. Koşullar `POST /api/datasets/{id}/run` gövdesindeki `filters` alanıyla gider (en fazla 5; tablo veri setinin ana tablosu olmalı; sunucu RLS koşullarını bunların arkasına ekler). Eski veri seti widget'larında `datasetSource` yoksa veri seti yeniden seçilene kadar bağlama kutusu pasif kalır. Filtre yalnız veri setinin ana tablosundaki kolonlara uygulanır (join tabloları değil).

## 12. Uygulama notu — Aşama 2: tarih aralığı (2026-12-14)

- **Yapılan:** Filtre türü `date_range` (API `type: "select" | "date_range"`, dışa/içe aktarım tür korur, bilinmeyen tür reddedilir). Düzenlemede filtre kartında "Tür" seçicisi (Tekil seçim / Tarih aralığı); tür değişince o filtrenin aktif değeri sıfırlanır. Gösterim çubuğunda iki `<input type="date">` (başlangıç – bitiş), DISTINCT sorgusu çalıştırılmaz.
- **Değer ve koşul:** Aktif değer `{from, to}` (`YYYY-MM-DD`, ikisi de isteğe bağlı). `buildFilterDefs` her uç için ayrı koşul üretir: `kolon >= from` ve `kolon < ertesi_gün(to)`. Geçersiz tarih (ör. `2024-02-30`) ve nesne olmayan değer yok sayılır.
- **Sapma — bitiş ucu `<=` değil `< ertesi gün`:** Tasarım `<=` öneriyordu; ancak kolon zaman damgalıysa `<= '2024-01-20'` o günün 00:00'dan sonraki kayıtlarını dışarıda bırakır. `< '2024-01-21'` hem tarih hem zaman damgası kolonlarında bitiş gününü tam kapsar. Ertesi gün UTC üzerinden hesaplanır (saat dilimi kayması olmaz; artık yıl ve ay/yıl sınırları testlidir).
- **Sınır:** Kaynak kolonun tarih/zaman türünde olması kullanıcı sorumluluğundadır; tür denetimi yapılmaz. Metin olarak saklanan ISO biçimli tarihler (`YYYY-MM-DD ...`) sözlük sırasıyla doğru çalışır; farklı biçimler (`GG.AA.YYYY`) çalışmaz. Hızlı ön ayarlar (son 7 gün, bu ay) ve göreli aralıklar yapılmadı.
- **Doğrulama:** `tests/frontend/widget_filters.test.js` (19; `nextDay` ve `date_range` 6 yeni), `tests/frontend/dashboard_io_filters.test.js` (9), `tests/unit/test_dashboard_filters.py` (8). e2e (yerel): zaman damgalı 300 satırda aralık, yalnız başlangıç, yalnız bitiş ve temizleme toplamları SQLite'tan bağımsız hesapla eşleşti; bağsız KPI değişmedi; düzenleyicide tür seçimi kaydedildi (`type: date_range`).
- **Kalan:** çoklu seçim, çapraz filtreleme (Aşama 4), filtre değerlerinin kalıcılığı, join tablosu kolonlarında filtre, tarih ön ayarları.

## 13. Uygulama notu — Çoklu seçim (2026-12-14)

- **Yapılan:** Filtre türü `multi_select` (API, dışa/içe aktarım, düzenleyicide "Çoklu seçim"). Gösterimde açılır kutu (`<details>`) içinde onay kutuları; özet "Tümü" ya da "N seçili". Dışına tıklayınca kapanır. Seçenekler tekil seçimle aynı DISTINCT kaynağından gelir (en fazla 200).
- **Değer ve koşul:** Aktif değer seçili değerler dizisi. `buildFilterDefs` tek bir `kolon IN (...)` koşulu üretir; boş dizi, dizi olmayan değer ve null/boş öğeler yok sayılır (IN listesi NULL kabul etmez). Sayısal `0` korunur.
- **Veri seti sınırı:** `POST /api/datasets/{id}/run` filtre üst sınırı 5'ten 10'a çıkarıldı: 5 dashboard filtresi olabilir ve tarih aralığı filtresi 2 koşul üretir (5 sınırı, 3 tarih filtresi bağlı bir veri seti widget'ında 422 verirdi).
- **Sınır:** Çok sayıda değer seçilirse IN listesi uzar (en çok 200 değer; MSSQL parametre sınırı 2100'ün altında). Seçenek listesinde arama kutusu yok.
- **Doğrulama:** `widget_filters.test.js` (23), `dashboard_io_filters.test.js` (10), `test_dashboard_filters.py` (9), `test_dataset_run.py` sınır testi (10 geçer / 11 reddedilir). e2e (yerel): manuel ve veri seti bağlı KPI'lar tek seçim, iki seçim, bir çıkarma ve hepsini kaldırma adımlarında doğru toplamı verdi; bağsız KPI değişmedi. Önceki select, tarih aralığı ve editör e2e'leri regresyonsuz.
- **Kalan:** çapraz filtreleme (Aşama 4), filtre değerlerinin kalıcılığı, join tablosu kolonlarında filtre, tarih ön ayarları.

## 14. Uygulama notu — Çapraz filtreleme, Aşama 4 (2026-12-30)

- Gösterim modunda grafik etiketine tıklanınca, etiket kolonu (`labelCol`) ile aynı bağlantı/tablo/kolondaki `select` veya `multi_select` filtresi bulunur (`WidgetQuery.findCrossFilter`) ve değeri değişir. `date_range` çapraz filtrelenmez.
- `select`: aynı değere tekrar tıklayınca filtre temizlenir. `multi_select`: değer varsa çıkarılır, yoksa eklenir; liste boşalırsa filtre kalkar. ECharts etiketi her zaman metin olduğundan, seçenekler yüklüyse sayısal tür korunur (`matchFilterOption`).
- Eski davranış (ham satır penceresi, `openDrillDetail`) şu durumlarda sürer: Shift+tık, eşleşen filtre yok ya da düzenleme modu.
- Filtre çubuğuna aktif filtre varken "Filtreleri temizle" düğmesi eklendi.
- Testler: `tests/frontend/cross_filter.test.js` (10). Tarayıcı e2e doğrulaması yapılmadı.
