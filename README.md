# Statik Site Barındırma ve CDN: AWS S3 + CloudFront

> **Bulut Bilişim Final Projesi (Proje 2)**
> **Öğrenci:** Merve Çiltepe · 241478003 · Samsun Üniversitesi, Yazılım Mühendisliği
> **Canlı site:** ⏳ *(CloudFront kurulunca eklenecek)*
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

Bu projede kişisel bir portfolyo sitesi, sunucu (sanal makine) kullanmadan **Amazon S3 nesne depolama** üzerinde yayınlandı ve önüne **Amazon CloudFront CDN** konarak **HTTPS** ile sunuldu. Projenin temel sorusu şu:

> *Bir CDN, statik bir sitenin yüklenme süresini ne kadar iyileştirir ve bu iyileşme neye bağlıdır?*

Bu soruyu yanıtlamak için site önce yalnızca S3'ten (CDN'siz), sonra CloudFront üzerinden yayınlandı ve iki durumun yüklenme süreleri aynı koşullarda ölçülüp karşılaştırıldı.

---

## 2. Mimari

### Son mimari (hedef)

```mermaid
flowchart LR
    U["👤 Ziyaretçi<br/>(tarayıcı)"] -->|HTTPS| DNS["Route 53 / DNS<br/>özel alan adı"]
    DNS --> CF["Amazon CloudFront<br/>(CDN, edge sunucuları)<br/>ACM SSL sertifikası"]
    CF -->|"önbellekte yoksa (Miss)<br/>OAC ile imzalı istek"| S3[("Amazon S3<br/>merve-ciltepe-portfolyo-fra<br/>eu-central-1, Frankfurt<br/>🔒 herkese kapalı")]
    DEV["💻 Geliştirici<br/>git push"] --> GH["GitHub Actions"]
    GH -->|"OIDC ile geçici rol<br/>aws s3 sync"| S3
```

### CDN öncesi mimari (karşılaştırma için kullanılan)

```mermaid
flowchart LR
    U["👤 Ziyaretçi"] -->|"HTTP (şifresiz)"| S3W[("Amazon S3<br/>Static website hosting<br/>eu-central-1, Frankfurt")]
```

**Akış:** Ziyaretçi siteyi açtığında istek kendisine en yakın CloudFront edge sunucusuna gider. Dosya o sunucunun önbelleğinde varsa (**Hit**) doğrudan verilir. Yoksa (**Miss**) CloudFront dosyayı Frankfurt'taki S3 bucket'ından OAC ile alır, ziyaretçiye verir ve sonraki istekler için saklar.

---

## 3. Kullanılan Bulut Servisleri

| Servis | Görevi | Neden seçildi? |
|---|---|---|
| **Amazon S3** | Sitenin dosyalarını (HTML, CSS, JS, görseller) saklar | Statik site için sunucuya gerek yok; ucuz, ölçeklenebilir ve dayanıklı |
| **Amazon CloudFront** | CDN: içeriği dünyadaki edge sunucularından sunar, HTTPS sağlar | Gecikmeyi azaltır, S3'ü gizli tutmayı (OAC) sağlar |
| **AWS Certificate Manager (ACM)** | Özel alan adı için ücretsiz SSL/TLS sertifikası | ⏳ |
| **Amazon Route 53 / DNS** | Alan adını CloudFront'a yönlendirir | ⏳ |
| **AWS IAM** | Kullanıcı, rol ve izin yönetimi (MFA, en az yetki, OIDC) | Güvenli erişim |
| **AWS Budgets** | Harcama 5 USD'ye yaklaşınca e-posta uyarısı | Maliyet sürprizlerini önlemek |
| **GitHub Actions** | `git push` ile siteyi otomatik S3'e yükler (CI/CD) | Elle yükleme hatalarını önler |

---

## 4. Kurulum Adımları

### 4.1 Hesap ve güvenlik hazırlığı
- AWS hesabı **Free plan** ile açıldı (100 USD başlangıç kredisi, 6 ay ücretsiz).
- Kayıtta **"advanced"** seçeneği kullanıldı. Sebep: CloudFront'ta özel alan adıyla HTTPS için ACM sertifikasının **us-east-1** bölgesinde oluşturulması gerekiyor (çok bölgeli kullanım) ve IAM ile ayrıntılı izin yönetimi isteniyor. Yeni basitleştirilmiş kayıt deneyimi bunları kısıtlıyor.
- **Root** kullanıcıya MFA eklendi, günlük işler için ayrı bir **IAM kullanıcısı** (`merve-admin`) oluşturulup ona da MFA eklendi.
- IAM kullanıcısına fatura bilgilerini görme izni verildi ve **5 USD aylık bütçe uyarısı** kuruldu.

