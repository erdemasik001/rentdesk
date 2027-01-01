-- RentDesk: tablolar, sequence ve index
-- Yükleme sırası: schema.sql -> objects.sql -> seed.sql
-- DİKKAT: Yeniden yüklenebilmesi için önce eski tabloları (ve verileri) siler.

DROP TABLE IF EXISTS uyari, odeme, sozlesme, daire, bina, kullanici CASCADE;
DROP SEQUENCE IF EXISTS sozlesme_no_seq;

-- Şifreleri crypt() ile hash'lemek için
CREATE EXTENSION IF NOT EXISTS pgcrypto;
-- sozlesme tablosundaki EXCLUDE kısıtında daire_id için = kullanabilmek için
CREATE EXTENSION IF NOT EXISTS btree_gist;

-- Madde 1: 6 tablo
-- Madde 2: her tabloda PRIMARY KEY, ilişkilerde REFERENCES (foreign key)

-- Madde 13: rol kolonu iki kullanıcı profilini ayırır
CREATE TABLE kullanici (
    id         INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ad_soyad   VARCHAR(100) NOT NULL,
    email      VARCHAR(100) NOT NULL UNIQUE,
    sifre_hash TEXT         NOT NULL,
    rol        VARCHAR(10)  NOT NULL CHECK (rol IN ('ev_sahibi', 'kiraci')),
    UNIQUE (id, rol)  -- daire ve sozlesme tablolarındaki rol denetimi (foreign key) için
);

CREATE TABLE bina (
    id         INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ad         VARCHAR(100) NOT NULL,
    ilce       VARCHAR(50)  NOT NULL,
    adres      VARCHAR(200) NOT NULL,
    kat_sayisi INTEGER      NOT NULL CHECK (kat_sayisi > 0),
    CONSTRAINT bina_tekrar_yok UNIQUE (ad, ilce, adres)  -- aynı bina iki kez eklenemez
);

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

-- Madde 8: sözleşme numarası 1001'den başlar, insert sırasında otomatik atanır
CREATE SEQUENCE sozlesme_no_seq START WITH 1001;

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

-- odeme_tarihi NULL ise ödeme henüz yapılmamıştır
CREATE TABLE odeme (
    id               INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sozlesme_no      INTEGER       NOT NULL REFERENCES sozlesme(sozlesme_no),
    son_odeme_tarihi DATE          NOT NULL,
    odeme_tarihi     DATE,
    tutar            NUMERIC(10,2) NOT NULL CHECK (tutar > 0)
);

-- odeme_id UNIQUE: bir ödemenin en fazla bir uyarısı olur
CREATE TABLE uyari (
    id          INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    odeme_id    INTEGER      NOT NULL UNIQUE REFERENCES odeme(id),
    gecikme_gun INTEGER      NOT NULL CHECK (gecikme_gun > 0),
    mesaj       VARCHAR(200) NOT NULL,
    olusturma   TIMESTAMP    NOT NULL DEFAULT now()
);

-- Madde 7: daire_ara fonksiyonundaki fiyat aralığı araması bu index'i kullanır
CREATE INDEX idx_daire_kira_bedeli ON daire (kira_bedeli);
