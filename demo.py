"""
PostgreSQL İndeks Mimarisi: B-Tree vs. Hash vs. İndekssiz
Yeşil Yazılım dersi için ölçüm demosu.

Aynı sentetik tabloyu üç senaryoda test eder:
  1) indekssiz   2) B-Tree indeks   3) Hash indeks
ve her senaryo için ölçer:
  - indeks oluşturma süresi ve enerjisi
  - indeks disk boyutu
  - eşitlik sorgusu  (WHERE eposta = '...')
  - aralık sorgusu   (WHERE kayit_zamani BETWEEN ... )   <- Hash bunu yapamaz
  - toplu veri ekleme (INSERT) maliyeti ve üretilen WAL (diske yazılan log)

ENERJİ NASIL ÖLÇÜLÜYOR?
  Windows'ta işlemcinin gerçek güç sayacı (Intel RAPL) programlara açık değil.
  Bu yüzden yeşil yazılım araçlarının (CodeCarbon, Cloud Carbon Footprint) da
  kullandığı CPU-zamanı modeli kullanılır:

      Enerji (J) = bu bağlantının PostgreSQL sürecinin harcadığı CPU saniyesi x (TDP / mantıksal çekirdek sayısı)

  Yalnızca bu programın PostgreSQL süreci ölçüldüğü için arka planda açık olan
  diğer programlar ve aynı sunucudaki diğer veritabanları sonucu bozmaz. Değerler TAHMİNİDİR; karşılaştırma için
  (hangisi kaç kat fazla harcıyor) güvenilirdir.

Çalıştırma:  python demo.py            (şifreyi soracaktır)
Seçenekler:  python demo.py --help
"""

import argparse
import csv
import datetime as dt
import getpass
import hashlib
import json
import os
import platform
import random
import statistics
import sys
import time
from pathlib import Path

import psutil
import psycopg2

KLASOR = Path(__file__).resolve().parent
SONUC = KLASOR / "sonuclar"
PLANLAR = SONUC / "planlar"

SENARYOLAR = [
    ("indekssiz", "İndekssiz", None),
    ("btree", "B-Tree", "btree"),
    ("hash", "Hash", "hash"),
]

# Türkiye elektrik şebekesi karbon yoğunluğu (g CO2 / kWh).
# CodeCarbon'un ülke veri setindeki Türkiye değeri (~475 g/kWh).
CO2_G_KWH = 475.0

# Aralık genişliği testi: sorgu aralığı büyüdükçe indeksin avantajı nasıl değişiyor?
# 1 saatlik aralık ana aralık testinde zaten ölçülür.
GENISLIKLER = [
    ("1gun", dt.timedelta(days=1)),
    ("1ay", dt.timedelta(days=30)),
    ("1yil", dt.timedelta(days=365)),
]


# --------------------------------------------------------------------------
#  Ölçüm yardımcıları
# --------------------------------------------------------------------------
# Ölçülen süreç: bu programın bağlandığı PostgreSQL sunucu süreci (backend).
# Yalnızca bu süreç ölçüldüğü için aynı PostgreSQL'i kullanan başka
# programlar (başka veritabanları, başka bağlantılar) sonucu bozmaz.
OLCULEN_SUREC = None


def olculen_sureci_ayarla(cur):
    global OLCULEN_SUREC
    cur.execute("SELECT pg_backend_pid()")
    OLCULEN_SUREC = psutil.Process(cur.fetchone()[0])


def pg_cpu_anlik():
    c = OLCULEN_SUREC.cpu_times()
    return c.user + c.system


def cpu_farki(once, sonra):
    return max(0.0, sonra - once)


class Olcum:
    """with Olcum(ayar) as o: ...   ->  o.sure (sn), o.cpu (sn), o.enerji (J)"""

    def __init__(self, watt_per_cekirdek):
        self.w = watt_per_cekirdek

    def __enter__(self):
        self._c0 = pg_cpu_anlik()
        self._t0 = time.perf_counter()
        return self

    def __exit__(self, *a):
        self.sure = time.perf_counter() - self._t0
        self.cpu = cpu_farki(self._c0, pg_cpu_anlik())
        self.enerji = self.cpu * self.w
        return False


# --------------------------------------------------------------------------
#  Veritabanı yardımcıları
# --------------------------------------------------------------------------
def baglan(a, db):
    con = psycopg2.connect(host=a.host, port=a.port, user=a.kullanici,
                           password=a.sifre, dbname=db, client_encoding="UTF8")
    con.autocommit = True
    return con


def veritabani_hazirla(a):
    con = baglan(a, "postgres")
    cur = con.cursor()
    cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (a.veritabani,))
    if not cur.fetchone():
        print(f"  '{a.veritabani}' veritabanı oluşturuluyor...")
        cur.execute(f'CREATE DATABASE "{a.veritabani}" ENCODING \'UTF8\' TEMPLATE template0')
    cur.execute("SHOW server_version")
    surum = cur.fetchone()[0]
    con.close()
    return surum


