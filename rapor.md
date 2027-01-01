# RentDesk: Kiralık Daire ve Kiracı Yönetim Sistemi

BLM3041 Veritabanı Lab Projesi

| Grup üyesi | Öğrenci no |
|---|---|
| Erdem Aşık | 23011092 |
| Emir Utku Özgen | 23011032 |
| Zehranur Kaya | 23011107 |

## 1. Proje özeti

RentDesk, ev sahiplerinin dairelerini ve kira gelirlerini, kiracıların ise sözleşmelerini ve ödemelerini takip ettiği bir uygulamadır.

- **Ev sahibi** daire ekler, kirasını günceller, daire siler. Aktif sözleşmelerini, kiracılarının ödeme geçmişini, gelirini ve geciken ödemeleri görür.
- **Kiracı** ilçe ve fiyat aralığına göre daire arar, boş daire için sözleşme yapar, kirasını öder ve ilçelerin ortalama kiralarını inceler.

**Teknolojiler:** PostgreSQL, Python, Streamlit, psycopg 3. ORM kullanılmadı, bütün SQL'ler açık yazıldı. Arayüzden girilen değerler sorgulara her zaman parametre olarak (`%s`) gönderilir.

| Dosya | İçerik |
|---|---|
| `schema.sql` | Tablolar, sequence, index |
| `objects.sql` | View, fonksiyonlar, trigger'lar |
| `seed.sql` | Örnek veriler |
| `db.py` | Bağlantı ve NOTICE mesajlarını yakalama |
| `app.py` | Ekranlar ve arayüzden çalışan sorgular |

Bu rapordaki kodlar proje dosyalarından alınmıştır. Çıktılar, örnek veriler yüklendikten sonra `psql` ile alınmıştır. Tarihler seed'in yüklendiği güne göre üretildiği için başka bir günde farklı görünür.

## 2. ER diyagramı

```mermaid
erDiagram
    kullanici ||--o{ daire : "sahibidir"
    bina ||--o{ daire : "içerir"
    daire ||--o{ sozlesme : "kiralanır"
    kullanici ||--o{ sozlesme : "kiracısıdır"
    sozlesme ||--o{ odeme : "ödeme planı"
    odeme ||--o| uyari : "gecikme uyarısı"

    kullanici {
        integer id PK
        varchar ad_soyad
        varchar email UK
        text sifre_hash
        varchar rol "ev_sahibi veya kiraci"
    }
    bina {
        integer id PK
        varchar ad
        varchar ilce
        varchar adres
        integer kat_sayisi
    }
    daire {
        integer id PK
        integer bina_id FK
        integer sahip_id FK
        varchar daire_no
        varchar oda_tipi
        integer metrekare
        numeric kira_bedeli "index"
        varchar sahip_rol FK "hep ev_sahibi"
    }
    sozlesme {
        integer sozlesme_no PK "sequence"
        integer daire_id FK
        integer kiraci_id FK
        date baslangic
        date bitis
        numeric aylik_kira
        varchar kiraci_rol FK "hep kiraci"
    }
    odeme {
        integer id PK
        integer sozlesme_no FK
        date son_odeme_tarihi
        date odeme_tarihi "NULL olabilir"
        numeric tutar
    }
    uyari {
        integer id PK
        integer odeme_id FK, UK
        integer gecikme_gun
        varchar mesaj
        timestamp olusturma
    }
```

**Tasarım kararları**

- `kullanici` tablosu iki rolü birlikte tutar. Bir daireye `sahip_id`, bir sözleşmeye `kiraci_id` ile bağlanır. Bağlantı rolü de denetler (bkz. Madde 13).
- Aynı ad, ilçe ve adresle ikinci bir bina kaydedilemez (`bina_tekrar_yok`).
- Dairenin dolu veya boş olduğu kolonda saklanmaz, sözleşmenin bitiş tarihinden hesaplanır. Böylece iki bilgi birbiriyle çelişemez.
- `sozlesme.aylik_kira` ayrıca tutulur. Daire kirası sonradan değişse de yapılmış sözleşmenin kirası değişmez.
- Bir ödemenin en fazla bir uyarısı olur (`odeme_id` UNIQUE).

## 3. Tablolar

Kayıt sayıları:

```text
   tablo   | kayit
-----------+-------
 kullanici |    16
 bina      |   106
 daire     |  5006
 sozlesme  |    12
 odeme     |   168
 uyari     |    24
(6 satır)
```

Tabloların ilk 10 kaydı (`psql` çıktısı):

![Ekran görüntüsü 1: kullanici tablosu: SELECT * FROM kullanici ORDER BY id LIMIT 10;](ekran_goruntuleri/01.png)

*Ekran görüntüsü 1:* `kullanici` tablosu: `SELECT * FROM kullanici ORDER BY id LIMIT 10;`

![Ekran görüntüsü 2: bina tablosu: SELECT * FROM bina ORDER BY id LIMIT 10;](ekran_goruntuleri/02.png)

*Ekran görüntüsü 2:* `bina` tablosu: `SELECT * FROM bina ORDER BY id LIMIT 10;`

![Ekran görüntüsü 3: daire tablosu: SELECT * FROM daire ORDER BY id LIMIT 10;](ekran_goruntuleri/03.png)

*Ekran görüntüsü 3:* `daire` tablosu: `SELECT * FROM daire ORDER BY id LIMIT 10;`

![Ekran görüntüsü 4: sozlesme tablosu: SELECT * FROM sozlesme ORDER BY sozlesme_no LIMIT 10;](ekran_goruntuleri/04.png)

