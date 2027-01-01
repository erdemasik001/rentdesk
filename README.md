# RentDesk

Kiralık daire ve kiracı yönetim sistemi. PostgreSQL + Python + Streamlit + psycopg 3.

## Kurulum

PostgreSQL 14 veya üstü çalışıyor olmalı. Komutlar proje klasöründe çalıştırılır.

```bash
createdb rentdesk
psql -d rentdesk -f schema.sql -f objects.sql -f seed.sql
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Çalıştırma

```bash
.venv/bin/streamlit run app.py
```

Uygulama http://localhost:8501 adresinde açılır. Bağlantı ayarı `db.py` içindeki `BAGLANTI` satırındadır.

## Demo hesaplar

E-postalar ve şifre `seed.sql` dosyasının kullanıcılar bölümündedir.
Giriş ekranındaki "Kayıt ol" sekmesinden yeni hesap da açılabilir.

## Sunum günü

Tarihler seed'in yüklendiği güne göre üretilir. Sunumdan önce yeniden yükle
(arayüzden eklenen kayıtlar ve açılan hesaplar silinir):

```bash
psql -d rentdesk -f seed.sql
```

## Dosyalar

| Dosya | İçerik |
|---|---|
| `schema.sql` | Tablolar, sequence, index |
| `objects.sql` | View, fonksiyonlar, trigger'lar |
| `seed.sql` | Örnek veriler |
| `db.py` | Bağlantı ve NOTICE yakalama |
| `app.py` | Ekranlar |
| `stil.css` | Görünüm, animasyonlar ve gömülü çizimler |
| `.streamlit/config.toml` | Renk ve yazı tipi teması |
| `rapor.md`, `rapor.pdf` | Proje raporu |
| `ekran_goruntuleri/` | Rapordaki ekran görüntüleri |
