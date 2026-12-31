## v1.40.1 (Masaüstü) / Mobil PWA v44 — 2026-12-31

### Güncelleme Notu
- **Düzeltme — masaüstü çek formu:** Masaüstünde çek numarası, seri kodu, banka, şube, ödeme yeri, karşılıksızdır şerhi tarihi ve şerh türü alanları CSS kuralı nedeniyle görünmüyordu. Bu alanlar artık çek takibinde görünür ve elle doldurulabilir; diğer takip türlerinde gizli kalır.
- **Korunanlar:** v1.40.0'daki tüm özellikler, TL, EUR, USD, GBP, CHF, mevcut takip türleri ve kişisel vekil kayıtları korunur. Mobil çek formu aynı alanları göstermeye devam eder.

## v1.40.0 (Masaüstü) / Mobil PWA v43 — 2026-12-31

### Güncelleme Notu
- **Çek formu:** Masaüstü ve mobilde İbraz Tarihi, Çek Numarası, Seri Kodu, Düzenleyen Banka, Şube, Karşılıksızdır Şerhi Tarihi ve Şerh Türü alanları düzenlendi. Seri Kodu çek numarasından ayrıldı; eski taslak ve arşiv kayıtları yeni alanlara taşınır.
- **Karşılıksızdır şerhi:** Şerh tarihi, kullanıcı değiştirene kadar İbraz Tarihi ile aynı gelir; faiz hesabı yine ibraz tarihinden başlar. Şerh Türü (Karşılıksız (para yetersizliği), Hesap kapalı, İmza farklı, Diğer) talep metnine yazılır. İmza farklı seçildiğinde işlemi engellemeyen sarı uyarı gösterilir.
- **Otomatik okuma ve elle tamamlama:** Çek bilgileri önce cihazda okunur, eksik kalanlar maskelenmiş Gemini ile tamamlanır; Yapay Zekâsız Mod korunur. Okunamayan alanlar elle girilebilir. Mevcut Ödeme Yeri, Hesap/Koçan No, Şube Kodu ve Karşılıksız Kalan alanları korundu.
- **Okuma düzeltmeleri:** Masaüstünde otomatik okunan CHF çeklerde tutarın sayı olarak işlenememesi, mobilde yalnızca "ÇEK" başlığı bulunan belgelerin yerel olarak tanınmaması düzeltildi.
- **Zamanaşımı:** Bonoda düzenleyene karşı 3 yıl, hamilin cirantalara başvurusunda 1 yıl ve cirantalar arası rücuda 6 ay (TTK m. 778/1-h, 749, 779); çekte ibraz süresinin bitiminden itibaren 3 yıl (TTK m. 814) uygulanır. Çek ibraz süreleri TTK m. 796'ya göre hesaplanır; yer bilinmiyorsa 1 ay kabul edilir ve bu durum belirtilir. Borçluların rolleri ayrı seçilebilir; TTK m. 732 sebepsiz zenginleşme süresi gösterilir.
- **Zamanaşımı karar kartı:** Zamanaşımına uğramış görünen takipte XML'den önce, hiçbiri önceden seçili olmayan üç seçenek sunulur: kambiyo takibi Örnek 10 ile devam (İİK m. 168/5), tutar, para birimi, faiz ve tarafları koruyarak genel haciz Örnek 7'ye geçiş veya Vazgeç/Düzenle. Çek %10 tazminatı, komisyon ve diğer kambiyo kalemleri yalnızca kullanıcı işaretlerse korunur. Seçim arşive kaydedilir.
- **Genel haciz, kira, nafaka ve rehin:** Alacak satırlarında UYAP kodu elle seçilebilir; nafakanın otomatik aylık kalemleri için de kod seçimi vardır. Genel hacizde dövizli alacakların para birimi XML'e, önizlemeye ve talep metnine doğru yazılır; farklı para birimleri ayrı gösterilir.
- **Mobil tutar düzeltmesi:** Mobil genel haciz, kira ve nafaka takiplerinde "10.000,00" gibi binlik ayraçlı tutarların sıfır sayılmasına neden olan hata düzeltildi.
- **Birden fazla alacaklı:** Arşivde ve ihtiyati haciz dilekçesinde (Word ve PDF) tüm alacaklılar sırasıyla gösterilir.
- **Windows paketi ve çevrimdışı mobil:** Yeni çek ve zamanaşımı dosyaları EXE paketine ve mobil çevrimdışı önbelleğe eklendi.
- **Korunanlar:** TL, EUR, USD, GBP, CHF tutarları, bono takipleri, İİK 170 ilamında 9227 varsayılan tazminat kodu, mevcut takip türleri ve kişisel vekil kayıtları korunur.

## v1.39.0 (Masaüstü) / Mobil PWA v42 — 2026-12-31

