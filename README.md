# Statik Site Barındırma ve CDN: AWS S3 + CloudFront

> **Bulut Bilişim Final Projesi (Proje 2)**
> **Öğrenci:** Merve Çiltepe · 241478003 · Samsun Üniversitesi, Yazılım Mühendisliği
> **Canlı site (CDN, HTTPS):** https://main.d24bge30l1q15z.amplifyapp.com
> **Özel alan adı:** ⏳ *(GitHub Student Pack onayından sonra eklenecek)*
> **Demo videosu:** ⏳ *(eklenecek)*

---

## İçindekiler
1. [Amaç](#1-amaç)
2. [Mimari](#2-mimari)
3. [Kullanılan Bulut Servisleri](#3-kullanılan-bulut-servisleri)
4. [Kurulum Adımları](#4-kurulum-adımları)
5. [Güvenlik](#5-güvenlik)
6. [Ölçüm Yöntemi](#6-ölçüm-yöntemi)
7. [Sonuçlar: CDN Öncesi ve Sonrası](#7-sonuçlar-cdn-öncesi-ve-sonrası)
8. [Maliyet Analizi](#8-maliyet-analizi)
9. [Karşılaşılan Sorunlar ve Çözümler](#9-karşılaşılan-sorunlar-ve-çözümler)
10. [Sonuç ve Değerlendirme](#10-sonuç-ve-değerlendirme)
11. [Depo Yapısı](#11-depo-yapısı)
12. [Kaynakların Silinmesi](#12-kaynakların-silinmesi)
13. [Yapay Zekâ Kullanım Beyanı](#13-yapay-zekâ-kullanım-beyanı)

---

## 1. Amaç

Bu projede kişisel bir portfolyo sitesi, sunucu (sanal makine) kullanmadan **Amazon S3 nesne depolama** üzerinde yayınlandı ve önüne **Amazon CloudFront CDN** konarak **HTTPS** ile sunuldu. Projenin temel sorusu:

> *Bir CDN, statik bir sitenin yüklenme süresini ne kadar iyileştirir ve bu iyileşme neye bağlıdır?*

Bu soruyu yanıtlamak için site önce yalnızca S3'ten (CDN'siz), sonra CloudFront üzerinden yayınlandı ve iki durumun yüklenme süreleri **aynı ağda, art arda** ölçülüp karşılaştırıldı.

---

## 2. Mimari

### Son mimari

```mermaid
flowchart LR
    U["👤 Ziyaretçi<br/>(tarayıcı)"] -->|"HTTPS"| CF["Amazon CloudFront<br/>edge: İstanbul (IST52)<br/>Amplify Hosting yönetiminde"]
    CF -->|"önbellekte yoksa (Miss)"| AMP["AWS Amplify Hosting<br/>uygulama: merve-portfolyo"]
    AMP -->|"yalnızca bu uygulama okuyabilir<br/>(bucket policy: SourceArn)"| S3[("Amazon S3<br/>merve-ciltepe-portfolyo-fra<br/>eu-central-1, Frankfurt<br/>🔒 Block Public Access açık")]
    DEV["💻 Geliştirici<br/>git push"] --> GH["GitHub Actions"]
    GH -->|"OIDC ile geçici rol<br/>1) aws s3 sync<br/>2) amplify start-deployment"| S3
    GH -.->|"yeniden yayın"| AMP
```

### CDN öncesi mimari (karşılaştırma için kullanılan)

```mermaid
flowchart LR
    U["👤 Ziyaretçi"] -->|"HTTP (şifresiz)"| S3W[("Amazon S3<br/>Static website hosting<br/>eu-central-1, Frankfurt")]
```

**Akış:** Ziyaretçi siteyi açtığında istek kendisine en yakın CloudFront edge sunucusuna gider (ölçümlerde **İstanbul**). Dosya o sunucunun önbelleğinde varsa (**Hit**) doğrudan verilir. Yoksa (**Miss**) içerik Frankfurt'taki S3 bucket'ından gelen kopyadan alınır, ziyaretçiye verilir ve sonraki istekler için saklanır.

> **Not:** CloudFront dağıtımını doğrudan oluşturmaya, yeni hesaplarda uygulanan **hesap doğrulaması** izin vermedi (bkz. [Bölüm 9](#9-karşılaşılan-sorunlar-ve-çözümler)). Bu yüzden CDN katmanı, arka planda **Amazon CloudFront** kullanan **AWS Amplify Hosting** ile kuruldu. Origin yine aynı S3 bucket'ı, CDN yine CloudFront. HTTP başlıkları (`Via: ... (CloudFront)`, `X-Cache`, `X-Amz-Cf-Pop`) bunu doğruluyor.

---

## 3. Kullanılan Bulut Servisleri

| Servis | Görevi | Neden seçildi? |
|---|---|---|
| **Amazon S3** | Sitenin dosyalarını (HTML, CSS, JS, görseller) saklar | Statik site için sunucu gerekmez; ucuz, ölçeklenebilir, dayanıklı |
| **Amazon CloudFront** (Amplify üzerinden) | CDN: içeriği dünyadaki edge sunucularından sunar, HTTPS sağlar | Gecikmeyi azaltır, S3'ü gizli tutmayı sağlar |
| **AWS Amplify Hosting** | CloudFront dağıtımını ve S3'ten yayını yönetir, HTTPS sertifikasını otomatik sağlar | Doğrudan CloudFront oluşturma hesap doğrulamasına takıldı |
| **AWS IAM** | Kullanıcı, rol ve izin yönetimi (MFA, en az yetki, OIDC) | Güvenli erişim |
| **AWS Budgets** | Harcama 5 USD'ye yaklaşınca e-posta uyarısı | Maliyet sürprizlerini önlemek |
| **GitHub Actions** | `git push` ile siteyi S3'e yükler ve Amplify'ı yeniden yayınlatır (CI/CD) | Elle yükleme hatalarını önler |
| **ACM + DNS** | Özel alan adı için SSL sertifikası ve yönlendirme | ⏳ |

---

## 4. Kurulum Adımları

### 4.1 Hesap ve güvenlik hazırlığı
- AWS hesabı **Free plan** ile açıldı (100 USD başlangıç kredisi, 6 ay ücretsiz).
- Kayıtta **"advanced"** seçeneği kullanıldı. Sebep: CloudFront'ta özel alan adıyla HTTPS için ACM sertifikasının **us-east-1** bölgesinde oluşturulması gerekiyor (çok bölgeli kullanım) ve IAM ile ayrıntılı izin yönetimi isteniyor. Yeni basitleştirilmiş kayıt deneyimi bunları kısıtlıyor.
- **Root** kullanıcıya MFA eklendi, günlük işler için ayrı bir **IAM kullanıcısı** (`merve-admin`) oluşturulup ona da MFA eklendi.
- IAM kullanıcısına fatura bilgilerini görme izni verildi ve **5 USD aylık bütçe uyarısı** kuruldu.

### 4.2 Portfolyo sitesi
Saf HTML, CSS ve JavaScript ile yazıldı (`site/` klasörü):
- Açık/koyu tema (CSS değişkenleri + `localStorage`)
- GitHub depolarının GitHub API'den tarayıcıda otomatik listelenmesi (sunucu gerektirmez; veriler `textContent` ile yazılır)
- Sayfa altında **Navigation Timing API** ile yüklenme süresi, TTFB ve kaynağın (S3 / CDN) gösterimi
- Ölçümün anlamlı olması için toplam ~1 MB görsel

### 4.3 S3 bucket ve statik web sitesi barındırma (CDN öncesi)
- Bucket: `merve-ciltepe-portfolyo-fra` (**eu-central-1, Frankfurt**)
- Static website hosting: `index.html` / `404.html`
- Ölçüm süresince geçici herkese açık okuma politikası: [`infra/bucket-policy-public.json`](infra/bucket-policy-public.json)
- CDN'siz adres (artık kapalı): `http://merve-ciltepe-portfolyo-fra.s3-website.eu-central-1.amazonaws.com`

### 4.4 CDN katmanı (Amplify Hosting + CloudFront)
- S3 konsolunda **Static website hosting → Create Amplify app** ile uygulama oluşturuldu (`merve-portfolyo`, dal `main`, kaynak: bucket'ın kökü).
- Amplify, bucket policy'ye yalnızca bu uygulamanın okuyabileceği kuralları (`aws:SourceArn`, `aws:SourceAccount`) ve **şifresiz istekleri reddeden** bir kural ekledi.
- Sonuç: `https://main.d24bge30l1q15z.amplifyapp.com`. HTTPS sertifikası Amplify tarafından otomatik sağlanıyor.
- CDN'in çalıştığının kanıtı (aynı dosyaya art arda iki istek):

| Başlık | 1. istek | 2. istek |
|---|---|---|
| `X-Cache` | `Miss from cloudfront` | **`Hit from cloudfront`** |
| `X-Amz-Cf-Pop` | `IST52-P2` | `IST52-P2` (İstanbul edge) |
| `Via` | `... (CloudFront)` | `... (CloudFront)` |
| `Age` | — | `27` (saniyedir önbellekte) |

### 4.5 Önbellek (Cache-Control) stratejisi
- S3'e yüklerken görsel/CSS/JS için `public, max-age=86400` (1 gün), HTML için `public, max-age=300` (5 dk) etiketleri verildi.
- Amplify bunları kendi yönetilen stratejisiyle değiştiriyor: `public, max-age=0, s-maxage=31536000`. Yani **CDN 1 yıl** saklıyor, **tarayıcı saklamıyor**. Amplify her yeni yayında CDN önbelleğini temizlediği için bu güvenli. Ziyaretçi de her zaman güncel sürümü görüyor.

### 4.6 GitHub Actions ile otomatik yayınlama
[`.github/workflows/deploy.yml`](.github/workflows/deploy.yml): `site/` değişip `main` dalına push yapılınca çalışır:
1. **OIDC** ile `github-actions-deploy-role` rolünü üstlenir (kalıcı access key yok)
2. Görsel/CSS/JS'yi 1 gün, HTML'i 5 dk önbellek etiketiyle S3'e yükler (`aws s3 sync`)
3. `aws amplify start-deployment` ile Amplify'ı yeniden yayınlatır (Amplify S3'teki değişiklikleri kendiliğinden algılamıyor)

Rolün izinleri **en az yetki** prensibine göre sınırlı: yalnızca bu bucket'ta `ListBucket`/`PutObject`/`DeleteObject`, yalnızca bu Amplify uygulamasında `StartDeployment`/`GetJob`. Güven politikası depoyu adıyla değil **değişmez kimlik numarasıyla** tanıyor: [`infra/github-oidc-trust-policy.json`](infra/github-oidc-trust-policy.json).

**Uçtan uca test:** `site/index.html` alt bilgisi değiştirilip push edildi. Yaklaşık 1–2 dakika içinde değişiklik CDN adresinde görüldü.

---

## 5. Güvenlik

| Önlem | Açıklama |
|---|---|
| MFA | Root ve IAM kullanıcısında; GitHub hesabında 2FA |
| Root kullanılmıyor | Günlük işler IAM kullanıcısıyla; root'un access key'i yok |
| En az yetki | GitHub Actions rolü yalnızca tek bucket'a yazabiliyor ve tek Amplify uygulamasını yeniden yayınlatabiliyor |
| Kalıcı anahtar yok | CLI için `aws login` (geçici kimlik), CI/CD için OIDC |
| **S3 tamamen kapalı** | Block Public Access açık; herkese açık kural yok; website hosting kapalı; yalnızca bu Amplify uygulaması okuyabiliyor ([`infra/bucket-policy-final.json`](infra/bucket-policy-final.json)) |
| HTTPS zorunlu | Bucket policy şifresiz (HTTP) istekleri **açıkça reddediyor**; ziyaretçiler siteye yalnızca HTTPS ile ulaşıyor |
| WAF kullanılmadı | Statik sitede sunucu tarafı kod, form veya veritabanı yok; WAF ~14 USD/ay maliyet getirecekti |
| XSS önlemi | GitHub API'den gelen veriler `innerHTML` yerine `textContent` ile yazılıyor |

**Kapatma sonrası doğrulama:**
| Adres | Sonuç |
|---|---|
| S3 website adresi (HTTP) | `404 NoSuchWebsiteConfiguration` |
| S3 REST adresi (`.../index.html`) | `403 Forbidden` |
| CDN adresi (HTTPS) | `200 OK`, `X-Cache: Hit from cloudfront` |

---

## 6. Ölçüm Yöntemi

**A) curl ile tekrarlı ölçüm:** [`olcum/olcum.ps1`](olcum/olcum.ps1) 4 dosyayı (`/`, `style.css`, `main.js`, `hero-devre.jpg`) **20'şer kez**, her seferinde **yeni bağlantıyla** indirir. DNS, TCP, TLS, **TTFB** ve toplam süreleri CSV'ye kaydeder. Uç değerlerin etkisini azaltmak için **medyan** kullanıldı.

**B) Tarayıcı ölçümü:** Chrome DevTools → Network, **Disable cache** açık, `Ctrl+F5` ile **5 kez** yenilenip `DOMContentLoaded` ve `Load` kaydedildi.

**Grafikler:** [`olcum/grafik.py`](olcum/grafik.py) CSV'lerden grafik ve tabloları üretir.

**Ölçüm koşulları:** Windows 11 dizüstü bilgisayar, paylaşımlı yurt ağı (**GSB Wi-Fi**), Samsun. Ağ paylaşımlı olduğu için iki durum **aynı oturumda art arda** ölçüldü (4 Aralık 2026, 10:28–10:49).

**Terimler:**
- **TTFB (Time To First Byte):** İsteğin gönderilmesinden ilk baytın gelmesine kadar geçen süre. Sunucuya olan mesafeyi en iyi yansıtan değer.
- **DOMContentLoaded:** HTML yapısının hazır olduğu an (metinler görünür).
- **Load:** Görseller dahil tüm kaynakların yüklendiği an.

---

## 7. Sonuçlar: CDN Öncesi ve Sonrası

### 7.1 curl ölçümü (medyan, 20 tekrar)

| Dosya | Boyut | S3 TTFB | CDN TTFB | TTFB iyileşme | S3 toplam | CDN toplam |
|---|---|---|---|---|---|---|
| `index.html` | 6,6 KB | 230,2 ms | **132,0 ms** | **%43** | 256,0 ms | **132,4 ms** |
| `style.css` | 7,3 KB | 215,6 ms | **142,9 ms** | **%34** | 218,6 ms | **143,8 ms** |
| `main.js` | 4,3 KB | 208,8 ms | **153,4 ms** | **%27** | 217,1 ms | **154,2 ms** |
| `hero-devre.jpg` | 423,8 KB | 202,8 ms | **153,7 ms** | **%24** | 634,4 ms | **312,7 ms** |

![TTFB karşılaştırması](docs/grafikler/1-ttfb.png)
![Toplam süre karşılaştırması](docs/grafikler/2-toplam-sure.png)
![TTFB dağılımı](docs/grafikler/3-ttfb-dagilim.png)

### 7.2 Tarayıcı ölçümü (5 tekrar, medyan)

| Ölçüt | S3 (CDN'siz) | CDN | İyileşme |
|---|---|---|---|
| DOMContentLoaded | 443 ms | **208 ms** | **%53** |
| Load | 1,06 s | **0,66 s** | **%38** |
| Load aralığı (min–maks) | 0,94 – 2,38 s | **0,62 – 0,67 s** | çok daha tutarlı |

![Tarayıcı ölçümü](docs/grafikler/4-tarayici.png)

### 7.3 Yorum
1. **CDN, TTFB'yi %24–43 azalttı.** İstekler Frankfurt yerine İstanbul'daki edge noktasından (`IST52`) karşılandığı için yol kısaldı.
2. **Gerçek fark daha da büyük.** S3 adresi HTTP, CDN adresi HTTPS. HTTPS'in bağlantı kurulurken yaptığı fazladan **TLS el sıkışması** CDN'in süresine ekleniyor. CDN bu ek adıma rağmen daha hızlı.
3. **Büyük görselin indirme süresi yarıya indi** (634 → 313 ms).
4. **CDN çok daha tutarlı.** Tarayıcı ölçümünde CDN'in Load süresi 45 ms'lik bir aralıkta kalırken S3'te 1,4 saniyelik dalgalanma görüldü. Uzak tek bir sunucuya giden istekler ağdaki dalgalanmalardan daha çok etkileniyor.
5. **Önbellek S3'ün yükünü azaltıyor.** Bir dosya için `Age: 11675` görüldü. Sayfa 3 saati aşkın süredir edge'de bekliyordu ve bu sürede S3'e hiç gidilmedi.
6. **Ölçüm koşullarının önemi.** 3 Aralık gecesi yapılan ilk S3 ölçümünde ağ çok yoğundu: TTFB ~320 ms, görselin indirilmesi ~9 s, tarayıcıda Load ~14 s. Aynı ölçüm ertesi sabah yapılınca değerler çok daha düşük çıktı. Bu yüzden karşılaştırmada iki durumu **aynı anda** ölçmek şarttı. Gece ölçümü [`olcum/sonuclar/arsiv/`](olcum/sonuclar/arsiv) klasöründe duruyor.
7. **CDN bant genişliğini artırmaz.** CDN gecikmeyi (mesafeyi) azaltır, ama kullanıcının internet hattının hızı düşükse büyük dosyalarda darboğaz o hattır.

---

## 8. Maliyet Analizi

### 8.1 Gerçekleşen maliyet: **0,00 USD**
Hesap **AWS Free plan** ile açıldı. Bu planda kullanımlar önce ücretsiz kotalardan, kota aşılırsa **AWS kredilerinden** karşılanıyor. Kartdan ücret çekilmiyor.

| Kaynak | Değer |
|---|---|
| Aralık 2026 tahmini fatura (Billing → Bills) | **USD 0,00** |
| Toplam kredi | **120 USD**: 100 USD başlangıç (*AWS Free Tier*) + **20 USD** bütçe kurulumu ödülü (*Explore AWS: Set up a cost budget using AWS Budgets*) |
| Kullanılan kredi | **0,00 USD**, kalan 120 USD (son kullanma: 03.12.2027) |
| Free Tier kota aşımı | Yok (*0 of 0 service offerings at or above usage limits*) |
| Cost Explorer | Toplam maliyet 0,00 USD |
| Bütçe uyarısı | `aylik-butce-5usd`: 5 USD'ye yaklaşınca e-posta |

> AWS fatura ve kredi verileri yaklaşık 24 saat gecikmeli güncelleniyor. Proje süresince oluşabilecek birkaç sentlik kullanım da kredilerden karşılanıyor.

![Fatura](docs/screenshots/21-maliyet-fatura-aralik.png)
![Krediler](docs/screenshots/22-maliyet-krediler.png)

### 8.2 Kaynak kullanımı
| Servis | Projedeki kullanım | Ücretsiz kapsam (yaklaşık) |
|---|---|---|
| **S3** | ~1,1 MB depolama, birkaç yüz istek (yükleme + ölçüm) | Depolama ve istek maliyeti 1 sentin çok altında |
| **Amplify Hosting / CloudFront** | ~1,1 MB CDN depolama; ölçümlerde ~25 MB veri aktarımı (2×80 curl isteği + 10 tarayıcı yüklemesi); birkaç manuel yayın | Ayda GB'larca veri aktarımı ve 5 GB depolama ücretsiz kapsamda |
| **IAM, OIDC, Budgets** | Roller, politikalar, 1 bütçe | Ücretsiz (Budgets'ın ilk bütçeleri ücretsiz) |
| **GitHub Actions** | Herkese açık depoda çalışıyor | Ücretsiz |

### 8.3 Gerçek bir portfolyo için aylık tahmin
Varsayım: ayda **1.000 ziyaretçi**, ziyaret başına **~1,3 MB** (tarayıcı ölçümündeki aktarım) → ayda **~1,3 GB** veri aktarımı.

| Kalem | Hesap | Aylık |
|---|---|---|
| CDN veri aktarımı | 1,3 GB, ücretsiz kapsamın içinde (kapsam dışında olsaydı ≈ 1,3 GB × 0,15 USD/GB ≈ **0,20 USD**) | **0 USD** |
| CDN depolama | ~1,1 MB (kapsam dışında olsaydı 0,023 USD/GB-ay) | **≈ 0 USD** |
| S3 depolama + istekler | ~1,1 MB; istekleri yalnızca Amplify yayın sırasında yapıyor | **≈ 0 USD** |
| **Toplam** | | **≈ 0 USD** (ücretsiz kapsam dışında bile ~0,20 USD) |

**Bilinçli olarak kullanılmayan ücretli özellikler:** AWS WAF (~14–15 USD/ay), CloudFront Origin Shield, sabit ücretli CloudFront planları.

### 8.4 Değerlendirme
Statik site + CDN mimarisi, sunucu (EC2) gerektirmediği için **neredeyse sıfır maliyetli**. En küçük bir sanal sunucu bile ayda birkaç dolar tutarken bu mimaride maliyet yalnızca **veri aktarımıyla** orantılı artıyor. CDN önbelleği de S3'e giden istekleri azaltıyor (`Age: 11675` gözlemi: sayfa 3 saati aşkın süre S3'e gidilmeden sunuldu).

---

## 9. Karşılaşılan Sorunlar ve Çözümler

| Sorun | Çözüm |
|---|---|
| Bucket yanlışlıkla Stockholm (eu-north-1) bölgesinde oluştu | Bucket bölgesi sonradan değiştirilemediği için silinip Frankfurt'ta (eu-central-1) yeniden oluşturuldu |
| IAM kullanıcısı fatura sayfalarını göremedi | Root ile "IAM user and role access to Billing information" etkinleştirildi |
| `aws` komutu kurulumdan sonra tanınmadı | Açık PowerShell oturumunda PATH yenilendi |
| CloudFront: *"Your account must be verified before you can add new CloudFront resources"* | AWS Support'a "Account Verification" talebi açıldı. Beklerken CDN katmanı, arka planda CloudFront kullanan **AWS Amplify Hosting** ile kuruldu |
| GitHub Actions: *"Not authorized to perform sts:AssumeRoleWithWebIdentity"* | Workflow'a token içeriğini yazdıran bir teşhis adımı eklendi. GitHub'ın `sub` claim'inde **değişmez sahip/depo kimlik numaralarını** kullandığı görüldü (`repo:merve-ciltepe@234057235/statik-site-cdn@1482232406:ref:refs/heads/main`). Konsol sihirbazının oluşturduğu eski formatlı kural eşleşmiyordu; güven politikası güncellendi. Bu format, silinen bir deponun adıyla yeni depo açılarak rolün ele geçirilmesini (*repo name takeover*) önlüyor |
| GitHub Actions: Node.js 20 kullanım dışı uyarısı | `actions/checkout` v5'e, `aws-actions/configure-aws-credentials` v6'ya yükseltildi |
| Amplify kurulumundan sonra S3 website adresi **403** verdi | Amplify, bucket policy'ye şifresiz istekleri reddeden bir `Deny` kuralı eklemişti. S3 website adresi yalnızca HTTP desteklediği için tüm istekler reddediliyordu (**açık ret her zaman izni yener**). Ölçüm süresince bu kural geçici kaldırıldı, ölçümden sonra geri eklendi |
| Amplify, S3'teki değişiklikleri algılamıyor | Workflow'a `aws amplify start-deployment` adımı eklendi |

---

## 10. Sonuç ve Değerlendirme
Statik bir portfolyo sitesi sunucu kullanmadan Amazon S3'te barındırıldı ve CloudFront CDN üzerinden HTTPS ile sunuldu. Aynı ağda art arda yapılan ölçümlerde CDN; ilk bayta kadar geçen süreyi **%24–43**, tarayıcıda sayfanın görünür hale gelmesini (DOMContentLoaded) **%53**, tamamen yüklenmesini (Load) **%38** azalttı ve yükleme süresini çok daha **tutarlı** hale getirdi.

En önemli çıkarımlar:
- CDN'in temel faydası **gecikmeyi** azaltmak. İçeriği kullanıcıya yaklaştırıyor (Samsun'dan ölçümde İstanbul edge'i). Kullanıcının bant genişliğini ise artırmıyor.
- CDN aynı zamanda bir **güvenlik katmanı**. S3 tamamen kapatılabildi, HTTPS zorunlu hale getirildi.
- Bulut projelerinde **ölçüm koşulları** sonucu belirgin biçimde etkiliyor. Adil karşılaştırma için ölçümler aynı ortamda ve aynı zamanda yapılmalı.

⏳ *(özel alan adı ve maliyet sonuçları eklenince güncellenecek)*

---

## 11. Depo Yapısı
```
statik-site-cdn/
├── site/                     # S3'e yüklenen web sitesi
│   ├── index.html, 404.html
│   ├── css/style.css
│   ├── js/main.js
│   └── img/
├── infra/                    # AWS yapılandırma dosyaları
│   ├── bucket-policy-public.json      # CDN öncesi geçici politika
│   ├── bucket-policy-final.json       # son (kapalı) politika
│   └── github-oidc-trust-policy.json  # GitHub OIDC güven politikası
├── olcum/
│   ├── olcum.ps1             # curl ölçüm betiği
│   ├── grafik.py             # grafik ve tablo üretici
│   └── sonuclar/             # ham ölçüm verileri (CSV), arsiv/ = gece ölçümü
├── docs/
│   ├── grafikler/            # ölçüm grafikleri
│   └── screenshots/          # ekran görüntüleri
├── .github/workflows/
│   └── deploy.yml            # GitHub Actions: S3 + Amplify otomatik yayın
└── README.md                 # bu rapor
```

---

## 12. Kaynakların Silinmesi
⏳ *(proje değerlendirmesinden sonra: Amplify uygulaması, S3 bucket (önce boşaltılarak), IAM rolü/politika/OIDC sağlayıcı, varsa ACM sertifikası ve DNS kayıtları)*

---

## 13. Yapay Zekâ Kullanım Beyanı

Bu projede yapay zekâ aracı olarak yalnızca **Claude (Anthropic)** kullanıldı. Claude'u projenin başından sonuna **adım adım rehber** olarak kullandım. Her adımda ne yapılacağını ve **neden** yapıldığını açıklattım, kavramları (CDN, OAC, OIDC, TTFB, önbellek vb.) öğrenerek ilerledim.

**Claude'un yardım ettiği kısımlar:**
- AWS kurulum adımlarının planlanması ve konsoldaki adımların tarif edilmesi (IAM, S3, Amplify, bütçe)
- Portfolyo sitesinin kodu (HTML, CSS, JavaScript) ve sitedeki görsellerin üretilmesi
- Ölçüm betiği (`olcum.ps1`), grafik betiği (`grafik.py`) ve GitHub Actions workflow dosyası
- Hataların teşhisi (ör. OIDC `sub` claim sorunu, S3'ün 403 hatası) ve çözüm önerileri
- README raporunun taslağı ve ölçüm sonuçlarının yorumlanması

**Kendi yaptığım kısımlar:**
- AWS ve GitHub hesaplarının açılması, güvenlik ayarları (MFA, IAM kullanıcısı, bütçe)
- Konsoldaki tüm işlemlerin ve terminal komutlarının çalıştırılması, sonuçların kontrol edilmesi
- Tüm ölçümlerin (curl ve tarayıcı) yapılması ve ekran görüntülerinin alınması
- Karşılaşılan hatalarda çıktıları inceleyip çözüm sürecini yürütmek
- Raporun son kontrolü

Ayrıca AWS destek talebi açarken AWS'nin kendi **üretken yapay zekâ destek asistanı** devreye girdi, ancak sorunu çözemedi; talep insan desteğine iletildi.

Yapay zekânın ürettiği kod ve metinleri okuyup anladım ve çalıştırarak test ettim.
