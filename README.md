# Neon Koşu v1.6 — iOS TestFlight & App Store Yayına Hazır Paket

Bu proje Capacitor 6 + iOS Xcode projesi + `1024×1024` AppIcon + SplashScreen + `PrivacyInfo.xcprivacy` + GitHub Actions TestFlight CI/CD akışı ile birlikte yayına hazır şekilde yapılandırılmıştır.

---

## 1. Yayına Çıkmadan Önce Doldurmanız Gereken Kişisel Hesap Bilgileri

Kod ve iOS projesi tarafındaki tüm hatalar ve Apple inceleme engelleri giderilmiştir. Yalnızca kendi Apple / AdMob / RevenueCat hesaplarınıza ait aşağıdaki 4 bilgiyi girmeniz gerekir:

1. **Bundle ID** (benzersiz uygulama kimliğiniz, ör. `com.adiniz.neonkosu`):
   - `capacitor.config.json` → `appId`
   - `ios/App/App.xcodeproj/project.pbxproj` → `PRODUCT_BUNDLE_IDENTIFIER`
2. **AdMob ID'leri** (Internal TestFlight için mevcut Google Test ID'leri ile doğrudan çıkabilirsiniz; **App Store yayını öncesi** değiştirin):
   - `ios/App/App/Info.plist` → `GADApplicationIdentifier`
   - `www/index.html` → `APP_CONFIG.admob` (`isTesting: false`, `iosRewardedId`, `iosInterstitialId`)
3. **RevenueCat Apple API Anahtarı** (uygulama içi satın alma için):
   - `www/index.html` → `APP_CONFIG.revenueCat.iosApiKey` (`appl_...`)
   - App Store Connect'te tanımlanacak ürün ID'leri: `neonkosu_starter_pack`, `neonkosu_remove_ads`, `neonkosu_diamonds_100`, `neonkosu_diamonds_500`
4. **Canlı Gizlilik Politikası URL'si & Destek E-postası**:
   - `privacy.html` dosyasını GitHub Pages (veya kendi domain'inizde) yayınlayın.
   - `www/index.html` → `APP_CONFIG.privacyPolicyUrl` ve `APP_CONFIG.supportEmail` alanlarını güncelleyin.

> `www/index.html` veya `capacitor.config.json` dosyasını düzenledikten sonra her zaman `npx cap sync ios` çalıştırın (GitHub Actions otomatik çalıştırır).

---

## 2. GitHub Actions ile Otomatik TestFlight Yükleme

`.github/workflows/ios-testflight.yml` dosyası iki modda çalışır:

- **Secret eklemeden:** Her `push` / `pull_request` ile ücretsiz macOS runner üzerinde unsigned iOS derleme doğrulaması yapar.
- **TestFlight'a otomatik yüklemek için** GitHub deposunda **Settings → Secrets and variables → Actions** altına şu 6 secret'ı ekleyin:

| Secret Adı | Açıklama |
| --- | --- |
| `APPLE_CERT_BASE64` | Apple Distribution sertifikanızın (`.p12`) Base64 çıktısı |
| `APPLE_CERT_PASSWORD` | `.p12` dosyasının parolası |
| `PROVISIONING_PROFILE_BASE64` | App Store Distribution `.mobileprovision` dosyasının Base64 çıktısı |
| `ASC_API_KEY_ID` | App Store Connect API Key ID (örn. `AB12CD34EF`) |
| `ASC_API_ISSUER_ID` | App Store Connect Issuer ID (UUID) |
| `ASC_API_KEY_P8_BASE64` | App Store Connect `.p8` anahtar dosyasının Base64 çıktısı |

Secret'ları ekledikten sonra `main` dalına push yaptığınızda veya **Actions → iOS Build & TestFlight → Run workflow** butonuna bastığınızda `.ipa` otomatik imzalanır ve doğrudan **TestFlight**'a yüklenir.

---

## 3. Yerel Geliştirme Komutları

```bash
npm install --legacy-peer-deps
npx cap sync ios
```