### Güncelleme Notu
- **İlamda taraf ayrıştırma düzeltmesi:** PDF metninde DAVACI / DAVALI başlığı ile taraf adının ayrı satırlarda olduğu kararlarda, bir şirketin adından sıra numaralı ikinci ve hatalı bir alacaklı oluşabiliyor, borçlu adına alacaklının adı karışabiliyordu. Masaüstü ve mobil artık birden fazla satıra yayılan adları birleştirir, baştaki sıra numarasını ve kimlik ekini addan temizler, şirketleri Kurum, gerçek kişileri Kişi olarak kaydeder. Mobilde yapay zekânın tek alanda birleştirdiği davacılar ayrılır; tekrar eden aynı vekalet ücreti ve yargılama gideri kalemleri tek satırda tutulur.
- **Kişi / Kurum ayrımı:** Adında "Ayşe" gibi harf dizileri bulunan gerçek kişilerin masaüstünde hatalı olarak Kurum sayılmasına yol açan kural düzeltildi.
- **İİK 170 imzaya itiraz tazminatı:** Varsayılan UYAP kodu **9227 - Kötü Niyet Tazminatı**dır. Kararda açıkça "icra inkâr tazminatı" yazıyorsa **9472 - İcra İnkâr Tazminatı** seçilir. Kararda yalnızca "tazminat" veya "kötü niyet tazminatı" geçiyorsa 9227 kullanılır. İki ifade birlikte geçiyorsa sarı uyarı gösterilir: "kod ilamdaki ifadeye göre kontrol ediniz". **İİK 67 itirazın iptali** ilamlarında icra inkâr tazminatı **9472** olarak kalır; davanın reddi nedeniyle hükmedilen kötü niyet tazminatı 9227'dir.
- **Elle kod seçimi:** Masaüstü ve mobilde "%20 Tazminat (İlamdan)" kartına belirgin bir UYAP kodu seçim listesi eklendi (9472 İcra İnkâr, 9227 Kötü Niyet ve mevcut diğer kodlar). İlam tablosundaki her satırın kodu da değiştirilebilir. Elle seçilen kod, XML'e uygun alacak kalemi adı ve kod türüyle yazılır; otomatik açıklama güncellenir, kullanıcının kendisinin yazdığı açıklama korunur.
- **Elle seçimin korunması:** Elle seçilen kod yeniden okumada veya yeniden hesaplamada değişmez; sayfa yenilendikten sonra taslakta ve aynı kararın yeniden okunmasında korunur. Oluşturulan XML'in kalem kodları arşiv kaydına da yazılır.
- **Yapay Zekâsız Mod:** Masaüstünde bu mod açıkken de ilam okumasında Gemini kullanılabiliyordu. Artık masaüstünde ilam yalnızca yerel olarak okunur.
- **Windows paketi:** EXE içine önceki pakette eksik olan masaüstü arayüz dosyaları (v136.js, v138.js) ve yeni v139.js eklendi.
- **Korunanlar:** TL, EUR, USD, GBP, CHF tutarları, mevcut takip türleri ve kişisel vekil kayıtları korunur. Çek formu ve zamanaşımı çalışmaları bu sürüme alınmadı.

## v1.38.0 (Masaüstü) / Mobil PWA v41 — 2026-12-31

### Güncelleme Notu
- **Birden fazla davacı / alacaklı:** İlamda birden fazla davacı veya davalı varsa (ör. şirket ile birlikte davacı olan gerçek kişi) kararın tamamı taranır; başlıktaki DAVACI / DAVALI satırları, numaralı ek taraflar, "ve" ile bağlı isimler ve gerekçedeki önceki takip tarafları birlikte değerlendirilir. Müvekkil tarafındaki herkes alacaklı, karşı taraftaki herkes borçlu olarak forma gelir. Her taraf için Kişi / Kurum ayrımı TC (11 hane), VKN (10 hane) veya MERSİS (16 hane) ve unvandaki şirket ifadelerine göre yapılır.
- **Örnek:** A C Invest İnşaat Turizm Ticaret Ltd. Şti. ve Nihat Ceylan'ın davacı olduğu imzaya itiraz ilamında artık 2 alacaklı (şirket = Kurum, Nihat Ceylan = Kişi) oluşur; borçlu Investment Alanya Homes Ltd. Şti. ve 30.000 EUR tazminat satırı değişmez.
- **➕ Alacaklı Ekle:** Masaüstü ve mobilde, tüm takip türlerinde (bono, çek, ilam, kira, nafaka, genel haciz, rehin) alacaklı kartının altına "➕ Alacaklı Ekle" düğmesi eklendi. Sınırsız sayıda ek alacaklı kartı açılabilir; her kart mevcut alacaklı kartıyla aynı alanları (Kişi/Kurum, TC/VKN, ad/unvan, MERSİS, vergi dairesi, adres, il/ilçe, UETS, IBAN) taşır ve "Sil" ile kaldırılabilir. Mevcut "Borçlu Ekle" düğmesi korundu.
- **Taraf seçimi:** İlamda "Davacı Lehine" / "Davalı Lehine" seçimi değiştirildiğinde alacaklı ve borçlu listeleri yeni tarafa göre güncellenir; önceki seçimden kalan karşı taraf isimleri borçlu listesinde kalmaz.
- **XML:** Her ek alacaklı, DTD'ye uygun olarak ayrı bir taraf kaydı (rolID 21 ALACAKLI) olarak yazılır. Seçili alacaklı vekili her alacaklıya bağlanır; alacak kalemleri tüm alacaklılara bağlanır. Tutar ve para birimleri (TL/EUR/USD/GBP/CHF) değişmez.
- **Önizleme, arşiv, ihtiyati haciz dilekçesi, taslak ve kontrol raporu:** Önizleme ve takip talebi tüm alacaklıları gösterir; arşiv kaydında ve ihtiyati haciz dilekçesinde alacaklılar "ve" ile birlikte yazılır; taslak kaydet/geri yükle ek alacaklı kartlarını korur; kontrol raporu ek alacaklıların kimlik bilgilerini de denetler.
- **Korunanlar:** v1.37.0 davranışı, önceki XML üretimi ve kişisel vekil kayıtları korunur. Çek formu ve zamanaşımı çalışması ayrı saklandı; bu sürüme alınmadı.

## v1.37.0 (Masaüstü) / Mobil PWA v40 — 2026-12-31