def oturum_ayarla(cur):
    # Adil ve ölçülebilir karşılaştırma için paralel çalışma ve JIT kapalı:
    # her sorgu tek çekirdekte çalışır, böylece CPU zamanı eksiksiz ölçülür.
    cur.execute("SET max_parallel_workers_per_gather = 0")
    cur.execute("SET max_parallel_maintenance_workers = 0")
    cur.execute("SET jit = off")
    cur.execute("SET maintenance_work_mem = '256MB'")


def kaynak_tablo_hazirla(cur, satir):
    cur.execute("SELECT to_regclass('kaynak') IS NOT NULL")
    if cur.fetchone()[0]:
        cur.execute("SELECT count(*) FROM kaynak")
        if cur.fetchone()[0] == satir:
            print(f"  Kaynak tablo hazır ({satir:,} satır), yeniden üretilmiyor.".replace(",", "."))
            return
    print(f"  {satir:,} satırlık sentetik veri üretiliyor (veri_uret.sql)...".replace(",", "."))
    sql = (KLASOR / "veri_uret.sql").read_text(encoding="utf-8")
    sql = "\n".join(s for s in sql.splitlines() if not s.lstrip().startswith("\\"))
    sql = sql.replace(":satir", str(int(satir)))
    t = time.perf_counter()
    cur.execute(sql)
    print(f"  Veri üretildi ({time.perf_counter() - t:.1f} sn).")


def tabloyu_yeniden_kur(cur):
    cur.execute("DROP TABLE IF EXISTS kullanicilar")
    cur.execute("CREATE TABLE kullanicilar AS SELECT * FROM kaynak")
    cur.execute("ALTER TABLE kullanicilar SET (autovacuum_enabled = false)")
    cur.execute("VACUUM ANALYZE kullanicilar")
    cur.execute("CHECKPOINT")


def boyut(cur, ad):
    cur.execute("SELECT pg_relation_size(%s)", (ad,))
    return cur.fetchone()[0]


def eposta(i):
    return hashlib.md5(str(i).encode()).hexdigest() + "@ornek.com"


SORGU_ESITLIK = "SELECT * FROM kullanicilar WHERE eposta = %s"
SORGU_ARALIK = ("SELECT count(*), avg(bakiye) FROM kullanicilar "
                "WHERE kayit_zamani >= %s AND kayit_zamani < %s")


def parametreler(satir, adet, tohum=7):
    r = random.Random(tohum)
    esit = [(eposta(r.randint(1, satir)),) for _ in range(adet)]
    bas = dt.datetime(2021, 1, 1)
    aralik = []
    for _ in range(adet):
        t0 = bas + dt.timedelta(seconds=r.randint(0, 5 * 365 * 24 * 3600 - 3600))
        aralik.append((t0, t0 + dt.timedelta(hours=1)))  # 1 saatlik aralık
    return esit, aralik


def genislik_parametreleri(genislik, adet, tohum=11):
    """Verinin 5 yıllık zaman aralığı içinde, verilen genişlikte rastgele aralıklar."""
    r = random.Random(tohum)
    bas = dt.datetime(2021, 1, 1)
    en_gec = 5 * 365 * 24 * 3600 - int(genislik.total_seconds())
    sonuc = []
    for _ in range(adet):
        t0 = bas + dt.timedelta(seconds=r.randint(0, en_gec))
        sonuc.append((t0, t0 + genislik))
    return sonuc


def sorgu_kosusu(cur, sql, params, hedef_sn, w):
    """Sorguyu hedef süre boyunca (en az 3 kez) tekrar tekrar çalıştırır."""
    n = 0
    with Olcum(w) as o:
        bitis = time.perf_counter() + hedef_sn
        while n < 3 or time.perf_counter() < bitis:
            cur.execute(sql, params[n % len(params)])
            cur.fetchall()
            n += 1
    return {"adet": n, "sure_sn": o.sure, "cpu_sn": o.cpu, "enerji_j": o.enerji}


def plan_al(cur, sql, param):
    cur.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + sql, param)
    j = cur.fetchone()[0][0]
    p = j["Plan"]

    def dugumler(d):
        yield d
        for c in d.get("Plans", []):
            yield from dugumler(c)

    tipler = [d["Node Type"] for d in dugumler(p)]
    erisim = next((t for t in tipler if "Scan" in t), tipler[-1])
    cur.execute("EXPLAIN (ANALYZE, BUFFERS) " + sql, param)
    metin = "\n".join(r[0] for r in cur.fetchall())
    return {
        "erisim_yontemi": erisim,
        "okunan_sayfa": p.get("Shared Hit Blocks", 0) + p.get("Shared Read Blocks", 0),
        "calisma_ms": j["Execution Time"],
    }, metin


