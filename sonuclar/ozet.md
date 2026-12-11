# Ölçüm Sonuçları — PostgreSQL İndeks Mimarisi

- Tablo: **2.000.000 satır** sentetik `kullanicilar` tablosu (veri_uret.sql)
- PostgreSQL 17.10, 20 mantıksal çekirdek, TDP 45 W
- Her değer **3 tekrarın medyanı**; sorgu testleri 4 sn boyunca tekrarlandı
- Paralel sorgu ve JIT kapalı (her sorgu tek çekirdek — adil karşılaştırma)
- Enerji = bu bağlantının PostgreSQL sürecinin CPU süresi × (TDP / çekirdek sayısı) → **tahmini** değer
- CO₂ = enerji × 475 g/kWh (Türkiye şebeke ortalaması)
- Tarih: 2026-12-11T10:19:59

## Ana tablo

| Ölçüt | İndekssiz | B-Tree | Hash |
|---|---:|---:|---:|
| Eşitlik sorgusu — erişim yöntemi | Seq Scan | Index Scan | Index Scan |
| Eşitlik sorgusu — süre (ms/sorgu) | 603,239 | 0,218 | 0,195 |
| Eşitlik sorgusu — enerji (mJ/sorgu) | 1.200,335 | 0,336 | 0,314 |
| Eşitlik sorgusu — okunan sayfa | 26.688 | 5 | 2 |
| Aralık sorgusu — erişim yöntemi | Seq Scan | Bitmap Heap Scan | Seq Scan |
| Aralık sorgusu — süre (ms/sorgu) | 579,439 | 0,789 | 512,391 |
| Aralık sorgusu — enerji (mJ/sorgu) | 1.135,045 | 1,413 | 1.050,293 |
| Aralık sorgusu — okunan sayfa | 26.688 | 49 | 26.688 |
| eposta indeksi boyutu (MB) | 0,0 | 129,5 | 64,0 |
| kayit_zamani indeksi boyutu (MB) | 0,0 | 42,9 | 64,0 |
| eposta indeksi oluşturma (sn / J) | 0,00 / 0,0 | 5,16 / 8,9 | 8,90 / 16,8 |
| kayit_zamani indeksi oluşturma (sn / J) | 0,00 / 0,0 | 2,81 / 5,3 | 8,96 / 16,9 |
| 200.000 satır ekleme — süre (sn) | 1,85 | 13,89 | 5,72 |
| 200.000 satır ekleme — enerji (J) | 3,4 | 25,1 | 10,3 |
| 200.000 satır ekleme — WAL (MB) | 25,2 | 245,6 | 113,7 |

## Yorumlanmış bulgular

- **Eşitlik sorgusu:** B-Tree indekssizden **2.763 kat** hızlı, **3.575 kat** az enerji; Hash **3.087 kat** hızlı, **3.819 kat** az enerji.
- **Aralık sorgusu:** B-Tree indekssizden **734 kat** hızlı. Hash indeks aralık sorgusunda **kullanılamıyor** (erişim: Seq Scan) → indekssiz ile aynı maliyet.
- **Disk alanı:** eposta (uzun metin) için Hash 64 MB, B-Tree 129 MB. kayit_zamani için Hash 64 MB, B-Tree 43 MB.
- **Yazma maliyeti:** 200.000 satır eklerken iki indeks enerjiyi B-Tree'de **7,4 kat**, Hash'te **3,0 kat** artırıyor; diske yazılan WAL B-Tree'de 9,8 kat, Hash'te 4,5 kat.
- **Başabaş noktası (eşitlik sorgusu):** eposta indeksinin kurulum enerjisi B-Tree'de ~**7**, Hash'te ~**14** sorguda geri ödeniyor.
- **Ölçek örneği:** 1 milyon eşitlik sorgusu ≈ indekssiz 158,4 g CO₂, B-Tree 0,04 g CO₂, Hash 0,04 g CO₂ (enerji: 333,43 / 0,093 / 0,087 Wh).