### Güncelleme Notu
- **İmzaya itiraz ilamı, gerekçedeki döviz tutarı:** Hükümde yalnız "asıl alacağın %20'si oranında tazminat" yazıp tutar ve para birimi gerekçede geçen kararlarda, hüküm maddeleri "1-Davacının" biçiminde bitişik yazıldığı için tek parça sayılıyordu. Bu yüzden yargılama giderindeki 1.998,60 TL asıl alacak sanılabiliyor, gerekçedeki 150.000,00 EURO ile bağ kurulamıyordu. Artık hüküm maddeleri ayrılır; gerekçe dahil kararın tamamı taranır. Gerçek yerleşimli örnekte tazminat 30.000,00 EUR olarak, satır para birimi EUR ile hesaplanır. Açıklama: "Alanya İcra Dairesi 2025/5422 E. takip konusu 150.000,00 EUR asıl alacağın %20'si — İİK m. 170/3 uyarınca hükmedilen tazminat".
- **Yargılama gideri:** Hükümde "yargılama gideri" yerine "yargılama aşamasında yapılan ... toplam" yazan kalem de 8709 olarak okunur; tutar toplam tutardır (2.116,10 TL). Mobil yerel okuyucu bu gideri tabloya ekler.
- **Hazine kalemleri:** %10 para cezası ve Hazineye irat kaydedilen harç müvekkil alacağına eklenmez.
- **Kararın tamamı tek istek:** Masaüstü ve mobil, kararın tüm sayfalarını (başlık, taraflar, iddia/savunma, gerekçe ve hüküm) tek Gemini isteğinde gönderir. İtiraz ilamı dışındaki metinlerin 28.000 karakterde kesilmesi kaldırıldı. İstem, hükümdeki "asıl alacağın %20'si", "takip konusu alacak" gibi göndermelerin gerekçedeki tutar, para birimi, icra dosyası ve tarihlerle çözülmesini ister.
- **Doğrulama uyarısı:** "Doğrula: okunamayan_alanlar[0]" yerine okunamayan alanın kendi açıklaması gösterilir.
- **Elle giriş:** İlam kalem tablosunda ve genel haciz kalemlerinde her satır ve yeni eklenen satır için Para Birimi seçimi (TL/EUR/USD/GBP/CHF) vardır. "Tutar (TL)" başlığı "Tutar" oldu. Toplamlar para birimine göre ayrı gösterilir. Döviz satırında mevcut döviz faizi uygulanır; XML tutarTur satırın para birimine göre yazılır.
- **Açıklama:** İlam kalemlerinde satır açıklaması düzenlenebilir. 9227/9472 ve İİK 170 tazminat satırları otomatik açıklamayla gelir; kullanıcı değiştirebilir. Açıklama XML'de alacakKalemKodAciklama ve aciklama alanlarına, uzunluk sınırı içinde yazılır.
- **Korunanlar:** Önceki XML üretimi, taslak, arşiv ve kişisel vekil kayıtları korunur. Çek formu ve zamanaşımı çalışması bu sürüme alınmadı; ayrıca sürdürülecek.

## v1.36.0 (Masaüstü) / Mobil PWA v39 — 2026-12-31

### Güncelleme Notu
- **Yüklemeden önce kontrol raporu:** Masaüstü ve mobil PWA'da XML oluşturulurken, takip talebi önizlemesinin üstünde engellemeyen bir kontrol raporu gösterilir. T.C. Kimlik ve VKN sağlama toplamı, IBAN mod-97 kontrolü, MERSİS biçimi (16 hane), tutarsız veya imkânsız tarihler (vade tanzimden önce, takip tarihi vadeden önce, gelecek tarih), eksik zorunlu alanlar, sıfır veya eksi tutar ve para birimi uyuşmazlığı listelenir. Hatalar kırmızı, uyarılar sarıdır. Rapor XML oluşturmayı durdurmaz.
- **Zamanaşımı ve süre uyarısı:** Bono ve çek için vadeden itibaren 3 yıllık zamanaşımı (TTK m. 749), ilam için karar tarihinden itibaren 10 yıllık zamanaşımı (İİK m. 39) kontrol edilir. Süre dolmuşsa veya bitmesine 90 gün ya da daha az kalmışsa uyarı verilir. Çekte ibraz süresi (TTK m. 796: keşide tarihinden itibaren aynı yerde 10 gün, farklı yerde 1 ay, yurt dışında 3 ay) keşide yeri ve ödeme yeri birlikte varsa buna göre, yoksa genel olarak hatırlatılır. Uyarılar yalnızca bilgilendirme amaçlıdır ve "kontrol ediniz" der; kesilme, durma gibi süre hesabını değiştiren durumlar hesaplanmaz.
- **Mükerrer takip uyarısı:** Yerel arşivde aynı borçlu (T.C. Kimlik / VKN) ve aynı senet (tutar ve vade) veya aynı ilam esas numarası varsa kontrol raporunda uyarı çıkar. Uyarıdaki **Arşiv kaydını aç** bağlantısı ilgili arşiv kaydını gösterir. Az önce oluşturulan kayıt, aynı önizlemede mükerrer sayılmaz.
- **Otomatik yedekleme:** Arşiv, vekiller ve taslaklar yerel olarak yedeklenir. API anahtarları varsayılan olarak yedeğe alınmaz. Masaüstünde yedekler uygulama klasöründeki `yedekler/` klasörüne yazılır; son 10 yedek saklanır, içerik değişmediyse yeni otomatik yedek oluşturulmaz. **Şimdi Yedekle** ile elle yedek alınabilir. Mobilde yedek yoksa veya son yedekten 7 gün geçtiyse hatırlatma çıkar; **Yedeği indir** tek dokunuşla JSON yedek indirir. Her iki platformda yedek dosyası geri yüklenebilir; geri yükleme mevcut kayıtları silmez ve aynı kaydı ikinci kez eklemez.
- **İnternetsiz çalışma:** Mobil PWA, pdfjs dahil tüm dosyaları önbelleğe alır ve internet yokken açılır. XML oluşturma çevrimdışı çalışır. TCMB kur ve faiz için son bilinen değerler kullanılır ve **Çevrimdışı – son bilinen kur (tarih)** notu gösterilir. Çevrimdışıyken yapay zekâ ile belge okuma kapalıdır ve bu durum açık bir mesajla bildirilir. Önbellek sürümü PWA v39 olarak yenilendi; yeni sürümler gelmeye devam eder.
- **Korunanlar:** Önceki XML üretimi, önizleme, taslak, arşiv, çoklu vekil ve dövizli ilam davranışı korunur. Kişisel vekil kayıtları üzerine yazılmaz.

