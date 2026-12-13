"""
Ölçüm sonuçlarından (sonuclar/ozet.json) sunum grafikleri ve özet tablo üretir.
Tek başına da çalışır:  python grafikler.py
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

KLASOR = Path(__file__).resolve().parent
SONUC = KLASOR / "sonuclar"
GRAFIK = KLASOR / "grafikler"

# Sabit kategorik renkler: her senaryo her grafikte aynı renkte
RENK = {"indekssiz": "#257de0", "btree": "#f47230", "hash": "#00b894"}
AD = {"indekssiz": "İndekssiz", "btree": "B-Tree", "hash": "Hash"}
METIN, IKINCIL, IZGARA = "#191919", "#666666", "#e6e6e6"

ERISIM_TR = {
    "Seq Scan": "tüm tabloyu tarar",
    "Index Scan": "indeksle bulur",
    "Index Only Scan": "indeksle bulur",
    "Bitmap Heap Scan": "indeksle bulur",
    "Bitmap Index Scan": "indeksle bulur",
}

plt.rcParams.update({
    "font.family": ["Segoe UI", "DejaVu Sans"],
    "font.size": 12,
    "axes.edgecolor": IKINCIL,
    "axes.labelcolor": METIN,
    "xtick.color": METIN,
    "ytick.color": IKINCIL,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.titleweight": "bold",
    "axes.titlesize": 14,
    "figure.dpi": 150,
})


def tr(x, basamak=2):
    """Türkçe sayı biçimi: 1.234,56"""
    s = f"{x:,.{basamak}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def akilli(x):
    if x == 0:
        return "0"
    if abs(x) >= 100:
        return tr(x, 0)
    if abs(x) >= 1:
        return tr(x, 1)
    if abs(x) >= 0.01:
        return tr(x, 2)
    return tr(x, 4)


def cubuk(ax, kodlar, degerler, birim, alt_yazilar=None):
    x = range(len(kodlar))
    ax.bar(x, degerler, width=0.6, color=[RENK[k] for k in kodlar],
           edgecolor="white", linewidth=2, zorder=3)
    ust = max(degerler) if max(degerler) > 0 else 1
    for i, v in enumerate(degerler):
        ax.text(i, v + ust * 0.02, f"{akilli(v)} {birim}", ha="center", va="bottom",
                color=METIN, fontsize=12, fontweight="bold")
    etiket = [AD[k] + (f"\n({alt_yazilar[i]})" if alt_yazilar else "") for i, k in enumerate(kodlar)]
    ax.set_xticks(list(x), etiket)
    ax.set_ylim(0, ust * 1.18)
    ax.grid(axis="y", color=IZGARA, zorder=0)
    ax.tick_params(axis="x", length=0)


def kaydet(fig, ad, not_metni=None):
    if not_metni:
        fig.text(0.01, 0.01, not_metni, fontsize=9, color=IKINCIL, ha="left", va="bottom")
    fig.tight_layout(rect=(0, 0.04 if not_metni else 0, 1, 1))
    fig.savefig(GRAFIK / ad, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def kat(a, b):
    return a / b if b else float("inf")


def hepsini_ciz(ozet):
    GRAFIK.mkdir(exist_ok=True)
    S = ozet["senaryolar"]
    A = ozet["ayarlar"]
    K = ["indekssiz", "btree", "hash"]
    satir_txt = tr(A["satir"], 0)
    olcum_notu = (f"{satir_txt} satır | PostgreSQL {A['postgresql']} | {A['tekrar']} tekrarın medyanı | "
                  f"Enerji = PostgreSQL CPU süresi × (TDP {A['tdp_w']:g} W / {A['cekirdek']} çekirdek) — tahmini")

    # --- 1-2) Eşitlik ve aralık sorgusu: süre + enerji
    for no, tur, baslik, ornek in (
        (1, "esitlik", "Eşitlik sorgusu", "WHERE eposta = '...'"),
        (2, "aralik", "Aralık sorgusu", "WHERE kayit_zamani 1 saatlik aralıkta"),
    ):
        alt = [ERISIM_TR.get(S[k][f"{tur}_erisim"], S[k][f"{tur}_erisim"]) for k in K]
        fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 5.2))
        cubuk(a1, K, [S[k][f"{tur}_ms_sorgu"] for k in K], "ms", alt)
        a1.set_title("Sorgu başına süre (ms) — düşük daha iyi", loc="left")
        cubuk(a2, K, [S[k][f"{tur}_mj_sorgu"] for k in K], "mJ", alt)
        a2.set_title("Sorgu başına enerji (mJ) — düşük daha iyi", loc="left")
        fig.suptitle(f"{baslik}:  {ornek}", fontsize=16, fontweight="bold", x=0.01, ha="left", color=METIN)
        kaydet(fig, f"grafik{no}_{tur}_sorgusu.png", olcum_notu)

    # --- 3) İndeks boyutu
    mb = lambda b: b / 1024 / 1024  # noqa: E731
    fig, ax = plt.subplots(figsize=(10, 5.2))
    kolonlar = [("ix_eposta_bayt", "eposta (metin, 42 karakter)"), ("ix_zaman_bayt", "kayit_zamani (tarih-saat)")]
    gen = 0.36
    for j, k in enumerate(["btree", "hash"]):
        vals = [mb(S[k][c]) for c, _ in kolonlar]
        xs = [i + (j - 0.5) * gen for i in range(len(kolonlar))]
        ax.bar(xs, vals, width=gen, color=RENK[k], label=AD[k], edgecolor="white", linewidth=2, zorder=3)
        for xx, v in zip(xs, vals):
            ax.text(xx, v * 1.02, f"{tr(v, 0)} MB", ha="center", va="bottom", fontweight="bold", color=METIN)
    ax.set_xticks(range(len(kolonlar)), [ad for _, ad in kolonlar])
    ax.set_ylabel("İndeks boyutu (MB)")
    ax.set_ylim(0, max(mb(S[k][c]) for k in ("btree", "hash") for c, _ in kolonlar) * 1.18)
    ax.grid(axis="y", color=IZGARA, zorder=0)
    ax.tick_params(axis="x", length=0)
    ax.legend(frameon=False, loc="upper right")
    ax.set_title(f"İndekslerin kapladığı ek disk alanı   (tablonun kendisi: {tr(mb(S['indekssiz']['tablo_bayt']), 0)} MB)",
                 loc="left")
    kaydet(fig, "grafik3_indeks_boyutu.png", olcum_notu)

    # --- 4) Toplu ekleme maliyeti
    fig, axs = plt.subplots(1, 3, figsize=(15, 5.2))
    cubuk(axs[0], K, [S[k]["ekleme_sn"] for k in K], "sn")
    axs[0].set_title("Süre (sn)", loc="left")
    cubuk(axs[1], K, [S[k]["ekleme_j"] for k in K], "J")
    axs[1].set_title("Enerji (J)", loc="left")
    cubuk(axs[2], K, [mb(S[k]["ekleme_wal_bayt"]) for k in K], "MB")
    axs[2].set_title("Diske yazılan WAL günlüğü (MB)", loc="left")
    fig.suptitle(f"{tr(A['ekleme'], 0)} satırlık toplu ekleme (INSERT): indeks yazmayı pahalılaştırır",
                 fontsize=16, fontweight="bold", x=0.01, ha="left", color=METIN)
    kaydet(fig, "grafik4_ekleme_maliyeti.png", olcum_notu)

    # --- 5) İndeks oluşturma maliyeti
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 5.2))
    for ax, alan, birim, bas in ((a1, "sn", "sn", "Oluşturma süresi (sn)"), (a2, "j", "J", "Oluşturma enerjisi (J)")):
        for j, k in enumerate(["btree", "hash"]):
            vals = [S[k][f"olusturma_eposta_{alan}"], S[k][f"olusturma_zaman_{alan}"]]
            xs = [i + (j - 0.5) * gen for i in range(2)]
            ax.bar(xs, vals, width=gen, color=RENK[k], label=AD[k], edgecolor="white", linewidth=2, zorder=3)
            for xx, v in zip(xs, vals):
                ax.text(xx, v * 1.02, f"{akilli(v)} {birim}", ha="center", va="bottom", fontweight="bold", color=METIN)
        ax.set_xticks(range(2), ["eposta indeksi", "kayit_zamani indeksi"])
        ax.grid(axis="y", color=IZGARA, zorder=0)
        ax.tick_params(axis="x", length=0)
        ax.set_title(bas, loc="left")
    a1.legend(frameon=False, loc="upper left")
    fig.suptitle("İndeksin bir defalık kurulum maliyeti", fontsize=16, fontweight="bold", x=0.01, ha="left", color=METIN)
    kaydet(fig, "grafik5_indeks_olusturma.png", olcum_notu)

    # --- 6) Başabaş noktası (eşitlik sorgusu)
    # İki hesap yapılır:
    #   yalnız kurulum : eposta indeksini oluşturma enerjisi
    #   kurulum+yazma  : buna A['ekleme'] satır eklerken harcanan EK enerji de eklenir.
    # Ek yazma enerjisi iki indeksin (eposta + kayit_zamani) toplamıdır, yani
    # yalnızca eposta indeksi için bir ÜST SINIRDIR.
    e0 = S["indekssiz"]["esitlik_mj_sorgu"] / 1000  # J/sorgu
    basabas, basabas_kurulum, sabit = {}, {}, {}
    for k in ("btree", "hash"):
        ek = S[k]["esitlik_mj_sorgu"] / 1000
        kur = S[k]["olusturma_eposta_j"]
        sabit[k] = kur + max(0.0, S[k]["ekleme_j"] - S["indekssiz"]["ekleme_j"])
        basabas_kurulum[k] = kur / (e0 - ek) if e0 > ek else float("inf")
        basabas[k] = sabit[k] / (e0 - ek) if e0 > ek else float("inf")
    sonlu = [v for v in basabas.values() if v != float("inf")]
    xmax = max(max(sonlu, default=0) * 2, 10)
    fig, ax = plt.subplots(figsize=(11, 5.6))
    xs = [xmax * i / 200 for i in range(201)]
    ax.plot(xs, [e0 * x for x in xs], color=RENK["indekssiz"], lw=2, label="İndekssiz")
    for k in ("btree", "hash"):
        ek = S[k]["esitlik_mj_sorgu"] / 1000
        ax.plot(xs, [sabit[k] + ek * x for x in xs], color=RENK[k], lw=2,
                label=f"{AD[k]} (kurulum + yazma maliyeti)")
        b = basabas[k]
        if b != float("inf") and b <= xmax:
            ax.plot([b], [e0 * b], "o", ms=9, color=RENK[k], mec="white", mew=2, zorder=5)
    ymax = e0 * xmax
    for k, b in basabas.items():  # her başabaş noktasının hemen sağ altına etiket
        if b != float("inf") and b <= xmax:
            ax.text(b + xmax * 0.015, e0 * b - ymax * 0.02, f"{AD[k]} başabaş: ~{tr(b, 0)} sorgu",
                    fontsize=12, fontweight="bold", color=METIN, ha="left", va="top")
    x_not = xmax * 0.62
    ust_cizgi = max(sabit.values())
    ax.text(x_not, (ust_cizgi + e0 * x_not) / 2,
            "Başabaş noktasından sonra\nindeks her sorguda enerji kazandırır",
            fontsize=12, color=IKINCIL, ha="left", va="center")
    ax.set_xlabel("Çalıştırılan eşitlik sorgusu sayısı")
    ax.set_ylabel("Toplam enerji (J)")
    ax.set_xlim(0, xmax)
    ax.set_ylim(0, None)
    ax.grid(color=IZGARA)
    ax.legend(frameon=False, loc="upper left")
    ax.set_title(f"İndeks, kurulum + {tr(A['ekleme'], 0)} satır yazma enerjisini kaç aramada geri öder?",
                 loc="left")
    kaydet(fig, "grafik6_basabas_noktasi.png", olcum_notu)

    genislik_grafigi(ozet, olcum_notu)
    ozet_md_yaz(ozet, basabas, basabas_kurulum)
    sunum_grafikleri(ozet, basabas, sabit)
    print(f"Grafikler    : {GRAFIK}")
    print(f"Özet tablo   : {SONUC / 'ozet.md'}")


def sade_cubuk(dosya, degerler, birim):
    """Sunum için sade grafik: tek ölçüm, üç çubuk, büyük etiketler, eksen yok."""
    K = ["indekssiz", "btree", "hash"]
    fig, ax = plt.subplots(figsize=(13, 4.4))
    ust = max(degerler) or 1
    ax.bar(range(3), degerler, width=0.55, color=[RENK[k] for k in K], zorder=3)
    for i, v in enumerate(degerler):
        ax.text(i, v + ust * 0.03, f"{akilli(v)} {birim}", ha="center", va="bottom",
                fontsize=24, fontweight="bold", color=METIN)
    ax.set_xticks(range(3), [AD[k] for k in K], fontsize=22, color=METIN)
    ax.set_ylim(0, ust * 1.25)
    ax.set_yticks([])
    ax.spines[["left", "top", "right"]].set_visible(False)
    ax.tick_params(axis="x", length=0, pad=10)
    fig.tight_layout()
    fig.savefig(GRAFIK / dosya, facecolor="white")
    plt.close(fig)


GENISLIK = [("aralik", "1 saat"), ("g1gun", "1 gün"), ("g1ay", "1 ay"), ("g1yil", "1 yıl")]


def genislik_var(S):
    """Eski ozet.json dosyalarında aralık genişliği testi yoktur."""
    return all(f"{on}_ms_sorgu" in S[k] for k in S for on, _ in GENISLIK)


def genislik_grafigi(ozet, olcum_notu):
    S = ozet["senaryolar"]
    if not genislik_var(S):
        return
    K = ["indekssiz", "btree", "hash"]
    for dosya, boyut_, not_ in (("grafik7_aralik_genisligi.png", (13, 5.6), olcum_notu),
                                ("sunum_genislik.png", (13, 4.4), None)):
        fig, ax = plt.subplots(figsize=boyut_)
        gen = 0.27
        for j, k in enumerate(K):
            vals = [S[k][f"{on}_ms_sorgu"] for on, _ in GENISLIK]
            xs = [i + (j - 1) * gen for i in range(len(GENISLIK))]
            ax.bar(xs, vals, width=gen, color=RENK[k], label=AD[k], edgecolor="white", linewidth=1, zorder=3)
            for xx, v in zip(xs, vals):
                ax.text(xx, v * 1.12, akilli(v), ha="center", va="bottom", fontsize=11,
                        fontweight="bold", color=METIN)
        ax.set_yscale("log")
        # alt sınır 0,1 ms: çubuk boyları yanıltmasın; etiketler düz sayı olsun
        ax.set_ylim(0.1, ax.get_ylim()[1] * 6)
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}".replace(".", ",")))
        ax.set_xticks(range(len(GENISLIK)), [ad for _, ad in GENISLIK], fontsize=14)
        ax.set_ylabel("Sorgu süresi, ms (logaritmik)")
        ax.grid(axis="y", color=IZGARA, zorder=0)
        ax.tick_params(axis="x", length=0)
        ax.legend(frameon=False, loc="upper left", ncol=3)
        ax.set_title("Sorgu aralığı büyüdükçe indeksin avantajı", loc="left")
        kaydet(fig, dosya, not_)


def disk_grafigi(S):
    """Her senaryonun toplam disk kullanımı: tablo + iki indeks (yığılmış çubuk)."""
    K = ["indekssiz", "btree", "hash"]
    mb = lambda b: b / 1024 / 1024  # noqa: E731
    parcalar = [("tablo_bayt", "Tablo", "#bdbdbd"),
                ("ix_eposta_bayt", "eposta indeksi", "#5b4b8a"),
                ("ix_zaman_bayt", "kayit_zamani indeksi", "#c9a227")]
    fig, ax = plt.subplots(figsize=(13, 5.2))
    alt = [0.0, 0.0, 0.0]
    for alan, etiket, renk in parcalar:
        vals = [mb(S[k][alan]) for k in K]
        ax.bar(range(3), vals, bottom=alt, width=0.55, color=renk, label=etiket,
               edgecolor="white", linewidth=2, zorder=3)
        for i, v in enumerate(vals):
            if v > 0:
                ax.text(i, alt[i] + v / 2, f"{tr(v, 0)} MB", ha="center", va="center", fontsize=15,
                        fontweight="bold", color="white" if renk == "#5b4b8a" else METIN)
        alt = [x + v for x, v in zip(alt, vals)]
    for i, toplam in enumerate(alt):
        ax.text(i, toplam + max(alt) * 0.02, f"Toplam {tr(toplam, 0)} MB", ha="center", va="bottom",
                fontsize=20, fontweight="bold", color=METIN)
    ax.set_xticks(range(3), [AD[k] for k in K], fontsize=22, color=METIN)
    ax.set_ylim(0, max(alt) * 1.15)
    ax.set_yticks([])
    ax.spines[["left", "top", "right"]].set_visible(False)
    ax.tick_params(axis="x", length=0, pad=10)
    ax.legend(frameon=False, loc="center left", bbox_to_anchor=(1.0, 0.5), fontsize=15)
    fig.tight_layout()
    fig.savefig(GRAFIK / "sunum_disk.png", facecolor="white", bbox_inches="tight")
    plt.close(fig)


def sunum_grafikleri(ozet, basabas, sabit):
    S = ozet["senaryolar"]
    K = ["indekssiz", "btree", "hash"]
    sade_cubuk("sunum_arama.png", [S[k]["esitlik_ms_sorgu"] for k in K], "ms")
    sade_cubuk("sunum_aralik.png", [S[k]["aralik_ms_sorgu"] for k in K], "ms")
    sade_cubuk("sunum_ekleme.png", [S[k]["ekleme_sn"] for k in K], "sn")
    disk_grafigi(S)

    # Başabaş: sade çizgi grafiği
    e0 = S["indekssiz"]["esitlik_mj_sorgu"] / 1000
    sonlu = [v for v in basabas.values() if v != float("inf")]
    xmax = max(max(sonlu, default=0) * 2, 10)
    xs = [xmax * i / 100 for i in range(101)]
    fig, ax = plt.subplots(figsize=(13, 4.4))
    ax.plot(xs, [e0 * x for x in xs], color=RENK["indekssiz"], lw=4)
    ax.text(xmax * 0.97, e0 * xmax * 0.97, "İndekssiz", ha="right", va="bottom", fontsize=22,
            fontweight="bold", color=METIN)
    for k in ("btree", "hash"):
        kur = sabit[k]
        ek = S[k]["esitlik_mj_sorgu"] / 1000
        ax.plot(xs, [kur + ek * x for x in xs], color=RENK[k], lw=4)
        # alttaki çizginin etiketi çizginin altına yazılır, böylece iki etiket çakışmaz
        altta = sabit[k] < max(sabit.values())
        ax.text(xmax * 0.99, kur + ek * xmax + e0 * xmax * (-0.02 if altta else 0.02), AD[k],
                ha="right", va="top" if altta else "bottom",
                fontsize=22, fontweight="bold", color=METIN)
        b = basabas[k]
        if b != float("inf"):
            ax.plot([b], [e0 * b], "o", ms=16, color=RENK[k], mec="white", mew=3, zorder=5)
    ax.set_xlim(0, xmax)
    ax.set_ylim(0, e0 * xmax * 1.08)
    ax.set_xlabel("Arama sayısı", fontsize=20, color=METIN)
    ax.set_ylabel("Toplam enerji", fontsize=20, color=METIN)
    ax.set_yticks([])
    ax.tick_params(axis="x", labelsize=18)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(GRAFIK / "sunum_basabas.png", facecolor="white")
    plt.close(fig)


def ozet_md_yaz(ozet, basabas, basabas_kurulum):
    S, A = ozet["senaryolar"], ozet["ayarlar"]
    K = ["indekssiz", "btree", "hash"]
    mb = lambda b: b / 1024 / 1024  # noqa: E731
    co2 = lambda j: j / 3.6e6 * A["co2_g_kwh"]  # J -> g CO2  # noqa: E731

    def satir(baslik, f):
        return f"| {baslik} | " + " | ".join(f(S[k]) for k in K) + " |"

    L = [
        "# Ölçüm Sonuçları — PostgreSQL İndeks Mimarisi",
        "",
        f"- Tablo: **{tr(A['satir'], 0)} satır** sentetik `kullanicilar` tablosu (veri_uret.sql)",
        f"- PostgreSQL {A['postgresql']}, {A['cekirdek']} mantıksal çekirdek, TDP {A['tdp_w']:g} W",
        f"- Her değer **{A['tekrar']} tekrarın medyanı**; sorgu testleri {A['sorgu_testi_sn']:g} sn boyunca tekrarlandı",
        "- Paralel sorgu ve JIT kapalı (her sorgu tek çekirdek — adil karşılaştırma)",
        "- Enerji = bu bağlantının PostgreSQL sürecinin CPU süresi × (TDP / çekirdek sayısı) → **tahmini** değer",
        f"- CO₂ = enerji × {A['co2_g_kwh']:g} g/kWh (Türkiye şebeke ortalaması)",
        f"- Tarih: {A['tarih']}",
        "",
        "## Ana tablo",
        "",
        "| Ölçüt | İndekssiz | B-Tree | Hash |",
        "|---|---:|---:|---:|",
        satir("Eşitlik sorgusu — erişim yöntemi", lambda s: s["esitlik_erisim"]),
        satir("Eşitlik sorgusu — süre (ms/sorgu)", lambda s: tr(s["esitlik_ms_sorgu"], 3)),
        satir("Eşitlik sorgusu — enerji (mJ/sorgu)", lambda s: tr(s["esitlik_mj_sorgu"], 3)),
        satir("Eşitlik sorgusu — okunan sayfa", lambda s: tr(s["esitlik_okunan_sayfa"], 0)),
        satir("Aralık sorgusu — erişim yöntemi", lambda s: s["aralik_erisim"]),
        satir("Aralık sorgusu — süre (ms/sorgu)", lambda s: tr(s["aralik_ms_sorgu"], 3)),
        satir("Aralık sorgusu — enerji (mJ/sorgu)", lambda s: tr(s["aralik_mj_sorgu"], 3)),
        satir("Aralık sorgusu — okunan sayfa", lambda s: tr(s["aralik_okunan_sayfa"], 0)),
        satir("eposta indeksi boyutu (MB)", lambda s: tr(mb(s["ix_eposta_bayt"]), 1)),
        satir("kayit_zamani indeksi boyutu (MB)", lambda s: tr(mb(s["ix_zaman_bayt"]), 1)),
        satir("eposta indeksi oluşturma (sn / J)",
              lambda s: f"{tr(s['olusturma_eposta_sn'], 2)} / {tr(s['olusturma_eposta_j'], 1)}"),
        satir("kayit_zamani indeksi oluşturma (sn / J)",
              lambda s: f"{tr(s['olusturma_zaman_sn'], 2)} / {tr(s['olusturma_zaman_j'], 1)}"),
        satir(f"{tr(A['ekleme'], 0)} satır ekleme — süre (sn)", lambda s: tr(s["ekleme_sn"], 2)),
        satir(f"{tr(A['ekleme'], 0)} satır ekleme — enerji (J)", lambda s: tr(s["ekleme_j"], 1)),
        satir(f"{tr(A['ekleme'], 0)} satır ekleme — WAL (MB)", lambda s: tr(mb(s["ekleme_wal_bayt"]), 1)),
        "",
        "## Yorumlanmış bulgular",
        "",
    ]
    n, b, h = S["indekssiz"], S["btree"], S["hash"]
    L += [
        f"- **Eşitlik sorgusu:** B-Tree indekssizden **{tr(kat(n['esitlik_ms_sorgu'], b['esitlik_ms_sorgu']), 0)} kat** hızlı, "
        f"**{tr(kat(n['esitlik_mj_sorgu'], b['esitlik_mj_sorgu']), 0)} kat** az enerji; "
        f"Hash **{tr(kat(n['esitlik_ms_sorgu'], h['esitlik_ms_sorgu']), 0)} kat** hızlı, "
        f"**{tr(kat(n['esitlik_mj_sorgu'], h['esitlik_mj_sorgu']), 0)} kat** az enerji.",
        f"- **Aralık sorgusu:** B-Tree indekssizden **{tr(kat(n['aralik_ms_sorgu'], b['aralik_ms_sorgu']), 0)} kat** hızlı. "
        f"Hash indeks aralık sorgusunda **kullanılamıyor** (erişim: {h['aralik_erisim']}) → indekssiz ile aynı maliyet.",
        f"- **Disk alanı:** eposta (uzun metin) için Hash {tr(mb(h['ix_eposta_bayt']), 0)} MB, "
        f"B-Tree {tr(mb(b['ix_eposta_bayt']), 0)} MB. "
        f"kayit_zamani için Hash {tr(mb(h['ix_zaman_bayt']), 0)} MB, B-Tree {tr(mb(b['ix_zaman_bayt']), 0)} MB.",
        f"- **Yazma maliyeti:** {tr(A['ekleme'], 0)} satır eklerken iki indeks enerjiyi "
        f"B-Tree'de **{tr(kat(b['ekleme_j'], n['ekleme_j']), 1)} kat**, Hash'te **{tr(kat(h['ekleme_j'], n['ekleme_j']), 1)} kat** artırıyor; "
        f"diske yazılan WAL B-Tree'de {tr(kat(b['ekleme_wal_bayt'], n['ekleme_wal_bayt']), 1)} kat, "
        f"Hash'te {tr(kat(h['ekleme_wal_bayt'], n['ekleme_wal_bayt']), 1)} kat.",
        f"- **Başabaş noktası, yalnız kurulum:** eposta indeksinin kurulum enerjisi "
        f"B-Tree'de ~**{tr(basabas_kurulum['btree'], 0)}**, Hash'te ~**{tr(basabas_kurulum['hash'], 0)}** "
        f"eşitlik sorgusunda geri ödeniyor.",
        f"- **Başabaş noktası, kurulum + yazma:** {tr(A['ekleme'], 0)} satır eklemenin ek enerjisi de sayılırsa "
        f"B-Tree'de ~**{tr(basabas['btree'], 0)}**, Hash'te ~**{tr(basabas['hash'], 0)}** sorgu gerekiyor "
        f"(ek yazma enerjisi iki indeksin toplamıdır, yani üst sınırdır).",
    ]
    # 1 milyon eşitlik sorgusunun CO2'si
    L += [
        f"- **Ölçek örneği:** 1 milyon eşitlik sorgusu ≈ indekssiz {tr(co2(n['esitlik_mj_sorgu'] * 1000), 1)} g CO₂, "
        f"B-Tree {tr(co2(b['esitlik_mj_sorgu'] * 1000), 2)} g CO₂, Hash {tr(co2(h['esitlik_mj_sorgu'] * 1000), 2)} g CO₂ "
        f"(enerji: {tr(n['esitlik_mj_sorgu'] / 3.6, 2)} / {tr(b['esitlik_mj_sorgu'] / 3.6, 3)} / {tr(h['esitlik_mj_sorgu'] / 3.6, 3)} Wh).",
    ]
    if genislik_var(S):
        L += ["", "## Aralık genişliği testi", "",
              "| Aralık | İndekssiz (ms) | B-Tree (ms) | B-Tree erişimi | Hash (ms) |",
              "|---|---:|---:|---|---:|"]
        for on, ad in GENISLIK:
            L.append(f"| {ad} | {tr(n[on + '_ms_sorgu'], 2)} | {tr(b[on + '_ms_sorgu'], 2)} | "
                     f"{b[on + '_erisim']} | {tr(h[on + '_ms_sorgu'], 2)} |")
    (SONUC / "ozet.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    hepsini_ciz(json.loads((SONUC / "ozet.json").read_text(encoding="utf-8")))