*Ekran görüntüsü 4:* `sozlesme` tablosu: `SELECT * FROM sozlesme ORDER BY sozlesme_no LIMIT 10;`

![Ekran görüntüsü 5: odeme tablosu: SELECT * FROM odeme ORDER BY id LIMIT 10;](ekran_goruntuleri/05.png)

*Ekran görüntüsü 5:* `odeme` tablosu: `SELECT * FROM odeme ORDER BY id LIMIT 10;`

![Ekran görüntüsü 6: uyari tablosu: SELECT * FROM uyari ORDER BY id LIMIT 10;](ekran_goruntuleri/06.png)

*Ekran görüntüsü 6:* `uyari` tablosu: `SELECT * FROM uyari ORDER BY id LIMIT 10;`

## 4. Yönerge maddeleri

### Madde 1 ve 2: Tablolar, primary key ve foreign key

6 tablo vardır ve her birinde en az 10 kayıt bulunur (bkz. Bölüm 3). Her tabloda `PRIMARY KEY`, ilişkilerde `REFERENCES` ile foreign key tanımlıdır.

**Dosya:** `schema.sql`

```sql
CREATE TABLE kullanici (
    id         INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ad_soyad   VARCHAR(100) NOT NULL,
    email      VARCHAR(100) NOT NULL UNIQUE,
    sifre_hash TEXT         NOT NULL,
    rol        VARCHAR(10)  NOT NULL CHECK (rol IN ('ev_sahibi', 'kiraci')),
    UNIQUE (id, rol)  -- daire ve sozlesme tablolarındaki rol denetimi (foreign key) için
);
```

```sql
CREATE TABLE bina (
    id         INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ad         VARCHAR(100) NOT NULL,
    ilce       VARCHAR(50)  NOT NULL,
    adres      VARCHAR(200) NOT NULL,
    kat_sayisi INTEGER      NOT NULL CHECK (kat_sayisi > 0),
    CONSTRAINT bina_tekrar_yok UNIQUE (ad, ilce, adres)  -- aynı bina iki kez eklenemez
);
```

```sql
CREATE TABLE daire (
    id          INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    bina_id     INTEGER       NOT NULL REFERENCES bina(id),
    sahip_id    INTEGER       NOT NULL,
    daire_no    VARCHAR(10)   NOT NULL,
    oda_tipi    VARCHAR(10)   NOT NULL,
    metrekare   INTEGER       NOT NULL CHECK (metrekare > 0),
    kira_bedeli NUMERIC(10,2) NOT NULL CHECK (kira_bedeli > 0),  -- Madde 3: sayı kısıtı
    sahip_rol   VARCHAR(10)   GENERATED ALWAYS AS ('ev_sahibi') STORED,
    UNIQUE (bina_id, daire_no),
    -- Madde 13: dairenin sahibi yalnızca rolü ev_sahibi olan bir kullanıcı olabilir
    FOREIGN KEY (sahip_id, sahip_rol) REFERENCES kullanici(id, rol)
);
```

```sql
CREATE TABLE sozlesme (
    sozlesme_no INTEGER       PRIMARY KEY DEFAULT nextval('sozlesme_no_seq'),
    daire_id    INTEGER       NOT NULL REFERENCES daire(id) ON DELETE RESTRICT,  -- Madde 3: silme kısıtı
    kiraci_id   INTEGER       NOT NULL,
    baslangic   DATE          NOT NULL,
    bitis       DATE          NOT NULL,
    aylik_kira  NUMERIC(10,2) NOT NULL CHECK (aylik_kira > 0),
    kiraci_rol  VARCHAR(10)   GENERATED ALWAYS AS ('kiraci') STORED,
    CHECK (bitis > baslangic),
    -- Madde 13: sözleşmenin kiracısı yalnızca rolü kiraci olan bir kullanıcı olabilir
    FOREIGN KEY (kiraci_id, kiraci_rol) REFERENCES kullanici(id, rol),
    -- Aynı dairenin tarihleri çakışan iki sözleşmesi olamaz (iki kiracı aynı anda denese bile)
    CONSTRAINT sozlesme_cakisma_yok
        EXCLUDE USING gist (daire_id WITH =, daterange(baslangic, bitis, '[]') WITH &&)
);
```

```sql
CREATE TABLE odeme (
    id               INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sozlesme_no      INTEGER       NOT NULL REFERENCES sozlesme(sozlesme_no),
    son_odeme_tarihi DATE          NOT NULL,
    odeme_tarihi     DATE,
    tutar            NUMERIC(10,2) NOT NULL CHECK (tutar > 0)
);
```

```sql
CREATE TABLE uyari (
    id          INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    odeme_id    INTEGER      NOT NULL UNIQUE REFERENCES odeme(id),
    gecikme_gun INTEGER      NOT NULL CHECK (gecikme_gun > 0),
    mesaj       VARCHAR(200) NOT NULL,
    olusturma   TIMESTAMP    NOT NULL DEFAULT now()
);
```

### Madde 3: Silme kısıtı ve sayı kısıtı

- **Silme kısıtı:** Sözleşmesi olan daire silinemez (`ON DELETE RESTRICT`).
- **Sayı kısıtı:** Kira bedeli sıfırdan büyük olmalıdır (`CHECK`).

```sql
-- sozlesme tablosu
daire_id    INTEGER       NOT NULL REFERENCES daire(id) ON DELETE RESTRICT,  -- Madde 3: silme kısıtı

-- daire tablosu
kira_bedeli NUMERIC(10,2) NOT NULL CHECK (kira_bedeli > 0),  -- Madde 3: sayı kısıtı
```

