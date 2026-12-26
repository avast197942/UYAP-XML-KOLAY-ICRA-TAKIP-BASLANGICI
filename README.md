# UYAP-XML KOLAY İCRA TAKİP BAŞLANGICI

**Her hakkı saklıdır. Av. Mehmet ÜNVER tarafından geliştirilmiştir.**

## Program hakkında

Bu program; senet ve çek bilgilerinin girilmesi ve diğer hususların (faiz hesabı, komisyon, döviz kuru, harca esas değer vb.) daha kolay ve pratik olarak yapılabilmesi amacıyla yazılmıştır. Bono, çek veya senet PDF/fotoğrafı yüklendiğinde okunabilen alanlar otomatik doldurulur; tereddütlü veya okunamayan alanlar işaretlenerek elle kontrol edilmesi istenir. Sonunda UYAP toplu icra takip açılışında kullanılabilen XML dosyası tek tıkla oluşturulur.

Başlıca özellikler:

- PDF veya fotoğraftan bono/çek/senet bilgilerini okuma (isteğe bağlı ücretsiz Gemini API anahtarı ile)
- Tek takipte bir veya birden fazla **bono (çoklu bono)** ve **çek (tekli/çoklu çek)**
- Çek takibinde **%10 Çek Tazminatı (6102 s. TTK m. 783/3)**, **%0,3 Çek Komisyonu (TTK m. 818/1-k)**, bankanın ödediği kısmi tutarın düşülmesi (2026 TCMB sınırı: 16.350 TL), ibraz tarihinden itibaren faiz ve Yargıtay 12. HD uyarınca cirantalara çek tazminatı yansıtılmaması
- TL, EUR ve USD takipler; TCMB faiz oranları ve döviz kuru
- Ciro ile devredilen senetler için **Lehdar / Hamil** seçimi ve **ciranta** ekleme
- Çekte **Banka Yasal Bedeli & Karşılıksız Kalan Miktar** bölümü: bankadan yasal sorumluluk bedeli alınıp alınmadığı seçilir (TCMB yıllık tutarı, 2026 için 16.350 TL, TCMB'nin resmi listesinden otomatik güncellenir); ödenen tutar veya karşılıksız kalan miktardan biri girilince diğeri otomatik hesaplanır
- Alacaklı IBAN alanı ve kayıtlı IBAN listesi
- Kurum taraflarında vergi no / MERSİS tutarlılık kontrolü ve MERSİS'teki tam unvan uyarısı

## Kurulum (Windows)

1. [Python](https://www.python.org/downloads/) 3.10 veya üstünü kurun. Kurulumda **Add python.exe to PATH** seçeneğini işaretleyin.
2. Bu depoyu indirin: GitHub sayfasında **Code → Download ZIP**, sonra ZIP'i bir klasöre çıkarın.
3. Klasörde komut istemi açıp gerekli paketleri kurun:

   ```
   pip install -r requirements.txt
   ```

4. Vekil bilgilerinizi tanımlayın: `vekil_ayarlari.example.json` dosyasını kopyalayıp adını `vekil_ayarlari.json` yapın ve kendi bilgilerinizi yazın. İsterseniz program içindeki **Diğer** seçeneğiyle vekil girip **Bu vekili kaydet** düğmesine de basabilirsiniz.
5. (İsteğe bağlı) Belge görüntülerinin otomatik okunması için ücretsiz bir `GEMINI_API_KEY` tanımlayın. Anahtar yoksa program PDF metninden okuma yapar ve alanları kontrol için işaretler.
6. `uyap_xml_baslat.bat` dosyasına çift tıklayın. Tarayıcıda `http://127.0.0.1:8765` açılır.

Ayrıntılı anlatım için `KURULUM_VE_KULLANIM.txt` dosyasına bakın.

## Kullanım

1. Belgeyi sürükleyip bırakın veya **Belge yoksa elle doldurmak için tıklayın** seçeneğini kullanın. Birden fazla bono için birden çok PDF seçebilirsiniz.
2. Vekili seçin, senet bilgilerini ve tarafları kontrol edin. Sarı alanlar tereddütlü, kırmızı alanlar okunamamış demektir.
3. Senet ciro edilmişse **Alacaklı Sıfatı** olarak **Hamil** seçin ve hamil bilgilerini elle girin. Başka cirantalar varsa borçlular bölümünde **Evet** seçip cirantaları elle girin.
4. **UYAP XML Oluştur ve Kaydet** düğmesine basın. XML `cikti` klasörüne kaydedilir ve indirilir.
5. XML'i UYAP toplu icra takip açma ekranından yükleyin ve bilgileri kontrol edin.

## Lisans

Copyright (c) 2026 Av. Mehmet ÜNVER. Her hakkı saklıdır. Av. Mehmet ÜNVER tarafından geliştirilmiştir.
