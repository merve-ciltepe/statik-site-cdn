// =========================================================
// Merve Çiltepe – Portfolyo
// 1) Açık/koyu tema düğmesi
// 2) GitHub depolarını otomatik listeleme
// 3) Sayfa yüklenme süresini gösterme (CDN karşılaştırması için)
// =========================================================

// ---------- 1) TEMA DÜĞMESİ ----------
const temaDugmesi = document.getElementById("tema-dugmesi");

temaDugmesi.addEventListener("click", function () {
  const simdiki = document.documentElement.getAttribute("data-tema");
  const yeni = simdiki === "koyu" ? "acik" : "koyu";
  document.documentElement.setAttribute("data-tema", yeni);
  // Tercihi tarayıcıda hatırla (bazı tarayıcılar engelleyebilir, o yüzden try/catch)
  try { localStorage.setItem("tema", yeni); } catch (e) {}
});

// Alt bilgideki yıl
document.getElementById("yil").textContent = new Date().getFullYear();


// ---------- 2) GITHUB DEPOLARI ----------
// Site statik olduğu için sunucumuz yok. Veriyi ziyaretçinin tarayıcısı,
// GitHub'ın herkese açık API'sinden kendisi çekiyor.
const GITHUB_KULLANICI = "merve-ciltepe";
const repoListesi = document.getElementById("repo-listesi");

async function depolariGetir() {
  try {
    const yanit = await fetch(
      `https://api.github.com/users/${GITHUB_KULLANICI}/repos?sort=updated&per_page=12`
    );
    if (!yanit.ok) throw new Error("GitHub yanıtı: " + yanit.status);

    const depolar = await yanit.json();
    // Gösterilmeyecek depolar: bu projenin kendisi (zaten "öne çıkan" olarak var)
    const GIZLE = ["statik-site-cdn"];
    const gosterilecek = depolar
      .filter(d => !d.fork && !GIZLE.includes(d.name))      // fork'ları ve gizlileri çıkar
      .sort((a, b) => Boolean(b.description) - Boolean(a.description)) // açıklamalılar öne
      .slice(0, 6);

    if (gosterilecek.length === 0) {
      repoListesi.innerHTML = '<p class="yukleniyor">Henüz herkese açık depo yok.</p>';
      return;
    }

    repoListesi.innerHTML = "";
    for (const d of gosterilecek) {
      const a = document.createElement("a");
      a.className = "repo";
      a.href = d.html_url;
      a.target = "_blank";
      a.rel = "noopener";
      // textContent kullanıyoruz (innerHTML değil): dışarıdan gelen veri HTML olarak çalışmasın
      const baslik = document.createElement("h4");
      baslik.textContent = d.name;
      const aciklama = document.createElement("p");
      aciklama.textContent = d.description || "Açıklama eklenmemiş.";
      const dil = document.createElement("span");
      dil.className = "dil";
      dil.textContent = d.language || "";
      a.append(baslik, aciklama, dil);
      repoListesi.appendChild(a);
    }
  } catch (hata) {
    // API çalışmazsa (ör. istek limiti) ziyaretçiyi doğrudan GitHub'a yönlendir
    repoListesi.innerHTML =
      '<p class="yukleniyor">Depolar şu an yüklenemedi. ' +
      `<a href="https://github.com/${GITHUB_KULLANICI}?tab=repositories" target="_blank" rel="noopener">GitHub'da görüntüle →</a></p>`;
    console.warn(hata);
  }
}
depolariGetir();


// ---------- 3) YÜKLENME SÜRESİ GÖSTERGESİ ----------
// Navigation Timing API: tarayıcı, sayfanın yüklenme aşamalarını milisaniye
// cinsinden kaydeder. Sayfa tamamen yüklendikten sonra bu değerleri okuyoruz.
window.addEventListener("load", function () {
  // "load" olayı bittikten hemen sonra ölç (loadEventEnd dolmuş olsun)
  setTimeout(function () {
    const nav = performance.getEntriesByType("navigation")[0];
    if (!nav) return;

    const ttfb = Math.round(nav.responseStart - nav.requestStart);  // ilk bayta kadar geçen süre
    const toplam = Math.round(nav.loadEventEnd);                     // tüm sayfa yüklenene kadar

    // Hangi sunucudan geldiğimizi göster: CloudFront mu, S3 mü?
    const host = location.hostname;
    let nereden;
    if (host === "" || host === "localhost" || host === "127.0.0.1") {
      nereden = "Yerel bilgisayar";
    } else if (host.includes("amazonaws.com")) {
      nereden = "S3 (CDN'siz)";          // ör. ...s3-website.eu-central-1.amazonaws.com
    } else {
      nereden = "CDN (CloudFront)";      // ör. d123.cloudfront.net veya özel alan adı
    }

    document.getElementById("yukleme-suresi").textContent =
      `⏱ Bu sayfa ${toplam} ms'de yüklendi · TTFB ${ttfb} ms · Kaynak: ${nereden}`;
  }, 0);
});
