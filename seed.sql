-- RentDesk: örnek veriler (Madde 1: her tabloda en az 10 kayıt)
-- DİKKAT: Önce tablolardaki tüm verileri siler, sonra baştan yükler.
-- Tarihler CURRENT_DATE'e göre üretilir; sunum günü yeniden çalıştırılabilir.

SET client_min_messages = warning;  -- trigger NOTICE'ları yükleme sırasında ekranı doldurmasın
BEGIN;

TRUNCATE uyari, odeme, sozlesme, daire, bina, kullanici RESTART IDENTITY;
ALTER SEQUENCE sozlesme_no_seq RESTART;

-- Kullanıcılar: 1-4 ev sahibi, 5-16 kiracı. Hepsinin şifresi demo1234.
-- Demo hesaplar: ayse@rentdesk.test (ev sahibi), mehmet@rentdesk.test (kiracı)
INSERT INTO kullanici (ad_soyad, email, sifre_hash, rol)
SELECT v.ad_soyad, v.email, crypt('demo1234', gen_salt('bf')), v.rol
FROM (VALUES
    (1,  'Ayşe Yıldırım',  'ayse@rentdesk.test',    'ev_sahibi'),
    (2,  'Hakan Demirci',  'hakan@rentdesk.test',   'ev_sahibi'),
    (3,  'Nurgül Aksoy',   'nurgul@rentdesk.test',  'ev_sahibi'),
    (4,  'Orhan Kılıç',    'orhan@rentdesk.test',   'ev_sahibi'),
    (5,  'Mehmet Kaya',    'mehmet@rentdesk.test',  'kiraci'),
    (6,  'Zeynep Işık',    'zeynep@rentdesk.test',  'kiraci'),
    (7,  'İsmail Şahin',   'ismail@rentdesk.test',  'kiraci'),
    (8,  'Elif Çelik',     'elif@rentdesk.test',    'kiraci'),
    (9,  'Burak Öztürk',   'burak@rentdesk.test',   'kiraci'),
    (10, 'Selin Arslan',   'selin@rentdesk.test',   'kiraci'),
    (11, 'Emre Doğan',     'emre@rentdesk.test',    'kiraci'),
    (12, 'Gamze Koç',      'gamze@rentdesk.test',   'kiraci'),
    (13, 'Onur Yavuz',     'onur@rentdesk.test',    'kiraci'),
    (14, 'Derya Güneş',    'derya@rentdesk.test',   'kiraci'),
    (15, 'Kerem Polat',    'kerem@rentdesk.test',   'kiraci'),
    (16, 'Büşra Aydın',    'busra@rentdesk.test',   'kiraci')
) AS v(sira, ad_soyad, email, rol)
ORDER BY v.sira;

-- Demo ev sahibinin daireleri için 6 bina (id 1-6)
INSERT INTO bina (ad, ilce, adres, kat_sayisi) VALUES
    ('Moda Palas',          'Kadıköy',  'Moda Cad. No: 42',        6),
    ('Yıldız Konutları',    'Beşiktaş', 'Barbaros Bulvarı No: 118', 8),
    ('Çamlıca Evleri',      'Üsküdar',  'Kısıklı Cad. No: 27',     5),
    ('Bağlarbaşı Sitesi',   'Maltepe',  'Bağdat Cad. No: 305',     10),
    ('Davutpaşa Apartmanı', 'Esenler',  'Davutpaşa Cad. No: 64',   5),
    ('Sahil Rezidans',      'Pendik',   'Sahil Yolu No: 9',        12);

-- 10 ilçe x 10 bina adı = 100 bina (id 7-106)
INSERT INTO bina (ad, ilce, adres, kat_sayisi)
SELECT a.ad || ' Apartmanı', i.ilce, a.ad || ' Sok. No: ' || (i.sira * 7 + a.sira), 10
FROM unnest(ARRAY['Kadıköy', 'Beşiktaş', 'Şişli', 'Sarıyer', 'Üsküdar',
                  'Bakırköy', 'Ataşehir', 'Maltepe', 'Pendik', 'Esenler'])
     WITH ORDINALITY AS i(ilce, sira)
CROSS JOIN unnest(ARRAY['Çınar', 'Lale', 'Papatya', 'Güneş', 'Huzur',
                        'Defne', 'Manolya', 'Yakamoz', 'Erguvan', 'Zümrüt'])
     WITH ORDINALITY AS a(ad, sira)
ORDER BY i.sira, a.sira;

-- Demo ev sahibinin 6 dairesi (id 1-6)
INSERT INTO daire (bina_id, sahip_id, daire_no, oda_tipi, metrekare, kira_bedeli) VALUES
    (1, 1, '5',  '2+1', 95,  44000),
    (2, 1, '12', '3+1', 130, 62000),
    (3, 1, '3',  '2+1', 90,  34000),
    (4, 1, '18', '1+1', 60,  21000),
    (5, 1, '7',  '2+1', 85,  19500),
    (6, 1, '21', '3+1', 120, 29000);