### 4.2 Portfolyo sitesi
Saf HTML, CSS ve JavaScript ile yazıldı (`site/` klasörü). Özellikler:
- Açık/koyu tema (CSS değişkenleri + `localStorage`)
- GitHub depolarının GitHub API'den tarayıcıda otomatik listelenmesi (sunucu gerektirmez)
- Sayfa altında **Navigation Timing API** ile yüklenme süresi ve TTFB göstergesi
- Ölçümün anlamlı olması için toplam ~1 MB boyutunda görseller

### 4.3 S3 bucket ve statik web sitesi barındırma
```powershell
# Bucket: merve-ciltepe-portfolyo-fra (eu-central-1)
# Static website hosting: index.html / 404.html
# Geçici herkese açık okuma politikası: infra/bucket-policy-public.json
aws s3 sync site s3://merve-ciltepe-portfolyo-fra --delete
```
CDN'siz adres: `http://merve-ciltepe-portfolyo-fra.s3-website.eu-central-1.amazonaws.com`

### 4.4 CloudFront dağıtımı
⏳ *(AWS hesap doğrulaması tamamlanınca eklenecek: S3 REST origin + OAC, varsayılan kök nesne, hata sayfaları, sıkıştırma)*

### 4.5 Özel alan adı ve HTTPS
⏳

### 4.6 GitHub Actions ile otomatik yayınlama
`.github/workflows/deploy.yml`: `site/` klasörü değişip `main` dalına push yapılınca çalışır.
- Kalıcı access key **kullanılmadı**. GitHub, **OIDC** ile AWS'den birkaç dakikalık geçici kimlik alıyor.
- `github-actions-deploy-role` rolünü yalnızca `merve-ciltepe/statik-site-cdn` deposunun `main` dalı üstlenebilir. Güven politikası, depoyu adıyla değil değişmez kimlik numarasıyla tanıyor (`infra/github-oidc-trust-policy.json`).
- Rolün izni (`github-actions-s3-deploy`) sadece bu bucket'ta `ListBucket`, `PutObject`, `DeleteObject` ile sınırlı (**en az yetki**).

---

## 5. Güvenlik

| Önlem | Açıklama |
|---|---|
| MFA | Root ve IAM kullanıcısında; GitHub hesabında 2FA |
| Root kullanılmıyor | Günlük işler IAM kullanıcısıyla; root'un access key'i yok |
| En az yetki | GitHub Actions rolü yalnızca tek bucket'a yazabiliyor |
| Kalıcı anahtar yok | CLI için `aws login` (geçici kimlik), CI/CD için OIDC |
| S3 herkese kapalı | ⏳ CDN öncesi ölçüm için geçici olarak açıldı; CloudFront + OAC kurulduktan sonra kapatılacak |
| HTTPS | ⏳ CloudFront ile; HTTP istekleri HTTPS'e yönlendirilecek |
| XSS önlemi | GitHub API'den gelen veriler `innerHTML` yerine `textContent` ile yazılıyor |

---

## 6. Ölçüm Yöntemi

İki yöntem kullanıldı:

**A) curl ile tekrarlı ölçüm:** `olcum/olcum.ps1` betiği 4 dosyayı (`/`, `style.css`, `main.js`, `hero-devre.jpg`) **20'şer kez**, her seferinde **yeni bağlantıyla** indirir. DNS, TCP, TLS, **TTFB** ve toplam süreleri CSV'ye kaydeder. Uç değerlerin etkisini azaltmak için **medyan** kullanıldı.

**B) Tarayıcı ölçümü:** Chrome DevTools → Network, **Disable cache** açık, `Ctrl+F5` ile **5 kez** yenilenip `DOMContentLoaded` ve `Load` değerleri kaydedildi.

**Ölçüm koşulları:** Windows 11 dizüstü bilgisayar, paylaşımlı yurt ağı (**GSB Wi-Fi**), Samsun. Ağ paylaşımlı olduğu için değerlerde dalgalanma görüldü. Karşılaştırmanın adil olması için iki durum aynı ağda ve benzer saatlerde ölçüldü.

**Terimler:**
- **TTFB (Time To First Byte):** İsteğin gönderilmesinden ilk baytın gelmesine kadar geçen süre. Sunucuya olan mesafeyi en iyi yansıtan değer.
- **DOMContentLoaded:** HTML yapısının hazır olduğu an (metinler görünür).
- **Load:** Görseller dahil tüm kaynakların yüklendiği an.

---

## 7. Sonuçlar: CDN Öncesi ve Sonrası

### 7.1 curl ölçümü (medyan, 20 tekrar)

