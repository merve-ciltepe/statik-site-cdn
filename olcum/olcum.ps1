<#
.SYNOPSIS
  Bir sitenin dosyalarını curl ile tekrar tekrar indirip yüklenme sürelerini ölçer.
  Sonuçları olcum\sonuclar\ klasörüne CSV olarak kaydeder ve özet tablo gösterir.

.ORNEK
  .\olcum\olcum.ps1 -TabanUrl "http://merve-ciltepe-portfolyo-fra.s3-website.eu-central-1.amazonaws.com" -Etiket "s3-cdnsiz"

.NOTLAR
  Her istek YENİ bir bağlantıyla yapılır (DNS + TCP + varsa TLS her seferinde baştan).
  Böylece ilk kez gelen bir ziyaretçinin yaşadığı gecikme ölçülür.
#>
param(
  [Parameter(Mandatory = $true)][string]$TabanUrl,
  [Parameter(Mandatory = $true)][string]$Etiket,
  [int]$Tekrar = 20,
  [string[]]$Dosyalar = @("/", "/css/style.css", "/js/main.js", "/img/hero-devre.jpg")
)

$inv = [Globalization.CultureInfo]::InvariantCulture
$TabanUrl = $TabanUrl.TrimEnd("/")

# Sonuç dosyası: olcum\sonuclar\<etiket>-<tarih>.csv
$klasor = Join-Path $PSScriptRoot "sonuclar"
New-Item -ItemType Directory -Force -Path $klasor | Out-Null
$cikti = Join-Path $klasor ("{0}-{1}.csv" -f $Etiket, (Get-Date -Format "yyyyMMdd-HHmm"))

# curl'ün ölçtüğü süreler (saniye cinsinden, isteğin başından itibaren BİRİKİMLİ):
#   time_namelookup   -> DNS çözümleme bitti
#   time_connect      -> TCP bağlantısı kuruldu
#   time_appconnect   -> TLS (HTTPS) el sıkışması bitti (HTTP'de 0)
#   time_starttransfer-> sunucudan ilk bayt geldi (TTFB)
#   time_total        -> dosyanın tamamı indi
$format = "%{time_namelookup};%{time_connect};%{time_appconnect};%{time_starttransfer};%{time_total};%{size_download};%{http_code};%header{x-cache}"

$satirlar = @()
foreach ($dosya in $Dosyalar) {
  $url = "$TabanUrl$dosya"
  Write-Host "Olculuyor ($Tekrar kez): $url" -ForegroundColor Cyan

  for ($i = 1; $i -le $Tekrar; $i++) {
    $ham = curl.exe -s -o NUL -w $format $url
    $p = $ham -split ";"
    $s = $p[0..4] | ForEach-Object { [double]::Parse($_, $inv) * 1000 }   # saniye -> ms

    $satirlar += [pscustomobject]@{
      etiket     = $Etiket
      dosya      = $dosya
      deneme     = $i
      dns_ms     = [math]::Round($s[0], 1)
      tcp_ms     = [math]::Round($s[1] - $s[0], 1)
      tls_ms     = if ($s[2] -gt 0) { [math]::Round($s[2] - $s[1], 1) } else { 0 }
      ttfb_ms    = [math]::Round($s[3], 1)
      toplam_ms  = [math]::Round($s[4], 1)
      boyut_bayt = [int]$p[5]
      http_kodu  = $p[6]
      x_cache    = $p[7]          # CloudFront'ta "Hit from cloudfront" / "Miss from cloudfront"
      zaman      = (Get-Date -Format "yyyy-MM-dd HH:mm:ss")
    }
    Start-Sleep -Milliseconds 300   # sunucuyu art arda yormamak için kısa bekleme
  }
}

# CSV'ye yaz (Excel'de de açılabilsin diye ; ayırıcı)
$satirlar | Export-Csv -Path $cikti -Delimiter ";" -NoTypeInformation -Encoding UTF8
Write-Host "`nKaydedildi: $cikti`n" -ForegroundColor Green

# ----- Özet: her dosya için medyan (ortanca) değerler -----
# Ortalama yerine medyan kullanıyoruz: tek bir yavaş istek sonucu bozmasın.
function Medyan([double[]]$d) {
  $s = $d | Sort-Object
  $n = $s.Count
  if ($n % 2) { return $s[[int][math]::Floor($n / 2)] }
  return ($s[$n / 2 - 1] + $s[$n / 2]) / 2
}

$satirlar | Group-Object dosya | ForEach-Object {
  [pscustomobject]@{
    Dosya          = $_.Name
    "TTFB medyan"  = "{0} ms" -f (Medyan $_.Group.ttfb_ms)
    "Toplam medyan"= "{0} ms" -f (Medyan $_.Group.toplam_ms)
    "En hizli"     = "{0} ms" -f ($_.Group.toplam_ms | Measure-Object -Minimum).Minimum
    "En yavas"     = "{0} ms" -f ($_.Group.toplam_ms | Measure-Object -Maximum).Maximum
    Boyut          = "{0} KB" -f [math]::Round($_.Group[0].boyut_bayt / 1024, 1)
    "HTTP"         = $_.Group[0].http_kodu
  }
} | Format-Table -AutoSize
