"""
Ölçüm sonuçlarından rapor grafikleri üretir.

Kullanım (proje klasöründen):
    python olcum/grafik.py

Okuduğu dosyalar  : olcum/sonuclar/*.csv
  - curl ölçümleri    : <etiket>-<YYYYMMDD>-<HHMM>.csv   (olcum.ps1 üretir)
  - tarayıcı ölçümleri: tarayici-<etiket>.csv
Ürettiği dosyalar : docs/grafikler/*.png  ve ekrana README için Markdown tablolar

Her etiketin (ör. s3-cdnsiz, cloudfront) EN SON curl dosyası kullanılır.
Uç değerlerin etkisini azaltmak için medyan kullanılır.
"""
import csv
import re
import statistics
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # ekran açmadan doğrudan dosyaya çiz
import matplotlib.pyplot as plt

KOK = Path(__file__).resolve().parent.parent
SONUC = KOK / "olcum" / "sonuclar"
CIKTI = KOK / "docs" / "grafikler"
CIKTI.mkdir(parents=True, exist_ok=True)

DOSYA_SIRASI = ["/", "/css/style.css", "/js/main.js", "/img/hero-devre.jpg"]
DOSYA_ADI = {"/": "index.html", "/css/style.css": "style.css",
             "/js/main.js": "main.js", "/img/hero-devre.jpg": "hero-devre.jpg"}
RENKLER = ["#b9832f", "#1f7a5c", "#3b6ea8", "#9b4f7a"]  # etiket başına renk


def sayi(deger):
    """'321,5' veya '321.5' -> 321.5 (Türkçe Windows virgül kullanır)."""
    return float(str(deger).strip().replace(",", "."))