| Dosya | Boyut | S3 TTFB | CloudFront TTFB | S3 toplam | CloudFront toplam |
|---|---|---|---|---|---|
| `/` (index.html) | 6,6 KB | 321,5 ms | ⏳ | 328 ms | ⏳ |
| `/css/style.css` | 7,3 KB | 346,1 ms | ⏳ | 409,8 ms | ⏳ |
| `/js/main.js` | 4,3 KB | 327,8 ms | ⏳ | 328,8 ms | ⏳ |
| `/img/hero-devre.jpg` | 423,8 KB | 418,5 ms | ⏳ | 9.186,8 ms | ⏳ |

### 7.2 Tarayıcı ölçümü (5 tekrar)

| Ölçüt | S3 (medyan) | CloudFront (medyan) |
|---|---|---|
| DOMContentLoaded | 1,17 s | ⏳ |
| Load | 14,05 s | ⏳ |
| İstek sayısı / aktarılan | 13 istek / 1,7 MB | ⏳ |

### 7.3 Yorum
**CDN öncesi gözlemler:**
- Küçük dosyalarda toplam süre neredeyse TTFB'ye eşit. Yani bu dosyalarda süreyi **gecikme (latency)** belirliyor, dosya boyutu değil.
- Büyük görselde ilk bayt ~0,4 s'de gelmesine rağmen indirmenin tamamı ~9 s sürdü. Burada darboğaz, ölçümün yapıldığı **ağın bant genişliği** (~46 KB/s).
- Bu nedenle CDN'in **TTFB'yi** belirgin şekilde azaltması, ancak bant genişliğiyle sınırlı büyük dosya indirme süresini daha az etkilemesi bekleniyor.

⏳ *(CDN sonrası sonuçlar ve grafikler eklenecek)*

---

## 8. Maliyet Analizi
⏳ *(AWS Billing / Cost Explorer ekran görüntüleri ve hesaplama eklenecek)*

---

## 9. Karşılaşılan Sorunlar ve Çözümler

| Sorun | Çözüm |
|---|---|
| Bucket yanlışlıkla Stockholm (eu-north-1) bölgesinde oluştu | Bucket bölgesi sonradan değiştirilemediği için silinip Frankfurt'ta (eu-central-1) yeniden oluşturuldu |
| IAM kullanıcısı fatura sayfalarını göremedi | Root ile "IAM user and role access to Billing information" etkinleştirildi |
| `aws` komutu kurulumdan sonra tanınmadı | Açık PowerShell oturumunda PATH yenilendi |
| CloudFront: *"Your account must be verified..."* | Yeni hesaplarda görülen bir kısıtlama. AWS Support'a "Account Verification" talebi açıldı |
| GitHub Actions: *"Not authorized to perform sts:AssumeRoleWithWebIdentity"* | AWS tarafındaki tüm ayarlar doğru göründüğü için workflow'a token içeriğini yazdıran bir teşhis adımı eklendi. GitHub'ın `sub` claim'inde isimlerin yanında **değişmez sahip/depo kimlik numaralarını** kullandığı görüldü (`repo:merve-ciltepe@234057235/statik-site-cdn@1482232406:ref:refs/heads/main`). Konsol sihirbazının oluşturduğu eski formatlı kural eşleşmiyordu; güven politikası bu formata göre güncellendi. Bu format, silinen bir deponun adıyla yeni depo açılarak rolün ele geçirilmesini (*repo name takeover*) önlüyor. |
| GitHub Actions: Node.js 20 kullanım dışı uyarısı | `actions/checkout` ve `aws-actions/configure-aws-credentials` Node.js 24 kullanan v5 sürümlerine yükseltildi |

---

## 10. Sonuç ve Değerlendirme
⏳

---

## 11. Depo Yapısı
```
statik-site-cdn/
├── site/                     # S3'e yüklenen web sitesi
│   ├── index.html
│   ├── 404.html
│   ├── css/style.css
│   ├── js/main.js
│   └── img/
├── infra/                    # AWS yapılandırma dosyaları (bucket policy vb.)
├── olcum/
│   ├── olcum.ps1             # curl ölçüm betiği
│   └── sonuclar/             # ham ölçüm verileri (CSV)
├── docs/                     # ekran görüntüleri ve grafikler
├── .github/workflows/
│   └── deploy.yml            # GitHub Actions: S3'e otomatik yayınlama
└── README.md                 # bu rapor
```

---

## 12. Kaynakların Silinmesi
⏳ *(proje tesliminden sonra: CloudFront dağıtımını devre dışı bırakıp silme, S3 bucket'ı boşaltıp silme, IAM rolü/politika/OIDC sağlayıcı, ACM sertifikası, DNS kayıtları)*

---

## 13. Yapay Zekâ Kullanım Beyanı
⏳
