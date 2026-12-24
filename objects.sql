-- RentDesk: view, fonksiyonlar ve trigger'lar

-- Madde 6: aktif sözleşmeler view'ı
-- sahip_id, ev sahibinin yalnızca kendi kayıtlarını görmesi için var (Madde 13)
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


-- Madde 11a ve Madde 7: ilçe ve fiyat aralığına göre daire arama
-- p_ilce NULL gelirse tüm ilçelerde arar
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


-- Madde 11b: iki tarih arasında tahsil edilen kira, daire bazında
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


-- Madde 11c: CURSOR ve RECORD kullanan fonksiyon
-- En az p_min_gun gecikmiş, ödenmemiş kiraları gezer, uyari tablosuna yazar ve listeler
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


-- Madde 12a: yeni sözleşmenin her ayı için ödeme satırı oluşturur
-- Bitiş günü hariçtir: 1 yıllık sözleşme 12 ödeme üretir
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


-- Madde 12b: ödeme yapılınca gecikme olup olmadığını kontrol eder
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