def csv_oku(yol):
    # utf-8-sig: PowerShell'in eklediği BOM karakterini atlar
    with open(yol, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


# ---------------------------------------------------------------- curl
def curl_verileri():
    """{etiket: {dosya: {'ttfb': [...], 'toplam': [...]}}} - her etiketin en son dosyası."""
    en_son = {}
    for yol in sorted(SONUC.glob("*.csv")):
        if yol.name.startswith("tarayici-"):
            continue
        m = re.match(r"(.+)-(\d{8}-\d{4})$", yol.stem)
        if not m:
            continue
        etiket, zaman = m.groups()
        if etiket not in en_son or zaman > en_son[etiket][0]:
            en_son[etiket] = (zaman, yol)

    # Sıra: önce CDN'siz (adında "s3" geçen) ölçümler, sonra zamana göre
    sirali = sorted(en_son.items(), key=lambda x: ("s3" not in x[0], x[1][0]))
    veriler = {}
    for etiket, (_, yol) in sirali:
        d = {}
        for s in csv_oku(yol):
            k = d.setdefault(s["dosya"], {"ttfb": [], "toplam": []})
            k["ttfb"].append(sayi(s["ttfb_ms"]))
            k["toplam"].append(sayi(s["toplam_ms"]))
        veriler[etiket] = d
        print(f"curl  : {etiket:<20} <- {yol.name}")
    return veriler


def gruplu_cubuk(veriler, alan, baslik, dosya_adi, log=False):
    etiketler = list(veriler)
    dosyalar = [x for x in DOSYA_SIRASI if any(x in veriler[e] for e in etiketler)]
    genislik = 0.8 / max(len(etiketler), 1)

    fig, ax = plt.subplots(figsize=(9, 5))
    for i, etiket in enumerate(etiketler):
        medyanlar = [statistics.median(veriler[etiket][f][alan]) if f in veriler[etiket] else 0
                     for f in dosyalar]
        xs = [j + i * genislik - 0.4 + genislik / 2 for j in range(len(dosyalar))]
        cubuklar = ax.bar(xs, medyanlar, genislik, label=etiket, color=RENKLER[i % len(RENKLER)])
        ax.bar_label(cubuklar, labels=[f"{m:.0f}" for m in medyanlar], fontsize=8, padding=2)

    ax.set_xticks(range(len(dosyalar)))
    ax.set_xticklabels([DOSYA_ADI.get(f, f) for f in dosyalar])
    ax.set_ylabel("milisaniye (medyan)" + (" - logaritmik ölçek" if log else ""))
    if log:
        ax.set_yscale("log")
    else:
        ax.margins(y=0.18)  # üstte açıklama kutusuna yer kalsın
    ax.set_title(baslik)
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(CIKTI / dosya_adi, dpi=150)
    plt.close(fig)
    print(f"grafik: docs/grafikler/{dosya_adi}")


def ttfb_dagilim(veriler, dosya="/"):
    """Kutu grafiği: TTFB'nin 20 ölçümdeki dağılımı (dalgalanmayı gösterir)."""
    etiketler = [e for e in veriler if dosya in veriler[e]]
    if not etiketler:
        return
    fig, ax = plt.subplots(figsize=(7, 5))
    kutu = ax.boxplot([veriler[e][dosya]["ttfb"] for e in etiketler],
                      tick_labels=etiketler, patch_artist=True, showfliers=True)
    for i, p in enumerate(kutu["boxes"]):
        p.set_facecolor(RENKLER[i % len(RENKLER)])
        p.set_alpha(0.6)
    ax.set_ylabel("TTFB (ms)")
    ax.set_title(f"TTFB dağılımı - {DOSYA_ADI.get(dosya, dosya)} ({len(veriler[etiketler[0]][dosya]['ttfb'])} ölçüm)")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(CIKTI / "3-ttfb-dagilim.png", dpi=150)
    plt.close(fig)
    print("grafik: docs/grafikler/3-ttfb-dagilim.png")


# ---------------------------------------------------------------- tarayıcı
def tarayici_verileri():
    veriler = {}
    yollar = sorted(SONUC.glob("tarayici-*.csv"), key=lambda y: ("s3" not in y.stem, y.stem))
    for yol in yollar:
        etiket = yol.stem.removeprefix("tarayici-")
        satirlar = csv_oku(yol)
        veriler[etiket] = {
            "DOMContentLoaded": [sayi(s["domcontentloaded_ms"]) / 1000 for s in satirlar],
            "Load": [sayi(s["load_ms"]) / 1000 for s in satirlar],
        }
        print(f"tarayıcı: {etiket:<18} <- {yol.name}")
    return veriler


def tarayici_grafik(veriler):
    if not veriler:
        return
    etiketler = list(veriler)
    olcutler = ["DOMContentLoaded", "Load"]
    genislik = 0.8 / len(etiketler)
    fig, ax = plt.subplots(figsize=(8, 5))
    for i, etiket in enumerate(etiketler):
        medyanlar = [statistics.median(veriler[etiket][o]) for o in olcutler]
        xs = [j + i * genislik - 0.4 + genislik / 2 for j in range(len(olcutler))]
        c = ax.bar(xs, medyanlar, genislik, label=etiket, color=RENKLER[i % len(RENKLER)])
        ax.bar_label(c, labels=[f"{m:.2f} s" for m in medyanlar], fontsize=9, padding=2)
    ax.set_xticks(range(len(olcutler)))
    ax.set_xticklabels(olcutler)
    ax.set_ylabel("saniye (medyan)")
    ax.set_title("Tarayıcı ölçümü (Chrome, önbellek kapalı)")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(CIKTI / "4-tarayici.png", dpi=150)
    plt.close(fig)
    print("grafik: docs/grafikler/4-tarayici.png")


# ---------------------------------------------------------------- Markdown özet
def markdown_ozet(curl, tarayici):
    print("\n--- README için curl tablosu (medyan, ms) ---")
    etiketler = list(curl)
    print("| Dosya | " + " | ".join(f"{e} TTFB | {e} toplam" for e in etiketler) + " |")
    print("|---" * (1 + 2 * len(etiketler)) + "|")
    for f in DOSYA_SIRASI:
        hucre = []
        for e in etiketler:
            if f in curl[e]:
                hucre += [f"{statistics.median(curl[e][f]['ttfb']):.1f}",
                          f"{statistics.median(curl[e][f]['toplam']):.1f}"]
            else:
                hucre += ["-", "-"]
        print(f"| `{DOSYA_ADI[f]}` | " + " | ".join(hucre) + " |")

    if len(etiketler) >= 2:
        a, b = etiketler[0], etiketler[1]
        print(f"\n--- İyileşme ({a} -> {b}) ---")
        for f in DOSYA_SIRASI:
            if f in curl[a] and f in curl[b]:
                t1, t2 = (statistics.median(curl[x][f]["ttfb"]) for x in (a, b))
                print(f"{DOSYA_ADI[f]:<16} TTFB: {t1:7.1f} -> {t2:7.1f} ms  (%{(t1 - t2) / t1 * 100:.0f} azalma)")

    if tarayici:
        print("\n--- README için tarayıcı tablosu (medyan, s) ---")
        print("| Ölçüt | " + " | ".join(tarayici) + " |")
        print("|---" * (1 + len(tarayici)) + "|")
        for o in ["DOMContentLoaded", "Load"]:
            print(f"| {o} | " + " | ".join(f"{statistics.median(tarayici[e][o]):.2f}" for e in tarayici) + " |")


if __name__ == "__main__":
    curl = curl_verileri()
    tarayici = tarayici_verileri()
    if curl:
        gruplu_cubuk(curl, "ttfb", "İlk bayta kadar geçen süre (TTFB)", "1-ttfb.png")
        gruplu_cubuk(curl, "toplam", "Dosyanın tamamının inme süresi", "2-toplam-sure.png", log=True)
        ttfb_dagilim(curl)
    tarayici_grafik(tarayici)
    markdown_ozet(curl, tarayici)