Kısıtlar ihlal edildiğinde PostgreSQL işlemi reddeder:

```sql
DELETE FROM daire WHERE id = 1;
```

```text
ERROR:  update or delete on table "daire" violates RESTRICT setting of foreign key constraint "sozlesme_daire_id_fkey" on table "sozlesme"
AYRINTI:  Key (id)=(1) is referenced from table "sozlesme".
```

```sql
UPDATE daire SET kira_bedeli = 0 WHERE id = 1;
```

```text
ERROR:  new row for relation "daire" violates check constraint "daire_kira_bedeli_check"
AYRINTI:  Failing row contains (1, 1, 1, 5, 2+1, 95, 0.00, ev_sahibi).
```

Arayüz bu hatayı yakalar ve kullanıcıya anlaşılır bir mesaj gösterir.

**Çakışma kısıtı:** Aynı dairenin tarihleri çakışan iki sözleşmesi olamaz. Arayüzdeki sorgu dairenin boş olduğunu zaten denetler. Bu kısıt, iki kiracı aynı daireyi aynı anda kiralamaya çalıştığında da kuralı veritabanında garanti eder.

```sql
-- sozlesme tablosu, schema.sql:64
CONSTRAINT sozlesme_cakisma_yok
    EXCLUDE USING gist (daire_id WITH =, daterange(baslangic, bitis, '[]') WITH &&)
```

1 numaralı dairede 1001 numaralı sözleşme sürerken 1002 aynı daireye taşınmak istenirse:

```sql
UPDATE sozlesme SET daire_id = 1 WHERE sozlesme_no = 1002;
```

```text
ERROR:  conflicting key value violates exclusion constraint "sozlesme_cakisma_yok"
AYRINTI:  Key (daire_id, daterange(baslangic, bitis, '[]'::text))=(1, [2026-07-14,2027-07-15)) conflicts with existing key (daire_id, daterange(baslangic, bitis, '[]'::text))=(1, [2026-04-19,2027-04-20)).
```

![Ekran görüntüsü 7: Dairelerim ekranı, Daire sil: sözleşmesi olan daire silinmeye çalışılınca çıkan mesaj.](ekran_goruntuleri/07.png)

*Ekran görüntüsü 7:* Dairelerim ekranı, Daire sil: sözleşmesi olan daire silinmeye çalışılınca çıkan mesaj.

### Madde 4: Arayüzden insert, update ve delete

**Ekran:** Ev sahibi, Dairelerim. Her sorguda `sahip_id` oturumdan geldiği için ev sahibi yalnızca kendi dairelerini değiştirebilir.

```sql
-- Daire ekle (app.py:318)
INSERT INTO daire (bina_id, sahip_id, daire_no, oda_tipi, metrekare, kira_bedeli)
VALUES (%s, %s, %s, %s, %s, %s)

-- Yeni bina ile daire ekle (app.py:306)
WITH yeni_bina AS (
    INSERT INTO bina (ad, ilce, adres, kat_sayisi)
    VALUES (%s, %s, %s, %s)
    RETURNING id
)
INSERT INTO daire (bina_id, sahip_id, daire_no, oda_tipi, metrekare, kira_bedeli)
SELECT id, %s, %s, %s, %s, %s FROM yeni_bina

-- Kira güncelle (app.py:266)
UPDATE daire SET kira_bedeli = %s WHERE id = %s AND sahip_id = %s

-- Daire sil (app.py:274)
DELETE FROM daire WHERE id = %s AND sahip_id = %s
```

Formda "Yeni bina" seçilirse bina ve daire tek sorguda eklenir. Biri hata verirse ikisi de eklenmez.

Ev sahibi 1 ile kayıtlı binaya daire ekleme, kira güncelleme ve daire silme örneği:

```text
INSERT 0 1
UPDATE 1
DELETE 1
```

![Ekran görüntüsü 8: Dairelerim ekranı: daire kartları ve Daire ekle formu.](ekran_goruntuleri/08.png)

*Ekran görüntüsü 8:* Dairelerim ekranı: daire kartları ve Daire ekle formu.

![Ekran görüntüsü 9: Dairelerim ekranı: kira güncellendikten sonraki bilgi mesajı.](ekran_goruntuleri/09.png)

*Ekran görüntüsü 9:* Dairelerim ekranı: kira güncellendikten sonraki bilgi mesajı.

### Madde 5: Girilen değere göre listeleyen sorgu

**Ekran:** Ev sahibi, Kiracı ödeme geçmişi. Yazılan kiracı adına göre ödeme planını listeler. Türkçe collation (`tr-x-icu`) sayesinde "ışık" yazıldığında "Işık" da bulunur.

```sql
-- app.py:343
SELECT k.ad_soyad AS kiraci, b.ad AS bina, d.daire_no,
       o.son_odeme_tarihi, o.odeme_tarihi, o.tutar
FROM odeme o
JOIN sozlesme s  ON s.sozlesme_no = o.sozlesme_no
JOIN kullanici k ON k.id = s.kiraci_id
JOIN daire d     ON d.id = s.daire_id
JOIN bina b      ON b.id = d.bina_id
WHERE d.sahip_id = %s
  AND k.ad_soyad COLLATE "tr-x-icu" ILIKE %s
ORDER BY k.ad_soyad, o.son_odeme_tarihi
```

"ışık" aramasının ilk 6 satırı:

