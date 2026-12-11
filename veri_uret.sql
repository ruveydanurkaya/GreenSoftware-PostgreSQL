-- =====================================================================
--  Sentetik veri üretme kodu
--  "PostgreSQL İndeks Mimarisi: B-Tree vs. Hash vs. İndekssiz"
--
--  Tamamen sahte (sentetik) bir "kullanicilar" tablosu üretir.
--  Gerçek kişisel veri içermez. setseed() sayesinde her çalıştırmada
--  aynı veri üretilir (tekrarlanabilir deney).
--
--  psql ile tek başına çalıştırmak için:
--     psql -U postgres -d indeks_demo -v satir=2000000 -f veri_uret.sql
--  demo.py bu dosyayı kendisi okur ve :satir yerine satır sayısını koyar.
-- =====================================================================

DROP TABLE IF EXISTS kaynak;

SELECT setseed(0.42);

CREATE TABLE kaynak AS
SELECT
    g                                                         AS id,
    md5(g::text) || '@ornek.com'                              AS eposta,       -- 42 karakterlik benzersiz metin anahtarı
    timestamp '2021-01-01' + random() * interval '5 years'    AS kayit_zamani, -- 2021-2025 arası rastgele zaman
    (18 + floor(random() * 63))::int                          AS yas,
    (ARRAY['İstanbul','Ankara','İzmir','Bursa',
           'Antalya','Konya','Adana','Trabzon'])[1 + floor(random() * 8)::int] AS sehir,
    round((random() * 10000)::numeric, 2)                     AS bakiye
FROM generate_series(1, :satir) AS g;

ANALYZE kaynak;
