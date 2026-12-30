# ⚠️ MUTLAKA BENİ OKU — İlk Kurulum & Ücretsiz Gemini API Anahtarı Rehberi

## KVKK ve yerel maskeleme (v1.30.0 / Mobil PWA v30)

UDF ve metinli PDF'lerde tespit edilen kişi, şirket ve avukat adları ile TC, VKN, MERSİS, IBAN, telefon ve adres bilgileri yapay zekâya gönderilmeden önce cihazda maskelenir; yanıt dönünce yerelde geri yüklenir. Metin katmanı bulunan PDF sayfalarının görüntüsü gönderilmez. Fotoğraf ve taranmış belgeler maskelenmeden görüntü olarak gönderilir. Metinde etiketsiz geçen veya tespit edilemeyen adlar maskelenemeyebilir. Hiçbir verinin dışarı gönderilmesini istemiyorsanız **Yapay Zekâsız Mod**u kullanın.


> **⚠️ MUTLAKA BENİ OKU!**
>
> **Gemini API anahtarı girilmeden İlam (Mahkeme Kararı), fotoğraf veya taranmış PDF belgelerinin okunması mümkün değildir!**
>
> Program elle veri girişiyle de XML üretebilir; ancak fotoğraf/PDF'den otomatik okuma ve yapay zekâ XML kontrolü için ücretsiz Gemini anahtarı şarttır.

1. **Siteyi aç:** [aistudio.google.com/apikey](https://aistudio.google.com/apikey) adresine tıkla (tamamen Google'ın kendi resmi ve ücretsiz sayfasıdır, kredi kartı istemez).
2. **Gmail ile gir:** Normal Gmail (Google) hesabınla giriş yap.
3. **Anahtar oluştur:** Ekrandaki mavi **"Create API key"** (API anahtarı oluştur) düğmesine bas.
4. **Kopyala:** Ekranda **`AIza...`** diye başlayan uzun bir şifre çıkacak. Yanındaki **"Copy"** (Kopyala) düğmesine bas.
5. **Programa yapıştır:** Bu programda sağ üstteki **⚙️ Ayarlar / Vekil / API** (mobilde **⚙️ Ayarlar**) düğmesine bas → **Gemini API Anahtarı** kutusuna yapıştır → **Kaydet** de.

*Hepsi bu kadar! Sadece 1 kez yaparsın, bilgisayarında/telefonunda saklanır ve yeni sürümlerde bile tekrar sormaz. Anahtarın kimseyle paylaşılmaz, sadece kendi cihazından doğrudan Google'a gider.*

---

# UYAP-XML KOLAY İCRA TAKİP BAŞLANGICI

**Her hakkı saklıdır. Av. Mehmet ÜNVER tarafından geliştirilmiştir.**

---

## 📱 Cep Telefonundan Kullan (Mobil Web / PWA — Kurulumsuz & Ücretsiz)

👉 **[UYAP-XML Mobil Uygulamasını Aç (GitHub Pages)](https://avast197942.github.io/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI/)**

- **%100 Cihazda Çalışır (Gizlilik Öncelikli):** Müvekkil bilgileri, TC/VKN, IBAN ve üretilen XML dosyaları hiçbir sunucuya gönderilmez; her şey yalnızca kendi telefonunuzda işlenir.
- **Telefonunuzun Ana Ekranına Uygulama Gibi Ekleyin:**
  - **iPhone (Safari):** Linki Safari'de açın → alttaki **Paylaş** (kare-ok) simgesine dokunun → **Ana Ekrana Ekle**.
  - **Android (Chrome):** Linki Chrome'da açın → sağ üst **⋮** menüsüne dokunun → **Ana ekrana ekle / Uygulamayı yükle**.

---

## 💻 Windows İçin Tek Tık Kurulumsuz `.exe` İndir (Python Gerekmez)

👉 **[UYAP-XML-Kolay-Icra-Takip.exe İndir (her zaman en güncel sürüm)](https://github.com/avast197942/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI/releases/latest/download/UYAP-XML-Kolay-Icra-Takip.exe)**

- Python veya ek paket kurmadan doğrudan çift tıklayıp kullanabilirsiniz; tarayıcıda otomatik olarak `http://127.0.0.1:8765/` açılır.
- **Windows SmartScreen Uyarısı:** İlk çalıştırmada Windows "Bilgisayarınız korundu" uyarısı gösterebilir (uygulama ücretsiz/açık kaynak olduğu için ücretli kod imzası içermez). **Ek bilgi → Yine de çalıştır** diyerek güvenle açabilirsiniz.
- İlk açılışta **Diğer / Vekil Gir** alanından kendi vekil bilgilerinizi girip **Bu Vekili Kaydet** düğmesine basarsanız, bilgiler yalnızca kendi bilgisayarınızda `.exe` dosyasının yanındaki `vekil_ayarlari.json` dosyasına kaydedilir.

---

## Program Hakkında

Bu program; bono ve çek icra takiplerinde faiz hesabı, çek tazminatı, komisyon, banka yasal sorumluluk bedeli, döviz kuru ve harca esas değer hesaplamalarının pratik ve hatasız yapılması ve 2026 UYAP şemasına uygun toplu icra takip XML dosyası üretilmesi amacıyla geliştirilmiştir.

Başlıca özellikler:

- PDF veya fotoğraftan bono/çek/vekaletname okuma (isteğe bağlı ücretsiz Gemini API anahtarı ile)
- Tek takipte tekli veya çoklu **Bono** ve **Çek** (TL, EUR, USD)
- **Çek takibinde:**
  - **%10 Çek Tazminatı (6102 s. TTK m. 783/3)** — Yargıtay 12. HD (*E. 2022/8302, K. 2023/1095*) gereği ciranta eklendiğinde XML'de `7176` kalemi yalnızca keşideciye bağlanır
  - **%0,3 Çek Komisyonu (TTK m. 818/1-k & m. 725)**
  - **Banka Yasal Bedeli & Karşılıksız Kalan Miktar** bölümü (2026 TCMB limiti: 16.350 TL, ödenen / karşılıksız kalan çift yönlü hesap)
  - İbraz tarihinden itibaren işlemiş faiz ve 5941 s. Çek K. Geçici m. 3/5 ileri tarihli çek uyarısı
- Ciro ile devredilen senetler için **Lehdar / Hamil** seçimi ve **"Başka ciranta var mı?"** alanı
- Alacaklı IBAN (MOD-97 doğrulamalı) ve kayıtlı IBAN listesi
- TC Kimlik (11 hane), VKN (10 hane), MERSİS (16 hane) doğrulama ve tek tık **MERSİS Tam Açılım** yardımcısı

## Kaynak Koddan Kurulum (Geliştiriciler İçin)

1. [Python](https://www.python.org/downloads/) 3.10+ kurun (**Add python.exe to PATH** işaretli).
2. Depoyu indirin ve paketleri kurun: `pip install -r requirements.txt`
3. `uyap_xml_baslat.bat` dosyasına çift tıklayın (`http://127.0.0.1:8765`).

Ayrıntılı anlatım için `KURULUM_VE_KULLANIM.txt` dosyasına bakın.

## Lisans

Copyright (c) 2026 Av. Mehmet ÜNVER. Her hakkı saklıdır. Av. Mehmet ÜNVER tarafından geliştirilmiştir.
