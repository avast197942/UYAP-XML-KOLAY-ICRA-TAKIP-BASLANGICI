# Değişiklik Günlüğü (CHANGELOG)

## v1.28.0 / Mobil PWA v28 — Güncelleme Notu (28.12.2026)

### Düzeltilen hatalar
- **Alacaklı Vekili hatası:** Kayıtlı vekil bulunmadığında Bono ve diğer takiplerde XML oluşturmayı engelleyen "Diğer vekil için ad soyad girin" hatası ve benzer vekil hataları kaldırıldı. Bu bölüm artık "Alacaklı Vekili (Kendi Bilgileriniz)" olarak adlandırılıyor. Ayarlar'da kayıtlı Alacaklı Vekili otomatik seçilir; vekil bilgisi yoksa veya "Vekilsiz / Asil Takip" seçilirse XML, alacaklı vekili eklenmeden oluşturulur.
- **Önizleme:** Masaüstü önizlemesinde elle girilen Alacaklı Vekili adının yanlış görünmesi düzeltildi. Mobilde Alacaklı Vekili yokken bazı takip türlerine boş/varsayılan vekil yazılması giderildi.

### Yeni özellikler
- **Karşı Taraf (Borçlu) Vekili Var mı?:** Masaüstü ve mobilde Bono, Çek, Adi Senet, İlam, Kira & Tahliye, Nafaka, Genel Haciz ve İpotek & Rehin takiplerinin tamamına **Yok / Var** seçimi eklendi. Varsayılan seçim **Yok**'tur; bu durumda borçlu vekili XML'e, önizlemeye, Word ve PDF'e yazılmaz ve XML oluşturma engellenmez.
- **Var** seçildiğinde Ad Soyad, Baro/Sicil, PTT UETS, Adres ve Tebligat Muhatabı (Avukata / Doğrudan Borçluya — Tebligat K. m. 11) alanları açılır. Borçlu vekili mevcut Sinerji uyumlu biçimde XML'e yazılır.
- **Otomatik algılama:** İlam veya diğer belgeler okunurken karşı taraf vekili tespit edilirse seçim otomatik olarak **Var** olur ve bulunan bilgiler doldurulur. Seçim taslaklarla birlikte kaydedilir.

## v1.27.0 / Mobil PWA v27 — Güncelleme Notu (28.12.2026)

### Düzeltilen hatalar
- **Güncelleme döngüsü:** "Şimdi Güncelle" veya "Manuel İndir" sonrası program yeniden açıldığında "Yeni sürüm hazır (v1.26.0) — şu an kullandığınız sürüm v1.25.1" uyarısı tekrar çıkıyordu. Sebep: GitHub Release etiketi, uygulamanın içindeki sürümden bağımsız olarak önceki Release'in numarasını bir artırarak veriliyordu (uygulama v1.25.1 iken Release v1.26.0 oldu). Artık Release etiketi doğrudan `uyap_web.py` içindeki `APP_VERSION` değerinden alınır; etiket ile .exe içindeki sürüm her zaman aynıdır. Bu sürümün Release etiketi **v1.27.0**, uygulama rozeti **v1.27.0**'dır; güncel sürümde sarı güncelleme uyarısı çıkmaz.
- **Adi Senet mahiyet kodu:** Adi senet XML'inde 11.12.2026 `exchange.dtd` ve `KodluBilgilerData.xml` içinde bulunmayan `mahiyetKodu="1401"` yazılıyordu. Genel Haciz (Örnek 7) için geçerli olan `1407` ("Diğer - Örnek 7") kodu kullanılıyor; masaüstü ve mobil adi senet XML'i artık 0 DTD hatası verir.

### Korunan
- Sorumluluk reddi metni ve v1.25.0 / Mobil PWA v25 ile gelen tüm özellikler aynen korunmuştur.

## v1.25.1 / Mobil PWA v26 — Güncelleme Notu (28.12.2026)

### Değişiklikler
- **Sorumluluk reddi metni güncellendi:** Ana ekranda "© Her hakkı saklıdır · Av. MEHMET ÜNVER" satırının altındaki uyarının metni, yazı boyutu, kalınlığı ve çerçevesi aynı kalacak şekilde şu şekilde düzeltildi: "UYARI — SORUMLULUK REDDİ: Bu uygulama tamamen ücretsiz olup hiçbir ticari amaç güdülmemektedir; hiçbir hukuki veya mali sorumluluk kabul edilmez. Tüm işlem ve veriler icra takibini başlatan avukat tarafından oluşturulmuştur. Lisans Sahibinin bu konuda hiçbir sorumluluğu bulunmadığı gibi, UYAP üzerinden kullanıcı avukat tarafından başlatılacak takiplerde Lisans Sahibinin herhangi bir sorumluluğu bulunmamaktadır; gerekli kontrolleri sağlamadan UYAP'a yükleme yapmak tamamen kullanıcının kendi sorumluluğundadır."
- Masaüstü ve Mobil PWA'da aynı metin gösterilir; başka işlev değişikliği yoktur.

## v1.25.0 / Mobil PWA v25 — Güncelleme Notu (28.12.2026)