### Nasıl Güncellersiniz?
- **Masaüstü:** Uygulamayı açtığınızda otomatik güncellenir veya [v1.36.0 Windows .exe](https://github.com/avast197942/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI/releases/download/v1.36.0/UYAP-XML-Kolay-Icra-Takip.exe) dosyasını indirin.
- **Telefon (Mobil PWA v39):** [Mobil PWA v39](https://avast197942.github.io/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI/) sayfasını **Brave** tarayıcısında yenileyin.

---

## v1.35.3 (Masaüstü) / Mobil PWA v38 — 2026-12-31

### Güncelleme Notu
- **Taslak uyarısının her açılışta tekrarlanması düzeltildi:** Masaüstü ve mobil PWA'da **Yoksay** düğmesine basıldığında ilgili otomatik taslak silinir ve yoksayıldığı kaydedilir. Aynı taslak, uygulama yeniden açıldığında bir daha sorulmaz; önceki sürümlerden kalan taslaklar için de geçerlidir.
- **Yoksay sırasında bekleyen kayıt:** Henüz tamamlanmamış otomatik kayıt iptal edilir, böylece yoksayılan taslak hemen yeniden oluşturulmaz.
- **Boş formların otomatik kaydedilmesi engellendi:** Açılışta ve otomatik güncellemelerde boş veya varsayılan form kaydedilmez. Yalnızca kullanıcının girdiği veya belgeden okunan anlamlı veriler otomatik kaydedilir.
- **Yeni taslaklar:** Daha sonraki bir oturumda yeni bir kaydedilmemiş çalışma varsa uygulama yalnızca bu yeni taslak için sorar.
- **Devam Et korundu:** Taslak, girilen bilgiler ve seçilen vekillerle birlikte geri yüklenir. Yalnızca vekil seçiminin değiştirildiği taslaklar da saklanır.
- **Kayıtlı taslaklar ve arşiv:** **Taslak Kaydet / Taslak Yükle** ile elle kaydedilen taslaklar ve yerel arşiv bu düzeltmeden etkilenmez.
- **Dövizli ilamlarda kur açıklaması düzeltildi:** Masaüstü ve mobilde, ilam kalemleri otomatik olarak yabancı para biriminde algılandığında takip talebine takip tarihindeki TCMB efektif satış kuru, **Takip tarihindeki karşılığı: 1 EUR = … TL Harca Esas Değer … TL** ve **fiili ödeme günündeki efektif satış kuru üzerinden tahsili** açıklaması eklenir. Bu açıklama daha önce eksikti.
- **Birden fazla para birimi:** Her yabancı para birimi için ayrı açıklama eklenir; Harca Esas Değer yalnızca ilgili dövizdeki kalemlerden (işlemiş faizleri dahil) hesaplanır. Vekalet ücreti ve yargılama gideri gibi TL kalemler çevrilmeden ayrıca listelenir. Mevcut kur açıklaması tekrarlanmaz; ilamın faiz kuralları, yalnızca TL içeren ilamlar ve dövizli bonolar değişmez.
- **Mobilde geçmiş tarihli kurlar:** Geçmiş tarihli takiplerde kullanılmak üzere TCMB efektif satış kurlarının geçmiş kayıtları mobil uygulamaya eklendi.
- Mobil uygulama önbelleği PWA v38 olarak yenilendi.

---

## v1.35.2 (Masaüstü) / Mobil PWA v37 — 2026-12-31

### Güncelleme Notu
- **İlamdan takip bilgisi okuma hatası düzeltildi:** İmzaya itiraz (İİK 170 / 68/a), borca itiraz (İİK 169/a) ve menfi tespit (İİK 72) kararlarında tazminat, masaüstü ve mobilde doğrudan ilamdan hesaplanır. İcra dairesi ve dosya numarası, önceki takibin alacaklısı ve borçluları, senet tanzim ve vade tarihleri, asıl alacak ve tazminat oranı ilamdan alınır; ödeme emri yüklemek gerekmez.
- **Döviz desteği:** Masaüstü ve mobilde tüm ilam türlerinde, yerel ve yapay zekâ ile belge okumada EURO/EUR/€, USD/Dolar/$, GBP/Sterlin ve CHF tutarları TL'ye çevrilmeden okunur. Tutar ve para birimi mevcut UYAP döviz alanlarına yazılır; %20 tazminat ilamdaki para birimiyle hesaplanır.
- **Aynı takipte farklı para birimleri:** Örneğin 30.000,00 EUR tazminat, 10.000,00 TL karşı vekalet ücreti ve 2.500,00 TL yargılama gideri XML'de, önizlemede, Word ve PDF çıktılarında ayrı satırlarda kendi para birimleriyle gösterilir. Toplamlar her para birimi için ayrı verilir; farklı para birimleri toplanmaz. Faiz, her kalemin para birimine göre hesaplanır.
- **Ortak tazminat kartı:** Kartın başlığı **%20 Tazminat (İlamdan)** olarak genelleştirildi. İsteğe bağlı **Evet, yükle / Hayır, ilamdakiyle devam et** karşılaştırması korunur.
- **Taraf ve UYAP kodu:** Tazminat yalnızca kayıtlı vekilin müvekkili lehineyse yeni takibe eklenir. İİK 170 kapsamında alacaklı aleyhine verilen tazminat, UYAP tablosunda bu maddeye özel kod bulunmadığından mevcut **9227 kötü niyet tazminatı** koduyla; karşı yöndeki alacaklı lehine tazminat **9472** koduyla yazılır.
- **Para cezası:** Hazineye ait %10 para cezası yalnızca bilgi olarak gösterilir; müvekkilin alacağına eklenmez.
- **Korunanlar:** Önceki TL itirazın iptali hesaplamaları, çoklu vekil, taslaklar ve arşiv korunur.

### Nasıl Güncellersiniz?
- **Masaüstü:** Uygulamayı açtığınızda otomatik güncellenir veya [v1.35.2 Windows .exe](https://github.com/avast197942/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI/releases/download/v1.35.2/UYAP-XML-Kolay-Icra-Takip.exe) dosyasını indirin.
- **Telefon (Mobil PWA v37):** [Mobil PWA v37](https://avast197942.github.io/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI/) sayfasını **Brave** tarayıcısında yenileyin.

---

## v1.35.1 (Masaüstü) / Mobil PWA v36 — 2026-12-31

### Güncelleme Notu
- **Taslakta vekil seçimi:** Masaüstü ve mobilde, seçilen birden fazla vekilin otomatik taslağa ve indirilen taslak dosyasına kaydedilmemesi düzeltildi. Sayfa yenilendikten veya dosya yüklendikten sonra taslaktaki vekiller geri yüklenir.
- **Arşivden geri yükleme:** Yerel arşive vekil seçimi kaydedilir. Her arşiv kaydına **↩ Vekilleri Geri Yükle** düğmesi eklendi. Önceki arşiv kayıtlarında vekiller adlarıyla eşleştirilir.
- **Masaüstü tek vekil:** Varsayılan vekille açılan takipte, v1.34.0'daki gibi kayıtlı vekil bilgileri ve ilçe kodu kullanılır.
- **Korunanlar:** Önizleme, Word, PDF, ihtiyati haciz dilekçesi, UETS doldurma ve Vekilsiz / Asil Takip davranışı korunur.

### Nasıl Güncellersiniz?
- **Masaüstü:** Uygulamayı açtığınızda otomatik güncellenir veya [v1.35.1 Windows .exe](https://github.com/avast197942/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI/releases/download/v1.35.1/UYAP-XML-Kolay-Icra-Takip.exe) dosyasını indirin.
- **Telefon (Mobil PWA v36):** [Mobil PWA v36](https://avast197942.github.io/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI/) sayfasını **Brave** tarayıcısında yenileyin.

---

## v1.35.0 (Masaüstü) / Mobil PWA v35 — 2026-12-31

### Güncelleme Notu
- **Çoklu vekil ve ofis modu:** Ayarlar bölümüne **➕ Vekil Ekle** eklendi. Ofisteki avukatlar sınırsız sayıda eklenebilir, düzenlenebilir ve silinebilir. Her vekil için Ad Soyad, TC, Baro, Sicil No, UETS, Adres ve isteğe bağlı kendi Gemini anahtarı girilir. Bir vekil **Varsayılan** olarak işaretlenir; varsayılan vekil silinirse başka bir vekil varsayılan olur.
- **Takipte vekil seçimi:** Her takip türünde kayıtlı vekiller onay kutusuyla seçilir. Varsayılan vekil önceden işaretlidir ve tek başına takip açabilir; diğer vekiller de işaretlenebilir. Seçilen tüm vekiller alacaklı vekili olarak XML'e, önizlemeye ve ihtiyati haciz dilekçesine yazılır. "Vekilsiz / Asil Takip" seçeneği korunur. Seçim taslakta ve yerel arşivde saklanır.
- **Yerel saklama:** Vekil listesi yalnızca bu bilgisayarda veya telefonda saklanır. Önceki sürümde kayıtlı vekiller ve Gemini anahtarı otomatik taşınır. Liste JSON olarak dışa ve içe aktarılabilir; API anahtarları varsayılan olarak dışa aktarılmaz, istenirse dahil edilir.
- **Taraf tespiti:** İlamda taraf tespiti kayıtlı tüm vekillerle yapılır. İlamda adı geçen kayıtlı vekiller o takip için otomatik işaretlenir.
- **Gemini anahtarı:** Önce seçili vekilin kendi anahtarı (varsayılan vekilden başlayarak), sonra **Ofis Ortak Gemini Anahtarı** kullanılır. Kota veya yetki hatasında sıradaki anahtara geçilir. Kullanılan kaynak küçük bir notta gösterilir; anahtarın kendisi gösterilmez. Yapay Zekâsız Mod tüm yapay zekâ kullanımını engellemeye devam eder.
- **Vekil UETS adresi:** İlam veya yüklenen diğer belgelerde vekil UETS adresi (ör. 12345-12345-12345) önce yerelde okunur; yapay zekâ okuması varsa onun bulduğu UETS de kullanılır. Ad veya TC ile eşleşen kayıtlı vekilin UETS alanı bu takipte doldurulur. Ayarlar'daki kayıtlı UETS boşsa önceden doldurulur. Kayıtlı UETS farklıysa engellemeyen bir kart çıkar: "İlamdaki UETS adresi farklı: X — kayda işlensin mi? Evet / Hayır". Hayır seçilirse kayıt değişmez. Kayıtlı olmayan vekilin (ör. karşı vekil) UETS adresi ilgili karşı vekil alanına yazılır.
- **Takip türü düğmeleri:** "⚖️ İhtiyati Haciz Talep Edilebilecekler" ve diğer takip türü düğmelerinin yazısı kutunun dışına taşmayacak şekilde düzeltildi. Uzun yazılar alt satıra geçer. Masaüstü ve mobilde farklı ekran genişliklerinde kontrol edildi.
- **Korunanlar:** Önceki sürümlerin belge okuma, maskeleme, XML üretimi ve vekilsiz takip davranışı korunur.

### Nasıl Güncellersiniz?
- **Masaüstü:** Uygulamayı açtığınızda otomatik güncellenir veya [v1.35.0 Windows .exe](https://github.com/avast197942/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI/releases/download/v1.35.0/UYAP-XML-Kolay-Icra-Takip.exe) dosyasını indirin.
- **Telefon (Mobil PWA v35):** [Mobil PWA v35](https://avast197942.github.io/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI/) sayfasını **Brave** tarayıcısında yenileyin.

---

## v1.34.0 (Masaüstü) / Mobil PWA v34 — 2026-12-30

### Güncelleme Notu
- **Sorumluluk reddi:** Masaüstü ve mobil uygulamadaki "UYARI — SORUMLULUK REDDİ:" bölümünün metni, uygulamanın ücretsiz olduğunu ve kullanım ile UYAP'a yükleme sorumluluğunu daha açık anlatacak şekilde güncellendi. Kalın başlık ve kırmızı, ince yazı görünümü korundu; KVKK bilgilendirmesi değiştirilmedi.

### Nasıl Güncellersiniz?
- **Masaüstü:** Uygulamayı açtığınızda otomatik güncellenir veya [v1.34.0 Windows .exe](https://github.com/avast197942/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI/releases/download/v1.34.0/UYAP-XML-Kolay-Icra-Takip.exe) dosyasını indirip çalıştırabilirsiniz.
- **Telefon (Mobil PWA v34):** [Mobil PWA v34](https://avast197942.github.io/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI/) sayfasını **Brave** tarayıcısında yenileyin.

---

## v1.33.0 (Masaüstü) / Mobil PWA v33 — 2026-12-30

### Güncelleme Notu
- **İlamın tamamı okunur:** İtirazın iptali / takibin devamı ilamlarında UDF, PDF ve fotoğraflardan icra dosyasındaki asıl alacak, takip çıkışı, itirazın iptal edildiği tutar, tazminat oranı, açık TL tazminat, icra dairesi ve dosya numarası çıkarılır. Yapay zekâ ve yerel okuma masaüstü ve mobilde güncellendi; mevcut maskeleme korunur.
- **Ödeme emri olmadan tazminat:** Tazminat sırasıyla ilamdaki açık TL tutarından, itirazın iptal edildiği kısımdan veya ilamdaki asıl alacak / takip çıkışından hesaplanır. Müvekkil lehine icra inkâr tazminatı (9472) veya kötü niyet tazminatı (9227); vekalet ücreti, yargılama giderleri ve diğer lehine kalemlerle birlikte doğrudan eklenir.
- **Ödeme emri:** Yalnızca ilamda hesaplamaya esas tutar yoksa yüklenmesi istenir. Diğer durumlarda "İsteğe bağlı: ödeme emri ile karşılaştır" alanından yüklenebilir; dosya veya tutar farkında uyarı verilir. Ödeme emrinden hesaplanan tazminat da artık otomatik olarak kalemlere eklenir.
- **Düzeltmeler:** Tazminat matrahının açık tazminat tutarı olarak alınması, yerel okunan vekalet ücreti ve yargılama giderlerinin yanlış kalem koduyla aktarılması ve masaüstünde panelin ilam sonucuna bağlanmaması giderildi. Masaüstünde PDF ve fotoğraf ödeme emri yükleme düzeltildi; masaüstü kalem listesine tazminat kodları eklendi. Mobilde PDF ödeme emirleri ve Yapay Zekâsız Mod'da itirazın iptali ilamları yerelde okunabilir.
- **İsteğe bağlı karşılaştırma kartı:** İlamda hesaplamaya esas tutar varsa masaüstü ve mobilde engellemeyen bir kart gösterilir. "Evet, yükle" ödeme emri yükleme alanını açar; yüklenen belge dosya numarası ve tutar açısından karşılaştırılır. "Hayır, ilamdakiyle devam et" kartı kapatır ve hesaplanan tazminatı korur. Kart XML oluşturmayı hiçbir zaman engellemez.
- **Korunanlar:** Asıl alacak tahsilde tekerrürü önlemek için yeni takibe eklenmez. Müvekkil tarafının tespiti, "Okunamadı / Doğrula" ve kesinleşme uyarıları korunur.

### Nasıl Güncellersiniz?
- **Masaüstü:** Uygulamayı açtığınızda otomatik güncellenir veya [v1.33.0 Windows .exe](https://github.com/avast197942/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI/releases/download/v1.33.0/UYAP-XML-Kolay-Icra-Takip.exe) dosyasını indirip çalıştırabilirsiniz.
- **Telefon (Mobil PWA v33):** [Mobil PWA v33](https://avast197942.github.io/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI/) sayfasını **Brave** tarayıcısında yenileyin.

---

## v1.32.0 (Masaüstü) / Mobil PWA v32 — 2026-12-30

### Güncelleme Notu
- **İlamın tamamı okunur:** İtirazın iptali / takibin devamı ilamlarında UDF, PDF ve fotoğraflardan icra dosyasındaki asıl alacak, takip çıkışı, itirazın iptal edildiği tutar, tazminat oranı, açık TL tazminat, icra dairesi ve dosya numarası çıkarılır. Yapay zekâ ve yerel okuma masaüstü ve mobilde güncellendi; mevcut maskeleme korunur.
- **Ödeme emri olmadan tazminat:** Tazminat sırasıyla ilamdaki açık TL tutarından, itirazın iptal edildiği kısımdan veya ilamdaki asıl alacak / takip çıkışından hesaplanır. Müvekkil lehine icra inkâr tazminatı (9472) veya kötü niyet tazminatı (9227); vekalet ücreti, yargılama giderleri ve diğer lehine kalemlerle birlikte doğrudan eklenir.
- **Ödeme emri:** Yalnızca ilamda hesaplamaya esas tutar yoksa yüklenmesi istenir. Diğer durumlarda "İsteğe bağlı: ödeme emri ile karşılaştır" alanından yüklenebilir; dosya veya tutar farkında uyarı verilir. Ödeme emrinden hesaplanan tazminat da artık otomatik olarak kalemlere eklenir.
- **Düzeltmeler:** Tazminat matrahının açık tazminat tutarı olarak alınması, yerel okunan vekalet ücreti ve yargılama giderlerinin yanlış kalem koduyla aktarılması ve masaüstünde panelin ilam sonucuna bağlanmaması giderildi. Masaüstünde PDF ve fotoğraf ödeme emri yükleme düzeltildi; masaüstü kalem listesine tazminat kodları eklendi. Mobilde PDF ödeme emirleri ve Yapay Zekâsız Mod'da itirazın iptali ilamları yerelde okunabilir.
- **Korunanlar:** Asıl alacak tahsilde tekerrürü önlemek için yeni takibe eklenmez. Müvekkil tarafının tespiti, "Okunamadı / Doğrula" ve kesinleşme uyarıları korunur.

### Nasıl Güncellersiniz?
- **Masaüstü:** Uygulamayı açtığınızda otomatik güncellenir veya [v1.32.0 Windows .exe](https://github.com/avast197942/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI/releases/download/v1.32.0/UYAP-XML-Kolay-Icra-Takip.exe) dosyasını indirip çalıştırabilirsiniz.
- **Telefon (Mobil PWA v32):** [Mobil PWA v32](https://avast197942.github.io/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI/) sayfasını **Brave** tarayıcısında yenileyin.

---

## v1.31.0 (Masaüstü) / Mobil PWA v31 — 2026-12-30

### Güncelleme Notu
- **Üst çubuk düzeltmesi:** Masaüstünde başlık ile TCMB, Gemini, maskeleme, ayarlar, yeni belge ve taslak düğmelerinin üst üste binmesi giderildi. Düğmeler dar ekranlarda alt satıra düzenli biçimde geçer. Mobil üst çubuk da kontrol edildi.
- **Maskeleme notu:** Maskeleme ve Yapay Zekâsız Mod notları daha küçük, ince ve tek satırlık hale getirildi; ayrıntılar üzerine gelindiğinde gösterilir.
- **Sorumluluk reddi ve KVKK:** Masaüstü ve mobilde her iki kutu kırmızı çerçeve ve kırmızı yazıyla gösterilir. Metinler inceltilip küçültüldü; yalnızca başlıklar kalın kaldı.
- Bu sürüm yalnızca görünümü değiştirir; uygulama metinleri ve mevcut işlevler korunmuştur.

### Nasıl Güncellersiniz?
- **Masaüstü:** Uygulamayı açtığınızda otomatik güncellenir veya [v1.31.0 Windows .exe](https://github.com/avast197942/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI/releases/download/v1.31.0/UYAP-XML-Kolay-Icra-Takip.exe) dosyasını indirip çalıştırabilirsiniz.
- **Telefon (Mobil PWA v31):** [Mobil PWA v31](https://avast197942.github.io/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI/) sayfasını **Brave** tarayıcısında yenileyin.

---

## v1.30.0 (Masaüstü) / Mobil PWA v30 — 2026-12-30

### Yeni Özellikler
- **Yerel isim maskeleme:** UDF ve metin katmanlı PDF'lerde kişi, şirket ve avukat adları yapay zekâya gönderilmeden önce cihazda rol belirteçleriyle değiştirilir. Büyük/küçük harf, Türkçe karakter farkları, yalnızca soyadı ve şirket kısa adları da kapsanır.
- **Kayıtlı avukatlar:** Ayarlar'daki avukatlar önce yerelde eşleştirilir ve kaydedilmiş avukat belirteçleriyle değiştirilir; müvekkilin davacı veya davalı olduğu, yapay zekâ adları görmeden belirlenir.
- **Geri yükleme:** Yanıttaki tüm belirteçler cihazda geri yüklenir. Geri yüklenemeyen belirteçler pembe **Okunamadı / Doğrula** uyarısıyla gösterilir.
- **Görüntü gönderimi:** Metin katmanlı PDF sayfalarının görüntüsü yerine yalnızca maskeli metni gönderilir. Mobil uygulama PDF ve UDF metnini cihazda okur. Fotoğraf ve metinsiz taramalar önceki gibi, maskelenmeden görüntü olarak gönderilir.
- **Gizlilik bilgilendirmeleri:** Üst çubuk, KVKK bilgilendirmesi ve MUTLAKA BENİ OKU metinleri yeni maskeleme kapsamına göre güncellendi.

### Düzeltilen Hatalar
- UDF ilam okumasında etiket verilmeden yazılmış, mahalle ve sokak/cadde içeren adreslerin bir kısmının açık kalması düzeltildi.
- Masaüstünde kayıtlı avukatların ad/soyad alanları okunuyor ve ilam okunurken taraf tespitine aktarılıyor.
- Mobil uygulamada ilam için UDF okuma ve kayıtlı avukata göre otomatik taraf tespiti tamamlandı.
- Masaüstü bono ve diğer takip okuyucularında, çoklu bono kontrolünde, XML denetiminde ve isteğe bağlı çapraz teyitte gönderilen metinlerin maskelenmesi tamamlandı.
- Çoklu bono, faiz, döviz, Excel ve diğer mevcut takip işlevleri korunarak doğrulandı.

### Nasıl Güncellersiniz?
- **Masaüstü:** Uygulamayı açtığınızda otomatik güncellenir veya [v1.30.0 Windows .exe](https://github.com/avast197942/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI/releases/download/v1.30.0/UYAP-XML-Kolay-Icra-Takip.exe) dosyasını indirip çalıştırabilirsiniz.
- **Telefon (Mobil PWA v30):** [Mobil PWA v30](https://avast197942.github.io/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI/) sayfasını **Brave** tarayıcısında yenileyin.

---

## v1.29.0 (Masaüstü) / Mobil PWA v29 — 2026-12-30

### Yeni Özellikler
- **İlamda Müvekkil Tarafını Otomatik Tespit (Davacı / Davalı):** İlam okunurken davacı, davalı ve her iki tarafın vekilleri ayrı ayrı çıkarılır; Ayarlar'da kayıtlı avukat adıyla (Av. ön eki, büyük/küçük harf ve Türkçe karakter farkları yok sayılarak) karşılaştırılır. Müvekkil davalıysa yalnızca davalı lehine hükmedilen kalemler (karşı vekalet ücreti, davalı yargılama gideri, kötü niyet tazminatı) alınır; davacıya hükmedilen kalemler atlanır, borçlu = davacı ve karşı vekil otomatik **Var** olur. Ekranda *"Müvekkiliniz: Davalı/Davacı (otomatik tespit)"* rozeti ve tek tıkla Davacı/Davalı geçişi bulunur; avukat eşleşmezse veya iki tarafta da çıkarsa tahmin yapılmaz, kullanıcıya sorulur.
- **İtirazın İptali İlamlarında %20 Tazminat & Ödeme Emri Kontrolü:** İtirazın iptali / takibin devamı ilamları otomatik tanınır; tazminat alacaklı lehineyse **İcra İnkâr Tazminatı** (9472, İİK m. 67/2), davalı lehineyse **Kötü Niyet Tazminatı** (9227, İİK m. 67/3) olarak yalnızca müvekkil lehineyse hesaplanır. Ödeme emri yükleme alanı açılır, ilam ile ödeme emrindeki icra dairesi ve dosya numarası karşılaştırılır (uyuşmazlıkta kırmızı uyarı + açık onay). Asıl alacak çifte tahsil riskini önlemek için yeni takibe eklenmez; şüpheli alanlar pembe *"Okunamadı / Doğrula"* + ✓ Doğrudur ile işaretlenir.
- **UYAP .udf Doğrudan Okuma Desteği:** İlam, ödeme emri, vekaletname, sözleşme ve tüm yükleme alanları .udf dosyalarını (e-imzalı sign.sgn içerenler dâhil) cihazda doğrudan açar; hiçbir UYAP belgesi değiştirilmez.
- **Yerel-Öncelikli Okuma, Otomatik Maskeleme ve Yapay Zekâsız Mod:** UDF ve metinli PDF'ler önce yerelde kural/regex ile okunur. Yapay zekâya metin gönderilmeden önce TC, VKN, MERSİS, IBAN, telefon ve adres bilgileri [TC_1] vb. belirteçlerle maskelenir ve yanıt dönünce yerelde geri yerleştirilir (isimler taraf tespiti için maskelenmez). Üst çubuğa **Yapay Zekâsız Mod** düğmesi (varsayılan kapalı = yapay zekâ açık ve maskelemeli) eklendi; açıkken Google Gemini'ye sıfır ağ çağrısı yapılır.
- **İhtiyati Haciz Adımı, Yerel Takip Arşivi ve Dilekçe Üretici (Word + PDF):** XML öncesi pencerede *"İhtiyati haciz talebiniz var mı? Evet / Hayır"* adımı eklendi. Oluşturulan takiplerin kısa özeti yalnızca cihazınızda yerel olarak saklanır. Yeni **"İhtiyati Haciz Talep Edilebilecekler"** sekmesinde ad, TC, VKN veya MERSİS ile arama yapılabilir; mahkeme seçimi (Asliye Ticaret varsayılan + diğer mahkemeler) ve zorunlu icra takip numarası girilerek İİK m. 259 teminat paragrafı ve İİK m. 261 (10 gün) hatırlatmalı resmî dilekçe Word ve PDF olarak indirilebilir. *"Arşivi Sil"* ve tekil silme düğmeleri eklendi.
- **Üst Çubukta Canlı Maskeleme / Yapay Zekâsız Mod Rozeti:** Hem masaüstünde *"Gemini OCR aktif"* rozetinin yanında hem de mobilde üst başlıkta yeşil/mavi *"🛡️ Maskeleme aktif: TC, VKN, MERSİS, IBAN, telefon ve adres bilgileri yapay zekâya gönderilmeden önce gizlenir."* notu; Yapay Zekâsız Mod açıldığında ise *"🔒 Yapay Zekâsız Mod: hiçbir belge dışarı gönderilmez"* ibaresi gösterilir.
- **Belirgin Taraf ve Vekil İsimleri:** Ödeme emri okuma ekranında, Takip Talebi önizlemesinde, Word ve PDF çıktılarında alacaklı, borçlu ve vekil isimleri kalın ve büyük puntoyla gösterilir.
- **KVKK Bilgilendirmesi:** Sorumluluk reddi kutusunun hemen altına aynı kalın ve kırmızı çerçeveli stille 6698 sayılı KVKK bilgilendirmesi eklendi; *MUTLAKA BENİ OKU* bölümüne maskeleme ve Yapay Zekâsız Mod açıklaması eklendi.

### Düzeltilen Hatalar & Korunan Davranışlar
- İlamlı takiplerde 9227 (*kötü niyet tazminatı*) kodu 2026 UYAP KodluBilgilerData.xml ve exchange.dtd ile uyumlu olarak eklendi.
- Mevcut tüm takip yolları, çoklu bono TTK m. 676 kuralı, dönemsel 7182 faiz, TBK m. 100, döviz, Excel toplu takip, İpotek & Rehin, banka %5 BSMV, ek borçlu, taslak, Karşı Vekil Yok/Var ve sorumluluk reddi metni korunarak doğrulandı.

---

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