```text
   kiraci    |       bina       | daire_no | son_odeme_tarihi | odeme_tarihi |  tutar
-------------+------------------+----------+------------------+--------------+----------
 Zeynep Işık | Yıldız Konutları | 12       | 2026-07-14       | 2026-07-13   | 60000.00
 Zeynep Işık | Yıldız Konutları | 12       | 2026-08-14       | 2026-08-12   | 60000.00
 Zeynep Işık | Yıldız Konutları | 12       | 2026-09-14       | 2026-09-19   | 60000.00
 Zeynep Işık | Yıldız Konutları | 12       | 2026-10-14       | 2026-10-13   | 60000.00
 Zeynep Işık | Yıldız Konutları | 12       | 2026-11-14       |              | 60000.00
 Zeynep Işık | Yıldız Konutları | 12       | 2026-12-14       |              | 60000.00
(6 satır)
```

![Ekran görüntüsü 10: Kiracı ödeme geçmişi ekranı: kutuya 'ışık' yazılmış hali.](ekran_goruntuleri/10.png)

*Ekran görüntüsü 10:* Kiracı ödeme geçmişi ekranı: kutuya "ışık" yazılmış hali.

### Madde 6: View

**Ekran:** Ev sahibi, Aktif sözleşmeler. Bitiş tarihi geçmemiş sözleşmeleri kiracı, bina ve kalan gün bilgisiyle birleştirir.

```sql
-- objects.sql:5
CREATE OR REPLACE VIEW v_aktif_sozlesmeler AS
SELECT s.sozlesme_no,
       d.sahip_id,
       sahip.ad_soyad         AS sahip,
       kiraci.ad_soyad        AS kiraci,
       b.ad                   AS bina,
       b.ilce,
       d.daire_no,
       s.baslangic,
       s.bitis,
       s.aylik_kira,
       s.bitis - CURRENT_DATE AS kalan_gun
FROM sozlesme s
JOIN daire d          ON d.id = s.daire_id
JOIN bina b           ON b.id = d.bina_id
JOIN kullanici sahip  ON sahip.id = d.sahip_id
JOIN kullanici kiraci ON kiraci.id = s.kiraci_id
WHERE s.bitis >= CURRENT_DATE;
```

Arayüzden çağrılan sorgu:

```sql
-- app.py:326
SELECT sozlesme_no, kiraci, bina, ilce, daire_no, baslangic, bitis, aylik_kira, kalan_gun
FROM v_aktif_sozlesmeler
WHERE sahip_id = %s
ORDER BY kalan_gun
```

```text
 sozlesme_no |    kiraci    |       bina        |   ilce   | daire_no | baslangic  |   bitis    | aylik_kira | kalan_gun
-------------+--------------+-------------------+----------+----------+------------+------------+------------+-----------
        1003 | İsmail Şahin | Çamlıca Evleri    | Üsküdar  | 3        | 2026-02-23 | 2027-02-23 |   31000.00 |        56
        1001 | Mehmet Kaya  | Moda Palas        | Kadıköy  | 5        | 2026-04-19 | 2027-04-19 |   42000.00 |       111
        1002 | Zeynep Işık  | Yıldız Konutları  | Beşiktaş | 12       | 2026-07-14 | 2027-07-14 |   60000.00 |       197
        1004 | Elif Çelik   | Bağlarbaşı Sitesi | Maltepe  | 18       | 2025-10-21 | 2027-10-21 |   17500.00 |       296
(4 satır)
```

![Ekran görüntüsü 11: Aktif sözleşmeler ekranı.](ekran_goruntuleri/11.png)

*Ekran görüntüsü 11:* Aktif sözleşmeler ekranı.

### Madde 7: Index