# --------------------------------------------------------------------------
#  Ana akış
# --------------------------------------------------------------------------
def senaryo_calistir(cur, a, kod, yontem, esit_p, aralik_p, w, tekrar_no):
    sonuc = {"senaryo": kod, "tekrar": tekrar_no}

    tabloyu_yeniden_kur(cur)
    sonuc["tablo_bayt"] = boyut(cur, "kullanicilar")

    # 1) İndeks oluşturma
    for ix, kolon in (("eposta", "eposta"), ("zaman", "kayit_zamani")):
        if yontem:
            cur.execute("CHECKPOINT")
            with Olcum(w) as o:
                cur.execute(f"CREATE INDEX ix_{ix} ON kullanicilar USING {yontem} ({kolon})")
            sonuc.update({f"olusturma_{ix}_sn": o.sure, f"olusturma_{ix}_j": o.enerji,
                          f"ix_{ix}_bayt": boyut(cur, f"ix_{ix}")})
        else:
            sonuc.update({f"olusturma_{ix}_sn": 0.0, f"olusturma_{ix}_j": 0.0, f"ix_{ix}_bayt": 0})
    if yontem:
        cur.execute("ANALYZE kullanicilar")

    # 2) Sorgu planları (EXPLAIN ANALYZE BUFFERS) -- yalnızca ilk tekrarda kaydedilir
    for tur, sql, prm in (("esitlik", SORGU_ESITLIK, esit_p), ("aralik", SORGU_ARALIK, aralik_p)):
        cur.execute(sql, prm[0]); cur.fetchall()  # önbelleği ısıt
        bilgi, metin = plan_al(cur, sql, prm[0])
        sonuc[f"{tur}_erisim"] = bilgi["erisim_yontemi"]
        sonuc[f"{tur}_okunan_sayfa"] = bilgi["okunan_sayfa"]
        if tekrar_no == 1:
            (PLANLAR / f"{kod}_{tur}.txt").write_text(
                f"-- Senaryo: {kod} | Sorgu türü: {tur}\n-- {sql % tuple(repr(str(x)) for x in prm[0])}\n\n{metin}\n",
                encoding="utf-8")

    # 3) Sorgu performansı ve enerjisi
    for tur, sql, prm in (("esitlik", SORGU_ESITLIK, esit_p), ("aralik", SORGU_ARALIK, aralik_p)):
        r = sorgu_kosusu(cur, sql, prm, a.sure, w)
        sonuc[f"{tur}_adet"] = r["adet"]
        sonuc[f"{tur}_ms_sorgu"] = r["sure_sn"] * 1000 / r["adet"]
        sonuc[f"{tur}_mj_sorgu"] = r["enerji_j"] * 1000 / r["adet"]
        sonuc[f"{tur}_cpu_ms_sorgu"] = r["cpu_sn"] * 1000 / r["adet"]

    # 3b) Aralık genişliği testi (eklemeden önce, tablo hâlâ ilk boyutundayken)
    for etiket, genislik in GENISLIKLER:
        prm = genislik_parametreleri(genislik, 1000)
        cur.execute(SORGU_ARALIK, prm[0]); cur.fetchall()  # önbelleği ısıt
        bilgi, metin = plan_al(cur, SORGU_ARALIK, prm[0])
        r = sorgu_kosusu(cur, SORGU_ARALIK, prm, a.sure, w)
        sonuc[f"g{etiket}_erisim"] = bilgi["erisim_yontemi"]
        sonuc[f"g{etiket}_okunan_sayfa"] = bilgi["okunan_sayfa"]
        sonuc[f"g{etiket}_ms_sorgu"] = r["sure_sn"] * 1000 / r["adet"]
        sonuc[f"g{etiket}_mj_sorgu"] = r["enerji_j"] * 1000 / r["adet"]
        if tekrar_no == 1:
            (PLANLAR / f"{kod}_aralik_{etiket}.txt").write_text(
                f"-- Senaryo: {kod} | Aralık genişliği: {etiket}\n\n{metin}\n", encoding="utf-8")

    # 4) Toplu veri ekleme
    # WAL miktarı, PostgreSQL'in bu INSERT ifadesine özel sayacından okunur
    # (EXPLAIN ... WAL); başka bağlantıların yazdıkları karışmaz.
    cur.execute("CHECKPOINT")
    with Olcum(w) as o:
        cur.execute(f"""
            EXPLAIN (ANALYZE, TIMING OFF, WAL, FORMAT JSON)
            INSERT INTO kullanicilar
            SELECT g, md5(g::text) || '@ornek.com',
                   timestamp '2021-01-01' + random() * interval '5 years',
                   (18 + floor(random() * 63))::int, 'İstanbul',
                   round((random() * 10000)::numeric, 2)
            FROM generate_series({a.satir + 1}, {a.satir + a.ekleme}) g""")
        plan = cur.fetchone()[0][0]["Plan"]
    sonuc.update(ekleme_sn=o.sure, ekleme_cpu_sn=o.cpu, ekleme_j=o.enerji,
                 ekleme_wal_bayt=int(plan.get("WAL Bytes", 0)))
    return sonuc


