# Ölçüm Sonuçları — PostgreSQL İndeks Mimarisi

- Tablo: **2.000.000 satır** sentetik `kullanicilar` tablosu (veri_uret.sql)
- PostgreSQL 18.3, 16 mantıksal çekirdek, TDP 45 W
- Her değer **3 tekrarın medyanı**; sorgu testleri 4 sn boyunca tekrarlandı
- Paralel sorgu ve JIT kapalı (her sorgu tek çekirdek — adil karşılaştırma)
- Enerji = bu bağlantının PostgreSQL sürecinin CPU süresi × (TDP / çekirdek sayısı) → **tahmini** değer
- CO₂ = enerji × 475 g/kWh (Türkiye şebeke ortalaması)
- Tarih: 2026-12-11T16:18:52

## Ana tablo

| Ölçüt | İndekssiz | B-Tree | Hash |
|---|---:|---:|---:|
| Eşitlik sorgusu — erişim yöntemi | Seq Scan | Index Scan | Index Scan |
| Eşitlik sorgusu — süre (ms/sorgu) | 531,975 | 0,137 | 0,119 |
| Eşitlik sorgusu — enerji (mJ/sorgu) | 1.054,688 | 0,312 | 0,259 |
| Eşitlik sorgusu — okunan sayfa | 26.713 | 5 | 2 |
| Aralık sorgusu — erişim yöntemi | Seq Scan | Bitmap Heap Scan | Seq Scan |
| Aralık sorgusu — süre (ms/sorgu) | 533,192 | 0,732 | 635,058 |
| Aralık sorgusu — enerji (mJ/sorgu) | 1.005,249 | 1,046 | 1.192,801 |
| Aralık sorgusu — okunan sayfa | 26.713 | 49 | 26.713 |
| eposta indeksi boyutu (MB) | 0,0 | 129,5 | 64,0 |
| kayit_zamani indeksi boyutu (MB) | 0,0 | 42,9 | 64,0 |
| eposta indeksi oluşturma (sn / J) | 0,00 / 0,0 | 33,11 / 86,1 | 8,31 / 18,5 |
| kayit_zamani indeksi oluşturma (sn / J) | 0,00 / 0,0 | 3,92 / 7,8 | 7,46 / 18,0 |
| 200.000 satır ekleme — süre (sn) | 3,26 | 21,68 | 7,81 |
| 200.000 satır ekleme — enerji (J) | 8,7 | 52,5 | 18,4 |
| 200.000 satır ekleme — WAL (MB) | 25,2 | 245,7 | 113,7 |

## Yorumlanmış bulgular

- **Eşitlik sorgusu:** B-Tree indekssizden **3.873 kat** hızlı, **3.376 kat** az enerji; Hash **4.473 kat** hızlı, **4.077 kat** az enerji.
- **Aralık sorgusu:** B-Tree indekssizden **729 kat** hızlı. Hash indeks aralık sorgusunda **kullanılamıyor** (erişim: Seq Scan) → indekssiz ile aynı maliyet.
- **Disk alanı:** eposta (uzun metin) için Hash 64 MB, B-Tree 129 MB. kayit_zamani için Hash 64 MB, B-Tree 43 MB.
- **Yazma maliyeti:** 200.000 satır eklerken iki indeks enerjiyi B-Tree'de **6,0 kat**, Hash'te **2,1 kat** artırıyor; diske yazılan WAL B-Tree'de 9,7 kat, Hash'te 4,5 kat.
- **Başabaş noktası, yalnız kurulum:** eposta indeksinin kurulum enerjisi B-Tree'de ~**82**, Hash'te ~**18** eşitlik sorgusunda geri ödeniyor.
- **Başabaş noktası, kurulum + yazma:** 200.000 satır eklemenin ek enerjisi de sayılırsa B-Tree'de ~**123**, Hash'te ~**27** sorgu gerekiyor (ek yazma enerjisi iki indeksin toplamıdır, yani üst sınırdır).
- **Ölçek örneği:** 1 milyon eşitlik sorgusu ≈ indekssiz 139,2 g CO₂, B-Tree 0,04 g CO₂, Hash 0,03 g CO₂ (enerji: 292,97 / 0,087 / 0,072 Wh).

## Aralık genişliği testi

| Aralık | İndekssiz (ms) | B-Tree (ms) | B-Tree erişimi | Hash (ms) |
|---|---:|---:|---|---:|
| 1 saat | 533,19 | 0,73 | Bitmap Heap Scan | 635,06 |
| 1 gün | 476,33 | 10,51 | Bitmap Heap Scan | 640,26 |
| 1 ay | 458,54 | 314,81 | Bitmap Heap Scan | 624,56 |
| 1 yıl | 606,80 | 473,10 | Bitmap Heap Scan | 713,33 |