### Yeni özellikler
1. **Evrak – Takip Yolu Uyuşmazlığı Uyarısı (tüm takip yolları):** Yüklenen evrakın türü (bono, çek, ilam, ipotek/rehin, kira sözleşmesi, nafaka kararı, banka kredi sözleşmesi/hesap kat ihtarnamesi, genel alacak) tespit edilir (`tespit_edilen_evrak_turu` + anahtar kelime/alan tabanlı yedek sınıflandırıcı). Seçili takip yoluyla uyuşmazsa **“Evrak – Takip Yolu Uyuşmazlığı Uyarısı”** penceresi açılır (örn. Örnek 7 Genel Haciz'e bono yüklenirse: “Normalde Kambiyo Senetlerine Mahsus Haciz Yolu (Örnek 10) uygulanır…”). **“Doğru Takip Yoluna Geç”** önerilen sekmeye geçer ve okunan bilgileri aktarır; **“Bu Yolla Devam Et (Onaylıyorum)”** seçili yolla devam eder.
2. **Banka Alacaklı / GKS & Hesap Kat paneli:** Genel Haciz (Örnek 7) ve İpotek & Rehin (Örnek 6/8/9) sekmelerinde **“🏦 Banka Alacaklı / GKS & Hesap Kat”** paneli eklendi; banka sözleşmesi veya hesap kat ihtarnamesi okununca otomatik açılır. İşlemiş temerrüt faizi, **%5 BSMV** (otomatik = işlemiş faiz × %5, elle değiştirilebilir), sözleşme faiz oranı, noter hesap kat ihtarname tarihi ve yevmiye no alanları. %5 BSMV, UYAP XML'e ayrı alacak kalemi olarak yazılır (KodluBilgilerData.xml: **7177 BSMV** ilamsız, **7178 BSMV** ilamlı). TBK m. 583 (kefalet limiti/tarihi) ve İİK m. 150/ı (noter tasdikli hesap özeti tebliği) bilgi kutuları gösterilir.
3. **Çek ibraz süresi (TTK m. 796) ve bono protesto (TTK m. 714) uyarıları:** Çekte ibraz tarihi boşsa amber uyarı; keşide ile ibraz arası aynı yerde 10 günü, farklı yerde 1 ayı aşarsa “süresinde ibraz edilmeyen çekle kambiyo takibi yapılamaz, Genel Haciz (Örnek 7) değerlendirin” uyarısı. Bonoda ciranta/avalist varsa TTK m. 714 ödememe protestosu uyarısı.
4. **Ek Borçlu / Müteselsil Kefil / Ciranta / Avalist:** Tüm takip yollarında **“➕ Ek Borçlu / Kefil / Ciranta / Avalist Ekle”** bölümü (sıfat, ad/unvan, TC/VKN, adres, UETS; kefilde kefalet limiti ve tarihi). Her ek borçlu XML'e ayrı `<taraf>` (Borçlu) olarak yazılır ve alacak kalemlerine bağlanır; 2+ borçlu olduğunda takip açıklamasına **“Tahsilde tekerrür olmamak kaydıyla”** şerhi eklenir.
5. **Taslak Kaydet / Taslak Yükle:** Üst çubukta **“💾 Taslak Kaydet”** ve **“📂 Taslak Yükle”**; tüm form `uyap-taslak-YYYYMMDD-HHMM.json` olarak indirilir ve geri yüklenir. Değişiklikler ayrıca tarayıcıda otomatik saklanır; yeniden açılışta kaydedilmemiş taslak varsa “Devam Et / Yoksay” sorulur. API anahtarları taslağa yazılmaz.
6. **XML öncesi ek belge kontrol listesi:** XML öncesi önizleme ve Taraf Kimlik / MERSİS / VKN kontrol pencerelerinde takip türüne göre **“📎 UYAP'a Eklenecek Belgeler”** listesi (kambiyo, ilamlı, genel haciz/banka, kira/tahliye, nafaka, ipotek & rehin).
7. **Sorumluluk reddi uyarısı:** Ana ekranda “© Her hakkı saklıdır · Av. MEHMET ÜNVER” satırının hemen altına kalın, büyük puntolu ve kırmızı çerçeveli uyarı eklendi: “UYARI — SORUMLULUK REDDİ: Bu uygulama tamamen ücretsiz olup hiçbir ticari amaç güdülmemektedir; hiçbir hukuki veya mali sorumluluk kabul edilmez. Tüm işlem ve veriler ilgili avukat tarafından oluşturulmuştur; gerekli kontrolleri sağlamadan UYAP'a yükleme yapmak tamamen kullanıcının kendi sorumluluğundadır.”

### Düzeltilen hatalar
- **Mobil–Masaüstü çek faiz başlangıcı eşitliği:** Mobilde çekin ibraz tarihi boşsa faiz başlangıcı artık keşide (düzenleme) tarihinden alınır (masaüstü ile aynı kural). Bono faizi mobilde de masaüstündeki gibi **vade + 1 gün**den, çek faizi **ibraz tarihinden** başlar; otomatik karşılaştırmada faiz başlangıcı, gün sayısı ve kuruş tutarları birebir aynıdır.
- Ek borçlu/BSMV eklenirken üretilen XML kimlik numaralarının, tarih ekli faiz kalemi kimliklerinden (örn. `kalem_faiz_1_01012026`) etkilenip gereksiz büyük numara alması önlendi.

### Korunan özellikler
TTK m. 676 çoklu bono/çek okuma ve Bono 2+ faiz/alan eşitliği, dönemsel faiz (ayrı 7182 satırları), TBK m. 100 kısmi ödeme, döviz TCMB kurları, Excel/CSV toplu XML, müvekkil profilleri, yetkili icra dairesi yardımcısı, İpotek & Rehin, (netten hesaplanmıştır), UETS, ✓ Doğrudur, Word/PDF, Borçlu Vekili / Tebligat Muhatabı, Taraf Kimlik kontrolü.