-- Madde 7: index'in kullanılması için 100 bina x 50 = 5000 daire (diğer ev sahiplerine)
-- Kira = ilçenin taban kirası x oda katsayısı + küçük fark
INSERT INTO daire (bina_id, sahip_id, daire_no, oda_tipi, metrekare, kira_bedeli)
SELECT b.id,
       2 + b.id % 3,
       n::text,
       o.oda_tipi,
       o.metrekare + n % 10,
       i.taban * o.katsayi + (b.id * 37 + n * 53) % 100 * 50
FROM bina b
JOIN (VALUES ('Beşiktaş', 45000), ('Kadıköy', 42000), ('Sarıyer', 40000), ('Şişli', 38000),
             ('Bakırköy', 35000), ('Ataşehir', 34000), ('Üsküdar', 33000), ('Maltepe', 27000),
             ('Pendik', 22000), ('Esenler', 19000)) AS i(ilce, taban) ON i.ilce = b.ilce
CROSS JOIN generate_series(1, 50) AS n
JOIN (VALUES (0, '1+1', 55, 0.75), (1, '2+1', 85, 1.00),
             (2, '3+1', 120, 1.30), (3, '4+1', 155, 1.60))
     AS o(sira, oda_tipi, metrekare, katsayi) ON o.sira = n % 4
WHERE b.id > 6
ORDER BY b.id, n;

-- Sözleşmeler: numara sequence'ten gelir, ödeme satırlarını trigger oluşturur
-- Daire 5'in sözleşmesi bitmiştir (boş ama silinemez), daire 6'nın hiç sözleşmesi yoktur (silinebilir)
INSERT INTO sozlesme (daire_id, kiraci_id, baslangic, bitis, aylik_kira)
SELECT t.daire_id, t.kiraci_id, t.baslangic,
       (t.baslangic + t.sure_ay * INTERVAL '1 month')::date, t.aylik_kira
FROM (
    SELECT v.*, (CURRENT_DATE - v.ay_once * INTERVAL '1 month')::date - v.gun AS baslangic
    FROM (VALUES
        -- sıra, daire, kiracı, kaç ay önce, ek gün, süre (ay), aylık kira
        (1,  1,    5,  8,  10, 12, 42000),
        (2,  2,    6,  5,  15, 12, 60000),
        (3,  3,    7,  10, 5,  12, 31000),
        (4,  4,    8,  14, 8,  24, 17500),
        (5,  5,    9,  18, 3,  12, 15000),
        (6,  20,   10, 7,  12, 12, 41000),
        (7,  545,  11, 6,  20, 12, 35000),
        (8,  1210, 12, 9,  7,  12, 30500),
        (9,  2033, 13, 4,  18, 12, 36000),
        (10, 2777, 14, 11, 4,  24, 28000),
        (11, 3501, 15, 3,  9,  12, 36500),
        (12, 4333, 16, 16, 6,  12, 21000)
    ) AS v(sira, daire_id, kiraci_id, ay_once, gun, sure_ay, aylik_kira)
) AS t
ORDER BY t.sira;

-- Vadesi geçmiş ödemeler ödenir: çoğu zamanında, her 5 ödemeden biri 4-10 gün geç.
-- 1001, 1002, 1007 ve 1010'un son iki aydaki ödemeleri ödenmemiş (gecikmiş) kalır.
-- Geç ödemelerin uyari kayıtlarını trigger ekler.
UPDATE odeme
SET odeme_tarihi = CASE WHEN id % 5 = 0 AND son_odeme_tarihi < CURRENT_DATE - 10
                        THEN son_odeme_tarihi + 4 + id % 7
                        ELSE son_odeme_tarihi - id % 3 END
WHERE son_odeme_tarihi < CURRENT_DATE
  AND NOT (sozlesme_no IN (1001, 1002, 1007, 1010)
           AND son_odeme_tarihi > CURRENT_DATE - INTERVAL '2 months');

-- Diğer ev sahiplerinin gecikmiş ödemelerine uyarı yazılır.
-- Demo ev sahibininkiler (id 1) sunumda arayüzden üretilmek üzere bırakılır.
SELECT COUNT(*) AS yazilan_uyari
FROM kullanici k
CROSS JOIN LATERAL gecikenleri_uyar(k.id, 1)
WHERE k.rol = 'ev_sahibi' AND k.id <> 1;

COMMIT;

ANALYZE;  -- planner'ın index kararı için güncel istatistik
RESET client_min_messages;