**Ekran:** Kiracı, Daire ara. Daireler fiyat aralığına göre arandığı için `kira_bedeli` sütununa index oluşturuldu. Arama `daire_ara` fonksiyonu üzerinden çalışır (kodu Madde 11'de).

```sql
-- schema.sql:87
CREATE INDEX idx_daire_kira_bedeli ON daire (kira_bedeli);
```

Ekranın çağırdığı fonksiyonun sorgu planı. `Bitmap Index Scan on idx_daire_kira_bedeli` satırı index'in kullanıldığını gösterir:

```sql
EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF, SUMMARY OFF, BUFFERS OFF)
SELECT * FROM daire_ara(NULL, 20000, 25000);
```

```text
                                                   QUERY PLAN
-----------------------------------------------------------------------------------------------------------------
 Subquery Scan on "*SELECT*" (actual rows=356.00 loops=1)
   ->  Sort (actual rows=356.00 loops=1)
         Sort Key: d.kira_bedeli
         Sort Method: quicksort  Memory: 50kB
         ->  Hash Join (actual rows=356.00 loops=1)
               Hash Cond: (d.bina_id = b.id)
               ->  Bitmap Heap Scan on daire d (actual rows=356.00 loops=1)
                     Recheck Cond: ((kira_bedeli >= '20000'::numeric) AND (kira_bedeli <= '25000'::numeric))
                     Heap Blocks: exact=19
                     ->  Bitmap Index Scan on idx_daire_kira_bedeli (actual rows=356.00 loops=1)
                           Index Cond: ((kira_bedeli >= '20000'::numeric) AND (kira_bedeli <= '25000'::numeric))
                           Index Searches: 1
               ->  Hash (actual rows=106.00 loops=1)
                     Buckets: 1024  Batches: 1  Memory Usage: 15kB
                     ->  Seq Scan on bina b (actual rows=106.00 loops=1)
               SubPlan 2
                 ->  Seq Scan on sozlesme s (actual rows=10.00 loops=1)
                       Filter: (bitis >= CURRENT_DATE)
                       Rows Removed by Filter: 2
(19 satır)
```

![Ekran görüntüsü 12: Daire ara ekranı: 20.000 ile 25.000 ₺ arası arama sonucu.](ekran_goruntuleri/12.png)

*Ekran görüntüsü 12:* Daire ara ekranı: 20.000 ile 25.000 ₺ arası arama sonucu.

### Madde 8: Sequence

**Ekran:** Kiracı, Boş daireler ve sözleşme. Sözleşme numarası 1001'den başlar ve insert sırasında otomatik atanır.

```sql
-- schema.sql:50
CREATE SEQUENCE sozlesme_no_seq START WITH 1001;

-- sozlesme tablosu, schema.sql:53
sozlesme_no INTEGER       PRIMARY KEY DEFAULT nextval('sozlesme_no_seq'),
```

Arayüzdeki insert sorgusunda `sozlesme_no` yazılmaz, değeri sequence verir (sorgu Madde 12'de).

### Madde 9: EXCEPT

**Ekran:** Kiracı, Boş daireler ve sözleşme. Tüm dairelerden aktif sözleşmesi olanlar çıkarılır, kalanlar boş dairelerdir.

```sql
-- app.py:441
SELECT d.id, b.ad AS bina, d.daire_no, d.oda_tipi, d.metrekare, d.kira_bedeli
FROM (SELECT id FROM daire
      EXCEPT
      SELECT daire_id FROM sozlesme WHERE bitis >= CURRENT_DATE) AS bos
JOIN daire d ON d.id = bos.id
JOIN bina b  ON b.id = d.bina_id
WHERE b.ilce = %s
ORDER BY d.kira_bedeli, d.id
```

Kadıköy için ilk 5 satır:

```text
 id  |       bina        | daire_no | oda_tipi | metrekare | kira_bedeli
-----+-------------------+----------+----------+-----------+-------------
 486 | Zümrüt Apartmanı  | 36       | 1+1      |        61 |    31500.00
 341 | Manolya Apartmanı | 40       | 1+1      |        55 |    31550.00
 195 | Güneş Apartmanı   | 44       | 1+1      |        59 |    31600.00
 377 | Yakamoz Apartmanı | 28       | 1+1      |        63 |    31600.00
  49 | Çınar Apartmanı   | 48       | 1+1      |        63 |    31650.00
(5 satır)
```

![Ekran görüntüsü 13: Boş daireler ve sözleşme ekranı.](ekran_goruntuleri/13.png)

*Ekran görüntüsü 13:* Boş daireler ve sözleşme ekranı.

### Madde 10: Aggregate fonksiyon ve HAVING

**Ekran:** Kiracı, İlçe kira analizi. Ortalama kirası girilen tutarı aşan ilçeleri listeler.

```sql
-- app.py:543
SELECT b.ilce, COUNT(*) AS daire_sayisi, ROUND(AVG(d.kira_bedeli), 2) AS ortalama_kira
FROM daire d
JOIN bina b ON b.id = d.bina_id
GROUP BY b.ilce
HAVING AVG(d.kira_bedeli) > %s
ORDER BY ortalama_kira DESC
```

30.000 ₺ için sonuç:

```text
   ilce   | daire_sayisi | ortalama_kira
----------+--------------+---------------
 Beşiktaş |          501 |      54774.45
 Kadıköy  |          501 |      51269.46
 Sarıyer  |          500 |      48960.00
 Şişli    |          500 |      46626.00
 Bakırköy |          500 |      43140.00
 Ataşehir |          500 |      41988.00
 Üsküdar  |          501 |      40802.40
 Maltepe  |          501 |      33828.34
(8 satır)
```

![Ekran görüntüsü 14: İlçe kira analizi ekranı.](ekran_goruntuleri/14.png)

*Ekran görüntüsü 14:* İlçe kira analizi ekranı.

### Madde 11: Üç SQL fonksiyonu

Üçü de arayüzden girilen değerleri parametre alır ve tablo döndürür.

#### 11a) `daire_ara`

**Ekran:** Kiracı, Daire ara. İlçe ve fiyat aralığına göre daireleri, dolu veya boş bilgisiyle listeler.

```sql
-- objects.sql:27
CREATE OR REPLACE FUNCTION daire_ara(p_ilce VARCHAR, p_min_kira NUMERIC, p_max_kira NUMERIC)
RETURNS TABLE (daire_id INTEGER, bina VARCHAR, ilce VARCHAR, daire_no VARCHAR,
               oda_tipi VARCHAR, metrekare INTEGER, kira_bedeli NUMERIC, durum TEXT)
LANGUAGE sql STABLE AS $$
    SELECT d.id, b.ad, b.ilce, d.daire_no, d.oda_tipi, d.metrekare, d.kira_bedeli,
           CASE WHEN EXISTS (SELECT 1 FROM sozlesme s
                             WHERE s.daire_id = d.id AND s.bitis >= CURRENT_DATE)
                THEN 'Dolu' ELSE 'Boş' END
    FROM daire d
    JOIN bina b ON b.id = d.bina_id
    WHERE d.kira_bedeli BETWEEN p_min_kira AND p_max_kira
      AND (p_ilce IS NULL OR b.ilce = p_ilce)
    ORDER BY d.kira_bedeli;
$$;
```

Arayüzdeki çağrı: `SELECT * FROM daire_ara(%s, %s, %s)` (app.py:420)

```sql
SELECT * FROM daire_ara('Kadıköy', 44000, 44500) LIMIT 5;
```

```text
 daire_id |       bina        |  ilce   | daire_no | oda_tipi | metrekare | kira_bedeli | durum
----------+-------------------+---------+----------+----------+-----------+-------------+-------
      446 | Erguvan Apartmanı | Kadıköy | 45       | 2+1      |        90 |    44000.00 | Boş
        1 | Moda Palas        | Kadıköy | 5        | 2+1      |        95 |    44000.00 | Dolu
      483 | Zümrüt Apartmanı  | Kadıköy | 33       | 2+1      |        88 |    44050.00 | Boş
      300 | Defne Apartmanı   | Kadıköy | 49       | 2+1      |        94 |    44050.00 | Boş
      337 | Manolya Apartmanı | Kadıköy | 37       | 2+1      |        92 |    44100.00 | Boş
(5 satır)
```

#### 11b) `ev_sahibi_gelir`

**Ekran:** Ev sahibi, Gelir. Seçilen iki tarih arasında tahsil edilen kirayı daire bazında toplar.

```sql
-- objects.sql:44
CREATE OR REPLACE FUNCTION ev_sahibi_gelir(p_sahip_id INTEGER, p_baslangic DATE, p_bitis DATE)
RETURNS TABLE (bina VARCHAR, daire_no VARCHAR, odeme_sayisi BIGINT, toplam_gelir NUMERIC)
LANGUAGE sql STABLE AS $$
    SELECT b.ad, d.daire_no, COUNT(*), SUM(o.tutar)
    FROM odeme o
    JOIN sozlesme s ON s.sozlesme_no = o.sozlesme_no
    JOIN daire d    ON d.id = s.daire_id
    JOIN bina b     ON b.id = d.bina_id
    WHERE d.sahip_id = p_sahip_id
      AND o.odeme_tarihi BETWEEN p_baslangic AND p_bitis
    GROUP BY d.id, b.ad, d.daire_no
    ORDER BY SUM(o.tutar) DESC;
$$;
```

Arayüzdeki çağrı: `SELECT * FROM ev_sahibi_gelir(%s, %s, %s)` (app.py:372)

```sql
SELECT * FROM ev_sahibi_gelir(1, CURRENT_DATE - 180, CURRENT_DATE);
```

```text
       bina        | daire_no | odeme_sayisi | toplam_gelir
-------------------+----------+--------------+--------------
 Yıldız Konutları  | 12       |            4 |    240000.00
 Çamlıca Evleri    | 3        |            6 |    186000.00
 Moda Palas        | 5        |            4 |    168000.00
 Bağlarbaşı Sitesi | 18       |            6 |    105000.00
(4 satır)
```

![Ekran görüntüsü 15: Gelir ekranı.](ekran_goruntuleri/15.png)

*Ekran görüntüsü 15:* Gelir ekranı.

#### 11c) `gecikenleri_uyar`

**Ekran:** Ev sahibi, Geciken ödemeler. **CURSOR ve RECORD kullanan fonksiyondur.** Geciken ödemeleri cursor ile tek tek gezer, her satırı `r RECORD` değişkenine alır, `uyari` tablosuna yazar ve listeyi döndürür. Aynı ödeme için uyarı varsa yenisini eklemez, günceller.

```sql
-- objects.sql:61
CREATE OR REPLACE FUNCTION gecikenleri_uyar(p_sahip_id INTEGER, p_min_gun INTEGER)
RETURNS TABLE (kiraci VARCHAR, bina VARCHAR, daire_no VARCHAR, son_tarih DATE,
               kira NUMERIC, geciken_gun INTEGER, uyari_mesaji TEXT)
LANGUAGE plpgsql AS $$
DECLARE
    c_geciken CURSOR FOR
        SELECT o.id, o.son_odeme_tarihi, o.tutar, k.ad_soyad, b.ad AS bina_adi, d.daire_no,
               CURRENT_DATE - o.son_odeme_tarihi AS gun
        FROM odeme o
        JOIN sozlesme s  ON s.sozlesme_no = o.sozlesme_no
        JOIN kullanici k ON k.id = s.kiraci_id
        JOIN daire d     ON d.id = s.daire_id
        JOIN bina b      ON b.id = d.bina_id
        WHERE d.sahip_id = p_sahip_id
          AND o.odeme_tarihi IS NULL
          AND o.son_odeme_tarihi < CURRENT_DATE
          AND CURRENT_DATE - o.son_odeme_tarihi >= p_min_gun
        ORDER BY o.son_odeme_tarihi;
    r RECORD;
BEGIN
    OPEN c_geciken;
    LOOP
        FETCH c_geciken INTO r;
        EXIT WHEN NOT FOUND;

        uyari_mesaji := format('Kira ödemesi %s gündür gecikiyor.', r.gun);

        -- Bu ödeme için uyarı varsa yenisini eklemek yerine günceller
        INSERT INTO uyari (odeme_id, gecikme_gun, mesaj)
        VALUES (r.id, r.gun, uyari_mesaji)
        ON CONFLICT (odeme_id) DO UPDATE
            SET gecikme_gun = EXCLUDED.gecikme_gun,
                mesaj       = EXCLUDED.mesaj,
                olusturma   = now();

        kiraci      := r.ad_soyad;
        bina        := r.bina_adi;
        daire_no    := r.daire_no;
        son_tarih   := r.son_odeme_tarihi;
        kira        := r.tutar;
        geciken_gun := r.gun;
        RETURN NEXT;
    END LOOP;
    CLOSE c_geciken;
END;
$$;
```

Arayüzdeki çağrı: `SELECT * FROM gecikenleri_uyar(%s, %s)` (app.py:397)

```sql
SELECT * FROM gecikenleri_uyar(1, 1);
```

```text
   kiraci    |       bina       | daire_no | son_tarih  |   kira   | geciken_gun |           uyari_mesaji
-------------+------------------+----------+------------+----------+-------------+-----------------------------------
 Zeynep Işık | Yıldız Konutları | 12       | 2026-11-14 | 60000.00 |          45 | Kira ödemesi 45 gündür gecikiyor.
 Mehmet Kaya | Moda Palas       | 5        | 2026-11-19 | 42000.00 |          40 | Kira ödemesi 40 gündür gecikiyor.
 Zeynep Işık | Yıldız Konutları | 12       | 2026-12-14 | 60000.00 |          15 | Kira ödemesi 15 gündür gecikiyor.
 Mehmet Kaya | Moda Palas       | 5        | 2026-12-19 | 42000.00 |          10 | Kira ödemesi 10 gündür gecikiyor.
(4 satır)
```

![Ekran görüntüsü 16: Geciken ödemeler ekranı: 'Listele ve uyarı üret' sonrası.](ekran_goruntuleri/16.png)

*Ekran görüntüsü 16:* Geciken ödemeler ekranı: "Listele ve uyarı üret" sonrası.

### Madde 12: İki trigger ve bilgilendirme mesajı

İki trigger da `RAISE NOTICE` ile mesaj üretir. `db.py` bu mesajı yakalar, arayüz sağ alttaki mesaj kutusunda gösterir.

#### 12a) Ödeme planı

**Ekran:** Kiracı, Boş daireler ve sözleşme. Sözleşme eklenince her ay için bir ödeme satırı oluşturur.

```sql
-- objects.sql:111
CREATE OR REPLACE FUNCTION trg_odeme_plani_olustur()
RETURNS TRIGGER
LANGUAGE plpgsql AS $$
DECLARE
    v_tarih DATE    := NEW.baslangic;
    v_adet  INTEGER := 0;
BEGIN
    WHILE v_tarih < NEW.bitis LOOP
        INSERT INTO odeme (sozlesme_no, son_odeme_tarihi, tutar)
        VALUES (NEW.sozlesme_no, v_tarih, NEW.aylik_kira);

        v_adet  := v_adet + 1;
        v_tarih := NEW.baslangic + v_adet * INTERVAL '1 month';
    END LOOP;

    RAISE NOTICE 'Trigger çalıştı: % numaralı sözleşme için % aylık ödeme planı oluşturuldu.',
                 NEW.sozlesme_no, v_adet;
    RETURN NEW;
END;
$$;

CREATE OR REPLACE TRIGGER sozlesme_odeme_plani
AFTER INSERT ON sozlesme
FOR EACH ROW EXECUTE FUNCTION trg_odeme_plani_olustur();
```

Trigger'ı çalıştıran arayüz sorgusu:

```sql
-- app.py:478
INSERT INTO sozlesme (daire_id, kiraci_id, baslangic, bitis, aylik_kira)
SELECT d.id, %(kiraci_id)s, %(baslangic)s::date,
       (%(baslangic)s::date + %(sure_ay)s * INTERVAL '1 month')::date, d.kira_bedeli
FROM daire d
WHERE d.id = %(daire_id)s
  AND %(baslangic)s::date >= CURRENT_DATE
  AND NOT EXISTS (SELECT 1 FROM sozlesme s
                  WHERE s.daire_id = d.id AND s.bitis >= CURRENT_DATE)
```

Örnek çalıştırma çıktısı:

```text
NOTICE:  Trigger çalıştı: 1013 numaralı sözleşme için 12 aylık ödeme planı oluşturuldu.
INSERT 0 1
```

![Ekran görüntüsü 17: Sözleşme yapıldıktan sonra sağ altta çıkan trigger mesajı.](ekran_goruntuleri/17.png)

*Ekran görüntüsü 17:* Sözleşme yapıldıktan sonra sağ altta çıkan trigger mesajı.

#### 12b) Gecikme kontrolü

**Ekran:** Kiracı, Ödemelerim. Ödeme son tarihten sonra yapıldıysa `uyari` tablosuna kayıt ekler veya günceller, zamanında yapıldıysa bunu bildirir. Ödeme tarihini kiracı seçmez, veritabanı o günün tarihini (`CURRENT_DATE`) yazar; böylece geç ödeme eski bir tarihle gizlenemez.

```sql
-- objects.sql:138
CREATE OR REPLACE FUNCTION trg_odeme_gecikme_kontrol()
RETURNS TRIGGER
LANGUAGE plpgsql AS $$
DECLARE
    v_gun INTEGER := NEW.odeme_tarihi - NEW.son_odeme_tarihi;
BEGIN
    IF v_gun > 0 THEN
        INSERT INTO uyari (odeme_id, gecikme_gun, mesaj)
        VALUES (NEW.id, v_gun, format('Kira %s gün geç ödendi.', v_gun))
        ON CONFLICT (odeme_id) DO UPDATE
            SET gecikme_gun = EXCLUDED.gecikme_gun,
                mesaj       = EXCLUDED.mesaj,
                olusturma   = now();
        RAISE NOTICE 'Trigger çalıştı: ödeme % gün geç yapıldı, uyarı kaydedildi.', v_gun;
    ELSE
        -- Zamanında ödendiyse daha önce yazılmış uyarı geçersizdir
        DELETE FROM uyari WHERE odeme_id = NEW.id;
        RAISE NOTICE 'Trigger çalıştı: ödeme zamanında yapıldı.';
    END IF;
    RETURN NEW;
END;
$$;

CREATE OR REPLACE TRIGGER odeme_gecikme_kontrol
AFTER UPDATE OF odeme_tarihi ON odeme
FOR EACH ROW WHEN (NEW.odeme_tarihi IS NOT NULL)
EXECUTE FUNCTION trg_odeme_gecikme_kontrol();
```

Trigger'ı çalıştıran arayüz sorgusu:

```sql
-- app.py:526
UPDATE odeme o
SET odeme_tarihi = CURRENT_DATE
FROM sozlesme s
WHERE s.sozlesme_no = o.sozlesme_no
  AND o.id = %(odeme_id)s
  AND s.kiraci_id = %(kiraci_id)s
  AND o.odeme_tarihi IS NULL
```

Örnek çalıştırma çıktısı:

```text
NOTICE:  Trigger çalıştı: ödeme 40 gün geç yapıldı, uyarı kaydedildi.
UPDATE 1
```

![Ekran görüntüsü 18: Ödemelerim ekranı: gecikmiş kira ödendikten sonraki trigger mesajı.](ekran_goruntuleri/18.png)

*Ekran görüntüsü 18:* Ödemelerim ekranı: gecikmiş kira ödendikten sonraki trigger mesajı.

**NOTICE mesajının yakalanması** (`db.py`)

```python
def calistir(sql, parametreler=()):
    """Tek bir SQL çalıştırır; (satırlar, etkilenen satır sayısı, NOTICE mesajları) döndürür.

    with bloğu hatasız biterse COMMIT, hata olursa ROLLBACK yapılır.
    """
    mesajlar = []
    with psycopg.connect(BAGLANTI, row_factory=dict_row) as baglanti:
        # Madde 12: trigger'ların RAISE NOTICE mesajları burada yakalanır
        baglanti.add_notice_handler(lambda n: mesajlar.append(n.message_primary))
        cursor = baglanti.execute(sql, parametreler)
        satirlar = cursor.fetchall() if cursor.description else []
        return satirlar, cursor.rowcount, mesajlar
```

### Madde 13: İki rol ve yetki

Rol, `kullanici` tablosundaki `rol` kolonunda tutulur ve `CHECK` ile iki değere sınırlanır.

Rol, foreign key ile de denetlenir: dairenin sahibi yalnızca bir ev sahibi, sözleşmenin kiracısı yalnızca bir kiracı olabilir. `sahip_rol` ve `kiraci_rol` kolonlarının değeri sabittir, veritabanı kendisi yazar.

```sql
-- daire tablosu, schema.sql:46
FOREIGN KEY (sahip_id, sahip_rol) REFERENCES kullanici(id, rol)

-- sozlesme tablosu, schema.sql:62
FOREIGN KEY (kiraci_id, kiraci_rol) REFERENCES kullanici(id, rol),
```

5 numaralı kullanıcı kiracıdır. Bir dairenin sahibi yapılmak istenirse:

```sql
UPDATE daire SET sahip_id = 5 WHERE id = 1;
```

```text
ERROR:  insert or update on table "daire" violates foreign key constraint "daire_sahip_id_sahip_rol_fkey"
AYRINTI:  Key (sahip_id, sahip_rol)=(5, ev_sahibi) is not present in table "kullanici".
```

| Rol | Ekranlar | Yetki |
|---|---|---|
| Ev sahibi | Dairelerim, Aktif sözleşmeler, Kiracı ödeme geçmişi, Gelir, Geciken ödemeler | Yalnızca kendi daireleri, sözleşmeleri ve ödemeleri |
| Kiracı | Daire ara, Boş daireler ve sözleşme, Ödemelerim, İlçe kira analizi | Yalnızca kendi sözleşmeleri ve ödemeleri |

Yetki yalnızca menüde değil, sorguların `WHERE` koşulunda da denetlenir. Kullanıcı numarası formdan değil, oturumdan gelir. Örneğin 1 numaralı ev sahibi, başkasına ait 7 numaralı daireyi silmeye çalışırsa hiçbir satır etkilenmez:

```sql
DELETE FROM daire WHERE id = 7 AND sahip_id = 1;
```

```text
DELETE 0
```

Şifreler düz metin saklanmaz, `pgcrypto` ile hash'lenir. Kayıt ve giriş sorguları:

```sql
-- Kayıt
INSERT INTO kullanici (ad_soyad, email, sifre_hash, rol)
VALUES (%s, %s, crypt(%s, gen_salt('bf')), %s)
RETURNING id, ad_soyad, rol

-- Giriş
SELECT id, ad_soyad, rol
FROM kullanici
WHERE email = %s AND sifre_hash = crypt(%s, sifre_hash)
```

![Ekran görüntüsü 19: Giriş ekranı.](ekran_goruntuleri/19.png)

*Ekran görüntüsü 19:* Giriş ekranı.

![Ekran görüntüsü 20: Ev sahibi menüsü.](ekran_goruntuleri/20.png)

*Ekran görüntüsü 20:* Ev sahibi menüsü.

![Ekran görüntüsü 21: Kiracı menüsü.](ekran_goruntuleri/21.png)

*Ekran görüntüsü 21:* Kiracı menüsü.