def main():
    ap = argparse.ArgumentParser(description="PostgreSQL indeks enerji/performans demosu")
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--port", type=int, default=5432)
    ap.add_argument("--kullanici", default="postgres")
    ap.add_argument("--veritabani", default="indeks_demo")
    ap.add_argument("--satir", type=int, default=2_000_000, help="tablodaki satır sayısı")
    ap.add_argument("--ekleme", type=int, default=200_000, help="eklenecek satır sayısı")
    ap.add_argument("--tekrar", type=int, default=3, help="her senaryo kaç kez tekrarlansın")
    ap.add_argument("--sure", type=float, default=4.0, help="her sorgu testi kaç saniye sürsün")
    ap.add_argument("--tdp", type=float, default=45.0,
                    help="işlemcinin TDP değeri (W). i7-12700H için 45 W")
    a = ap.parse_args()
    a.sifre = os.environ.get("PGPASSWORD") or getpass.getpass(
        f"PostgreSQL '{a.kullanici}' kullanıcısının şifresi: ")

    SONUC.mkdir(exist_ok=True)
    PLANLAR.mkdir(exist_ok=True)

    cekirdek = psutil.cpu_count(logical=True)
    w = a.tdp / cekirdek
    print("\n=== PostgreSQL İndeks Demosu: B-Tree vs. Hash vs. İndekssiz ===")
    try:
        surum = veritabani_hazirla(a)
    except psycopg2.OperationalError as e:
        print("\nBağlantı kurulamadı. Şifre veya port yanlış olabilir.\n", e)
        sys.exit(1)
    print(f"  PostgreSQL {surum} | {platform.processor() or platform.machine()} | "
          f"{cekirdek} mantıksal çekirdek | TDP {a.tdp:g} W -> {w:.2f} W/çekirdek")

    con = baglan(a, a.veritabani)
    cur = con.cursor()
    oturum_ayarla(cur)
    olculen_sureci_ayarla(cur)
    kaynak_tablo_hazirla(cur, a.satir)
    esit_p, aralik_p = parametreler(a.satir, 50_000)

    ham = []
    for t in range(1, a.tekrar + 1):
        for kod, ad, yontem in SENARYOLAR:
            print(f"\n[Tekrar {t}/{a.tekrar}] Senaryo: {ad}")
            s = senaryo_calistir(cur, a, kod, yontem, esit_p, aralik_p, w, t)
            print(f"   eşitlik: {s['esitlik_ms_sorgu']:.3f} ms/sorgu ({s['esitlik_erisim']})"
                  f" | aralık: {s['aralik_ms_sorgu']:.3f} ms/sorgu ({s['aralik_erisim']})"
                  f" | ekleme: {s['ekleme_sn']:.2f} sn")
            ham.append(s)

    cur.execute("DROP TABLE IF EXISTS kullanicilar")
    con.close()

    # Ham ölçümler
    with open(SONUC / "ham_olcumler.csv", "w", newline="", encoding="utf-8-sig") as f:
        yaz = csv.DictWriter(f, fieldnames=list(ham[0].keys()), delimiter=";")
        yaz.writeheader()
        yaz.writerows(ham)

    # Medyan özet
    ozet = {"ayarlar": {"satir": a.satir, "ekleme": a.ekleme, "tekrar": a.tekrar,
                        "sorgu_testi_sn": a.sure, "tdp_w": a.tdp, "cekirdek": cekirdek,
                        "co2_g_kwh": CO2_G_KWH, "postgresql": surum,
                        "tarih": dt.datetime.now().isoformat(timespec="seconds")},
            "senaryolar": {}}
    for kod, ad, _ in SENARYOLAR:
        satirlar = [h for h in ham if h["senaryo"] == kod]
        m = {"ad": ad}
        for k, v in satirlar[0].items():
            if k in ("senaryo", "tekrar"):
                continue
            if isinstance(v, (int, float)):
                m[k] = statistics.median(h[k] for h in satirlar)
            else:
                m[k] = v
        ozet["senaryolar"][kod] = m
    (SONUC / "ozet.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nHam ölçümler : {SONUC / 'ham_olcumler.csv'}")
    print(f"Özet         : {SONUC / 'ozet.json'}")

    import grafikler
    grafikler.hepsini_ciz(ozet)


if __name__ == "__main__":
    main()
