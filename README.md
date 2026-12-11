# PostgreSQL İndeks Mimarisi: B-Tree vs. Hash vs. İndekssiz

**Yeşil Yazılım dersi projesi.** Aynı veritabanı tablosunda üç senaryoyu karşılaştırır:
indekssiz, B-Tree indeks ve Hash indeks. Her senaryo için hem performansı (süre) hem de
yeşil yazılım ölçütlerini ölçer: enerji, CO₂, disk alanı ve diske yazılan veri miktarı.

## Ne ölçülüyor?

| Test | Sorgu | Neden önemli? |
|---|---|---|
| Eşitlik sorgusu | `WHERE eposta = '...'` | B-Tree ve Hash'in ikisi de kullanılabilir |
| Aralık sorgusu | `WHERE kayit_zamani >= ... AND < ...` (1 saat) | **Hash kullanılamaz**, yalnızca B-Tree işe yarar |
| Aralık genişliği | Aynı aralık sorgusu 1 saat, 1 gün, 1 ay, 1 yıl | İndeksin avantajı ne zaman kayboluyor? |
| İndeks oluşturma | `CREATE INDEX ... USING btree / hash` | İndeksin bir defalık enerji maliyeti |
| İndeks boyutu | `pg_relation_size` | Ek disk alanı, yani depolama enerjisi |
| Toplu ekleme | 200.000 satır `INSERT` | İndeks her yazmayı pahalılaştırır (enerji + WAL) |
| Başabaş noktası | (Kurulum + ek yazma enerjisi) / sorgu başına tasarruf | İndeks kaç sorguda kendini geri öder? |

## Enerji nasıl ölçülüyor?

Windows'ta işlemcinin gerçek güç sayacı (Intel RAPL) programlara açık değil. Bu yüzden
yeşil yazılım araçlarının (CodeCarbon, Cloud Carbon Footprint) da kullandığı **CPU-zamanı modeli** kullanılır:

```
Enerji (J) = bu programın bağlandığı PostgreSQL sürecinin harcadığı CPU saniyesi × (TDP / mantıksal çekirdek sayısı)
CO₂ (g)    = Enerji (kWh) × 475 g/kWh   (Türkiye şebeke ortalaması)
```

- Yalnızca bu programın PostgreSQL süreci ölçülür. Arka plandaki diğer programlar ve aynı sunucudaki diğer veritabanları sonucu bozmaz. Diske yazılan WAL miktarı da PostgreSQL’in INSERT ifadesine özel sayacından (`EXPLAIN (ANALYZE, WAL)`) okunur.
- Paralel sorgu ve JIT kapatılır: her sorgu tek çekirdekte çalışır ve CPU zamanı eksiksiz ölçülür.
- Her senaryo 3 kez tekrarlanır ve **medyan** alınır.
- Değerler **tahminidir**. "Hangisi kaç kat fazla harcıyor" karşılaştırması için güvenilirdir.

## Çalıştırma (Windows)

Gerekenler: **PostgreSQL** (14 veya üstü) ve **Python 3.9+**.

1. Bu klasördeki **`calistir.bat`** dosyasına çift tıklayın.
2. PostgreSQL `postgres` kullanıcısının şifresini yazın.
3. 8–15 dakika bekleyin. Sonuçlar oluşur:
   - `sonuclar/ozet.md`: tüm sayılar ve yorumlar
   - `sonuclar/ham_olcumler.csv`: her tekrarın ham verisi (Excel'de açılır)
   - `sonuclar/planlar/*.txt`: PostgreSQL'in sorgu planları (`EXPLAIN ANALYZE BUFFERS`)
   - `grafikler/*.png`: sunum grafikleri

Komut satırından ayar değiştirmek için:

```
python demo.py --satir 5000000 --tekrar 5 --tdp 45
```

| Seçenek | Varsayılan | Anlamı |
|---|---|---|
| `--satir` | 2.000.000 | Tablodaki satır sayısı |
| `--ekleme` | 200.000 | Ekleme testinde eklenecek satır |
| `--tekrar` | 3 | Her senaryonun tekrar sayısı |
| `--sure` | 4 | Her sorgu testinin süresi (sn) |
| `--tdp` | 45 | İşlemcinin TDP değeri (W). Kendi işlemcinize göre değiştirin |
| `--port`, `--kullanici` | 5432, postgres | Bağlantı bilgileri |

## Sentetik veri

`veri_uret.sql` tamamen sahte bir `kullanicilar` tablosu üretir (id, eposta, kayit_zamani, yas, sehir, bakiye).
Gerçek kişisel veri yoktur. `setseed()` sayesinde her çalıştırmada aynı veri üretilir, yani deney tekrarlanabilir.
Tek başına da çalıştırılabilir:

```
psql -U postgres -d indeks_demo -v satir=2000000 -f veri_uret.sql
```

## Dosyalar

| Dosya | Görevi |
|---|---|
| `veri_uret.sql` | Sentetik veri üretme kodu |
| `demo.py` | Testleri çalıştırır, ölçer, sonuçları kaydeder |
| `grafikler.py` | Grafikleri ve özet tabloyu üretir (`python grafikler.py` ile tek başına da çalışır) |
| `calistir.bat` | Tek tıkla kurulum ve çalıştırma |
