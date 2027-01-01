"""RentDesk arayüzü. Çalıştırma: streamlit run app.py"""
from datetime import date, timedelta
from html import escape
from pathlib import Path

import psycopg
import streamlit as st

from db import calistir, sorgu

st.set_page_config(page_title="RentDesk", page_icon=":material/home_work:", layout="wide")
st.html(Path(__file__).with_name("stil.css"))  # görünüm ayarları ayrı dosyada

ROLLER = {"ev_sahibi": "Ev sahibi", "kiraci": "Kiracı"}
ODA_TIPLERI = ["1+0", "1+1", "2+1", "3+1", "4+1"]

BASLIKLAR = {
    "id": "No", "daire_id": "No", "sozlesme_no": "Sözleşme no", "kiraci": "Kiracı", "sahip": "Ev sahibi",
    "bina": "Bina", "ilce": "İlçe", "adres": "Adres", "daire_no": "Daire no", "oda_tipi": "Oda tipi",
    "metrekare": "m²", "durum": "Durum", "kalan_gun": "Kalan", "geciken_gun": "Gecikme", "uyari_mesaji": "Uyarı",
    "odeme_sayisi": "Ödeme sayısı", "daire_sayisi": "Daire sayısı",
}
TARIH = {
    "baslangic": "Başlangıç", "bitis": "Bitiş", "son_odeme_tarihi": "Son ödeme tarihi",
    "son_tarih": "Son ödeme tarihi", "odeme_tarihi": "Ödeme tarihi",
}
PARA = {
    "kira_bedeli": "Kira", "aylik_kira": "Aylık kira", "tutar": "Tutar", "kira": "Kira",
    "toplam_gelir": "Toplam gelir", "ortalama_kira": "Ortalama kira",
}
DURUM_RENKLERI = {
    "Dolu": "siyah", "Boş": "mint",
    "Ödendi": "mint", "Geç ödendi": "lila", "Gecikti": "kirmizi", "Bekliyor": "gri",
}
EN_FAZLA_SATIR = 600  # tarayıcı yavaşlamasın diye tabloda gösterilen satır sınırı


# ---------- Yardımcılar ----------

def sayi(deger):
    """1234567 -> 1.234.567"""
    return f"{deger:,.0f}".replace(",", ".")


def baslik(metin, aciklama, *ozetler):
    """Renkli başlık bandı; altında mint, lila ve siyah (ikon, etiket, değer) kartları."""
    kartlar = "".join(
        f'<div class="kart"><span class="ikon">{ikon}</span><small>{etiket}</small><b><span>{escape(str(deger))}</span></b></div>'
        for ikon, etiket, deger in ozetler)
    tema = ["gunduz", "aksam", "gece"][list(IKONLAR).index(metin) % 3]
    st.html(f'<div class="baslik {tema}"><div><small>Merhaba, {escape(st.session_state.kullanici["ad_soyad"].split()[0])}</small><h1>{metin}</h1><p>{aciklama}</p></div>'
            f'<span class="ikon">{IKONLAR[metin]}</span></div>'
            + (f'<div class="kartlar">{kartlar}</div>' if kartlar else ""))


def hucre(kolon, deger):
    """Tek bir değeri türüne göre biçimler."""
    if deger is None:
        return "-"
    if kolon in PARA:
        return f"<b>{sayi(deger)} ₺</b>"
    if kolon in TARIH:
        return f"{deger:%d.%m.%Y}"
    if kolon == "durum":
        return f'<span class="durum {DURUM_RENKLERI[deger]}">{deger}</span>'
    if kolon in ("kalan_gun", "geciken_gun"):  # bitişi yakın veya geciken kırmızı, sonra lila, sonra mint
        renk = "kirmizi" if kolon == "geciken_gun" or deger < 60 else "lila" if deger < 180 else "mint"
        return f'<span class="durum {renk}">{deger} gün</span>'
    if kolon == "kiraci":
        return f'<span class="harf">{escape(deger[0])}</span><b>{escape(deger)}</b>'
    if kolon == "bina":
        return f'<span class="ikon">apartment</span>{escape(deger)}'
    return escape(str(deger))  # kullanıcının yazdığı metin HTML olarak çalışmasın


def tablo(satirlar, bos_mesaj="Kayıt bulunamadı.", madalya=False):
    """Sorgu sonucunu Türkçe başlıklı, hap biçimli satırlarla gösterir. madalya: ilk üç satırı vurgular."""
    if not satirlar:
        st.html(f'<div class="bos"><i></i>{bos_mesaj}</div>')
        return
    basliklar = {**BASLIKLAR, **TARIH, **PARA}
    ust = "".join(f"<th>{basliklar[k]}</th>" for k in satirlar[0])
    govde = "".join("<tr>" + "".join(f"<td>{hucre(k, v)}</td>" for k, v in s.items()) + "</tr>"
                    for s in satirlar[:EN_FAZLA_SATIR])
    st.html(f'<div class="liste{" madalyali" if madalya else ""}"><table><thead><tr>{ust}</tr></thead><tbody>{govde}</tbody></table></div>')
    if len(satirlar) > EN_FAZLA_SATIR:
        st.caption(f"{sayi(len(satirlar))} kayıttan ilk {EN_FAZLA_SATIR} tanesi gösteriliyor. Aramayı daraltın.")


def daire_kartlari(daireler):
    """Daireleri görselli kartlar olarak gösterir."""
    st.html('<div class="daireler">' + "".join(
        f'<div class="daire"><div class="kapak">{hucre("durum", d["durum"])}</div>'
        f'<b>{escape(d["bina"])}</b><small>{escape(d["ilce"])}, Daire {escape(d["daire_no"])}</small>'
        f'<p><span><i class="ikon">bed</i>{d["oda_tipi"]}<i class="ikon">square_foot</i>{d["metrekare"]} m²</span>'
        f'{hucre("kira_bedeli", d["kira_bedeli"])}</p></div>'
        for d in daireler) + "</div>")


def mesaj_ekle(tip, metin):
    """Mesaj session_state'te durduğu için st.rerun() sonrasında kaybolmaz."""
    st.session_state.mesajlar.append((tip, metin))


def mesajlari_temizle():
    st.session_state.mesajlar = []


def mesajlari_goster():
    """Mesajları sağ altta sabit kutuda gösterir; sayfa kaydırılsa da görünür."""
    if not st.session_state.mesajlar:
        return
    if any(tip == "basari" for tip, _ in st.session_state.mesajlar):
        st.html('<div class="konfeti">' + "<i></i>" * 24 + "</div>")
    with st.container(key="mesaj_kutusu"):
        for tip, metin in st.session_state.mesajlar:
            {"basari": st.success, "hata": st.error, "trigger": st.info}[tip](metin)


def form_hatasi(metin):
    """Eski mesajları silip yalnızca bu hatayı gösterir."""
    mesajlari_temizle()
    mesaj_ekle("hata", metin)
    st.rerun()


def kaydet(sql, parametreler, basari, etkisiz="İşlem yapılamadı."):
    """INSERT/UPDATE/DELETE çalıştırır, sonucu ve trigger mesajlarını saklar, sayfayı yeniler."""
    mesajlari_temizle()
    try:
        _, adet, noticelar = calistir(sql, parametreler)
        if adet > 0:
            mesaj_ekle("basari", basari)
        else:
            mesaj_ekle("hata", etkisiz)
        for metin in noticelar:  # Madde 12: trigger'dan gelen NOTICE
            mesaj_ekle("trigger", metin)
    # Madde 3: silme kısıtı. PostgreSQL 18 RestrictViolation, önceki sürümler ForeignKeyViolation verir
    except (psycopg.errors.RestrictViolation, psycopg.errors.ForeignKeyViolation):
        mesaj_ekle("hata", "Bu daire silinemez: daireye ait sözleşme kaydı var.")
    except (psycopg.errors.ExclusionViolation, psycopg.errors.DeadlockDetected):  # aynı daire aynı anda kiralanırsa
        mesaj_ekle("hata", "Sözleşme yapılamadı: daire artık boş değil.")
    except psycopg.errors.UniqueViolation as hata:
        if hata.diag.constraint_name == "bina_tekrar_yok":
            mesaj_ekle("hata", "Bu bina zaten kayıtlı: \"Kayıtlı bina\" seçeneğinden seçin.")
        else:
            mesaj_ekle("hata", "Bu binada aynı numaralı bir daire zaten kayıtlı.")
    except psycopg.errors.CheckViolation:  # Madde 3: sayı kısıtı
        mesaj_ekle("hata", "Girilen değerler geçersiz: tutarlar ve sayılar sıfırdan büyük olmalı.")
    st.rerun()


def ilceler():
    satirlar = sorgu('SELECT ilce FROM bina GROUP BY ilce ORDER BY ilce COLLATE "tr-x-icu"')
    return [s["ilce"] for s in satirlar]


def secim_kutusu(alan, etiket, secenekler, **ayar):
    """id -> açıklama sözlüğünden seçim. Varsayılan seçim yok: liste bu sırada değişirse
    Streamlit ilk kayda geçmez, None döner; böylece yanlış kayıt işlenmez."""
    return alan.selectbox(etiket, secenekler, format_func=lambda k: secenekler.get(k, ""),
                          index=None, placeholder="Seçin", **ayar)


# ---------- Giriş ----------

def giris_ekrani():
    sol, sag = st.columns(2, gap="large", vertical_alignment="center")
    sol.html('<div class="gorsel"><div class="egik"><div class="etiket">Evin, kiran, her şey tek yerde</div></div>'
             '<div class="rozet"><span class="ikon">contract</span>Sözleşmeler</div>'
             '<div class="rozet"><span class="ikon">payments</span>Ödemeler</div>'
             '<div class="rozet"><span class="ikon">key</span>Daireler</div></div>')
    sag.html('<div class="giris"><div class="logo"><span class="ikon">home_work</span>RentDesk</div>'
             '<h1>Hoş geldiniz</h1><p>Kiralık daire ve kiracı yönetim sistemi</p></div>')
    giris, kayit = sag.tabs(["Giriş yap", "Kayıt ol"])
    with giris:
        giris_formu()
    with kayit:
        kayit_formu()


def giris_formu():
    with st.form("giris"):
        email = st.text_input("E-posta", placeholder="ornek@eposta.com", icon=":material/mail:", key="giris_email").strip().lower()
        sifre = st.text_input("Şifre", type="password", placeholder="Şifreniz", icon=":material/lock:", key="giris_sifre")
        if st.form_submit_button("Giriş yap", type="primary", icon=":material/login:", width="stretch"):
            # Madde 13: rol bilgisi girişte okunur, menüyü ve yetkiyi belirler
            bulunan = sorgu("""
                SELECT id, ad_soyad, rol
                FROM kullanici
                WHERE email = %s AND sifre_hash = crypt(%s, sifre_hash)
            """, (email, sifre))
            if bulunan:
                st.session_state.kullanici = bulunan[0]
                st.rerun()
            st.error("E-posta veya şifre hatalı.")


def kayit_formu():
    with st.form("kayit"):
        ad_soyad = st.text_input("Ad soyad", max_chars=100, placeholder="Adınız ve soyadınız", icon=":material/person:",
                                 key="kayit_ad").strip()
        email = st.text_input("E-posta", max_chars=100, placeholder="ornek@eposta.com", icon=":material/mail:",
                              key="kayit_email").strip().lower()
        sifre = st.text_input("Şifre", type="password", max_chars=50, placeholder="En az 6 karakter", icon=":material/lock:",
                              key="kayit_sifre")
        rol = st.radio("Hesap türü", ROLLER, format_func=ROLLER.get, horizontal=True, width="stretch")
        gonderildi = st.form_submit_button("Kayıt ol", type="primary", icon=":material/person_add:", width="stretch")
        if not gonderildi:
            return
        if not ad_soyad or "@" not in email or len(sifre) < 6:
            st.error("Ad soyad, geçerli bir e-posta ve en az 6 karakterlik şifre girin.")
            return
        try:
            # Madde 4: insert, Madde 13: kullanıcının rolü burada belirlenir
            # Şifre düz metin saklanmaz, crypt() ile hash'lenir
            yeni = sorgu("""
                INSERT INTO kullanici (ad_soyad, email, sifre_hash, rol)
                VALUES (%s, %s, crypt(%s, gen_salt('bf')), %s)
                RETURNING id, ad_soyad, rol
            """, (ad_soyad, email, sifre, rol))
        except psycopg.errors.UniqueViolation:
            st.error("Bu e-posta ile kayıtlı bir hesap zaten var.")
            return
        st.session_state.kullanici = yeni[0]
        mesaj_ekle("basari", "Hesabınız oluşturuldu, hoş geldiniz.")
        st.rerun()


# ---------- Ev sahibi ekranları ----------
# Madde 13: her sorguda sahip_id koşulu var; sahip_id formdan değil oturumdan gelir

def dairelerim(sahip_id):
    daireler = sorgu("""
        SELECT d.id, b.ad AS bina, b.ilce, d.daire_no, d.oda_tipi, d.metrekare, d.kira_bedeli,
               CASE WHEN EXISTS (SELECT 1 FROM sozlesme s
                                 WHERE s.daire_id = d.id AND s.bitis >= CURRENT_DATE)
                    THEN 'Dolu' ELSE 'Boş' END AS durum
        FROM daire d
        JOIN bina b ON b.id = d.bina_id
        WHERE d.sahip_id = %s
        ORDER BY d.id
    """, (sahip_id,))
    dolu = sum(d["durum"] == "Dolu" for d in daireler)
    baslik("Dairelerim", "Dairelerinizi ekleyin, kirasını güncelleyin veya silin", ("home_work", "Toplam daire", sayi(len(daireler))),
           ("key", "Dolu", sayi(dolu)), ("meeting_room", "Boş", sayi(len(daireler) - dolu)))
    if 0 < len(daireler) <= 12:
        daire_kartlari(daireler)
    else:  # çok sayıda dairede liste daha okunaklı
        tablo(daireler, "Henüz daireniz yok.")

    ekle, guncelle, sil = st.tabs(["Daire ekle", "Kira güncelle", "Daire sil"])
    with ekle:
        daire_ekle(sahip_id)

    secenekler = {d["id"]: f"{d['bina']} / Daire {d['daire_no']}" for d in daireler}
    kiralar = {d["id"]: int(d["kira_bedeli"]) for d in daireler}

    with guncelle.container(key="kart_guncelle"):
        daire_id = secim_kutusu(st, "Daire", secenekler, key="guncelle_daire")
        if daire_id:
            yeni_kira = st.number_input("Yeni kira bedeli (₺)", min_value=1, max_value=99_999_999,
                                        value=kiralar[daire_id], step=500, key=f"kira_{daire_id}")
            if st.button("Kirayı güncelle", type="primary"):
                # Madde 4: update
                kaydet("UPDATE daire SET kira_bedeli = %s WHERE id = %s AND sahip_id = %s",
                       (yeni_kira, daire_id, sahip_id), "Kira bedeli güncellendi.")

    with sil.container(key="kart_sil"):
        daire_id = secim_kutusu(st, "Daire", secenekler, key="sil_daire")
        st.caption("Sözleşme kaydı olan daireler silinemez.")
        if daire_id and st.button("Daireyi sil", type="primary"):
            # Madde 4: delete, Madde 3: sözleşmesi varsa ON DELETE RESTRICT engeller
            kaydet("DELETE FROM daire WHERE id = %s AND sahip_id = %s",
                   (daire_id, sahip_id), f"{secenekler[daire_id]} silindi.")


def daire_ekle(sahip_id):
    binalar = {b["id"]: f"{b['ilce']} / {b['ad']}" for b in sorgu(
        'SELECT id, ad, ilce FROM bina ORDER BY ilce COLLATE "tr-x-icu", ad COLLATE "tr-x-icu"')}
    # Seçim formun dışında: "Yeni bina" seçilince bina alanları hemen görünür
    yeni_bina = st.radio("Bina", ["Kayıtlı bina", "Yeni bina"], horizontal=True) == "Yeni bina"

    with st.form("daire_ekle"):
        if yeni_bina:
            sol, sag = st.columns(2)
            bina_ad = sol.text_input("Bina adı", max_chars=100).strip()
            ilce = sag.selectbox("İlçe", ilceler())
            adres = sol.text_input("Adres", max_chars=200).strip()
            kat_sayisi = sag.number_input("Kat sayısı", min_value=1, max_value=200, value=5)
        else:
            bina_id = secim_kutusu(st, "Bina seç", binalar)
        sol, sag = st.columns(2)
        daire_no = sol.text_input("Daire no", max_chars=10).strip()
        oda_tipi = sag.selectbox("Oda tipi", ODA_TIPLERI, index=2)
        metrekare = sol.number_input("Metrekare", min_value=1, max_value=10_000, value=90)
        kira = sag.number_input("Kira bedeli (₺)", min_value=1, max_value=99_999_999, value=25_000, step=500)
        gonderildi = st.form_submit_button("Daireyi ekle", type="primary")

    if not gonderildi:
        return
    if not daire_no or (yeni_bina and not (bina_ad and adres)) or (not yeni_bina and not bina_id):
        form_hatasi("Lütfen tüm alanları doldurun.")
    elif yeni_bina:
        # Madde 4: insert. Bina ve daire tek SQL'de eklenir; biri hata verirse ikisi de eklenmez
        kaydet("""
            WITH yeni_bina AS (
                INSERT INTO bina (ad, ilce, adres, kat_sayisi)
                VALUES (%s, %s, %s, %s)
                RETURNING id
            )
            INSERT INTO daire (bina_id, sahip_id, daire_no, oda_tipi, metrekare, kira_bedeli)
            SELECT id, %s, %s, %s, %s, %s FROM yeni_bina
        """, (bina_ad, ilce, adres, kat_sayisi, sahip_id, daire_no, oda_tipi, metrekare, kira),
            "Bina ve daire eklendi.")
    else:
        # Madde 4: insert
        kaydet("""
            INSERT INTO daire (bina_id, sahip_id, daire_no, oda_tipi, metrekare, kira_bedeli)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (bina_id, sahip_id, daire_no, oda_tipi, metrekare, kira), "Daire eklendi.")


def aktif_sozlesmeler(sahip_id):
    # Madde 6: view
    sozlesmeler = sorgu("""
        SELECT sozlesme_no, kiraci, bina, ilce, daire_no, baslangic, bitis, aylik_kira, kalan_gun
        FROM v_aktif_sozlesmeler
        WHERE sahip_id = %s
        ORDER BY kalan_gun
    """, (sahip_id,))
    baslik("Aktif sözleşmeler", "Bitiş tarihi en yakın olan üstte", ("contract", "Sözleşme", len(sozlesmeler)),
           ("payments", "Aylık toplam kira", f"{sayi(sum(s['aylik_kira'] for s in sozlesmeler))} ₺"),
           ("event", "İlk biten sözleşme", f"{sozlesmeler[0]['kalan_gun']} gün" if sozlesmeler else "-"))
    tablo(sozlesmeler, "Aktif sözleşmeniz yok.")


def kiraci_odeme_gecmisi(sahip_id):
    ust = st.container()  # başlıktaki sayılar, sorgudan sonra buraya yazılır
    ad = st.container(key="kart_ad").text_input("Kiracı adı", placeholder="Tüm kiracılar gösteriliyor, aramak için ad yazın (örn. ışık)").strip()
    # Madde 5: girilen değere göre listeleme. Kutu boşsa tüm kiracılar gelir
    # tr-x-icu: "ışık" yazınca "Işık" da bulunur
    odemeler = sorgu("""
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
    """, (sahip_id, f"%{ad}%"))
    odenen = [o["tutar"] for o in odemeler if o["odeme_tarihi"]]
    with ust:
        baslik("Kiracı ödeme geçmişi", "Kiracılarınızın ödeme planı ve yaptığı ödemeler",
               ("receipt_long", "Ödeme planı", f"{len(odemeler)} kira"), ("check_circle", "Ödenen", f"{len(odenen)} kira"),
               ("payments", "Ödenen tutar", f"{sayi(sum(odenen))} ₺"))
    tablo(odemeler, "Bu ada uyan kiracınız yok." if ad else "Henüz kiracınız yok.")


def gelir(sahip_id):
    ust = st.container()  # başlıktaki toplam, sorgudan sonra buraya yazılır
    sol, sag = st.container(key="kart_tarih").columns(2)
    baslangic = sol.date_input("Başlangıç", date.today() - timedelta(days=180), format="DD.MM.YYYY")
    bitis = sag.date_input("Bitiş", date.today(), format="DD.MM.YYYY")
    if baslangic > bitis:
        st.error("Başlangıç tarihi bitişten sonra olamaz.")
        return
    # Madde 11b: fonksiyon
    satirlar = sorgu("SELECT * FROM ev_sahibi_gelir(%s, %s, %s)", (sahip_id, baslangic, bitis))
    with ust:
        baslik("Gelir", "Seçtiğiniz tarihler arasında tahsil edilen kira", ("receipt_long", "Ödeme sayısı", sum(s["odeme_sayisi"] for s in satirlar)),
               ("payments", "Toplam gelir", f"{sayi(sum(s['toplam_gelir'] for s in satirlar))} ₺"),
               ("star", "En çok kazandıran", satirlar[0]["bina"] if satirlar else "-"))
    tablo(satirlar, "Bu tarihlerde tahsil edilen kira yok.", madalya=True)


def geciken_odemeler(sahip_id):
    ozet = sorgu("""
        SELECT COUNT(*) AS adet, COALESCE(SUM(o.tutar), 0) AS tutar,
               COALESCE(MAX(CURRENT_DATE - o.son_odeme_tarihi), 0) AS en_uzun
        FROM odeme o
        JOIN sozlesme s ON s.sozlesme_no = o.sozlesme_no
        JOIN daire d    ON d.id = s.daire_id
        WHERE d.sahip_id = %s AND o.odeme_tarihi IS NULL AND o.son_odeme_tarihi < CURRENT_DATE
    """, (sahip_id,))[0]
    baslik("Geciken ödemeler", "Gecikenleri listeler ve her biri için uyarı kaydeder",
           ("alarm", "Geciken ödeme", ozet["adet"]), ("payments", "Geciken tutar", f"{sayi(ozet['tutar'])} ₺"),
           ("hourglass_bottom", "En uzun gecikme", f"{ozet['en_uzun']} gün"))
    with st.form("geciken"):
        min_gun = st.number_input("En az kaç gün gecikmiş?", min_value=1, max_value=3650, value=1)
        gonderildi = st.form_submit_button("Listele ve uyarı üret", type="primary")
    if gonderildi:
        # Madde 11c: CURSOR ve RECORD kullanan fonksiyon, uyari tablosuna da yazar
        satirlar = sorgu("SELECT * FROM gecikenleri_uyar(%s, %s)", (sahip_id, min_gun))
        if satirlar:
            st.success(f"{len(satirlar)} geciken ödeme için uyarı kaydedildi.")
        tablo(satirlar, "Bu koşula uyan geciken ödeme yok.")
    else:
        st.html('<div class="adimlar">'
                '<div><i>1</i><b>Gün sınırını seçin</b><small>En az kaç gün gecikmiş ödemeleri istediğinizi yazın.</small></div>'
                '<div><i>2</i><b>Listeleyin</b><small>Geciken kiralar kiracı adı ve gecikme günüyle listelenir.</small></div>'
                '<div><i>3</i><b>Uyarı kaydedilir</b><small>Kiracı uyarıyı kendi Ödemelerim ekranında görür.</small></div></div>')


# ---------- Kiracı ekranları ----------
# Madde 13: sözleşme ve ödeme işlemlerinde kiraci_id oturumdan gelir

def daire_arama(kiraci_id):
    ust = st.container()  # başlıktaki sayılar, sorgudan sonra buraya yazılır
    with st.form("daire_ara"):
        sol, orta, sag = st.columns(3)
        ilce = sol.selectbox("İlçe", ["Tümü"] + ilceler())
        min_kira = orta.number_input("En düşük kira (₺)", min_value=0, max_value=99_999_999, value=20_000, step=500)
        max_kira = sag.number_input("En yüksek kira (₺)", min_value=0, max_value=99_999_999, value=25_000, step=500)
        st.form_submit_button("Ara", type="primary")
    # Madde 7 ve Madde 11a: fonksiyondaki fiyat koşulu idx_daire_kira_bedeli index'ini kullanır
    satirlar = sorgu("SELECT * FROM daire_ara(%s, %s, %s)",
                     (None if ilce == "Tümü" else ilce, min_kira, max_kira))
    bos = [s for s in satirlar if s["durum"] == "Boş"]  # kiraya göre sıralı gelir
    with ust:
        baslik("Daire ara", "İlçe ve kira aralığına göre arayın",
               ("search", "Bulunan daire", sayi(len(satirlar))), ("meeting_room", "Boş", sayi(len(bos))),
               ("sell", "En uygun kira", f"{sayi(bos[0]['kira_bedeli'])} ₺" if bos else "-"))
    if min_kira > max_kira:
        st.error("En düşük kira, en yüksek kiradan büyük olamaz.")
        return
    if bos:
        st.subheader(":material/sell: En uygun boş daireler")
        daire_kartlari(bos[:3])
    st.subheader(":material/list: Tüm sonuçlar")
    tablo(satirlar, "Bu koşullara uyan daire yok.")


def bos_daireler(kiraci_id):
    ust = st.container()  # başlıktaki sayılar, sorgudan sonra buraya yazılır
    ilce = st.container(key="kart_ilce").selectbox("İlçe", ilceler())
    # Madde 9: tüm daireler EXCEPT aktif sözleşmesi olan daireler
    daireler = sorgu("""
        SELECT d.id, b.ad AS bina, d.daire_no, d.oda_tipi, d.metrekare, d.kira_bedeli
        FROM (SELECT id FROM daire
              EXCEPT
              SELECT daire_id FROM sozlesme WHERE bitis >= CURRENT_DATE) AS bos
        JOIN daire d ON d.id = bos.id
        JOIN bina b  ON b.id = d.bina_id
        WHERE b.ilce = %s
        ORDER BY d.kira_bedeli, d.id
    """, (ilce,))
    kiralar = [d["kira_bedeli"] for d in daireler]
    with ust:
        baslik("Boş daireler ve sözleşme", "Bir ilçe seçin, beğendiğiniz daire için sözleşme yapın",
               ("meeting_room", f"{ilce}, boş daire", sayi(len(daireler))),
               ("sell", "En düşük kira", f"{sayi(min(kiralar))} ₺" if kiralar else "-"),
               ("diamond", "En yüksek kira", f"{sayi(max(kiralar))} ₺" if kiralar else "-"))
    if daireler:
        daire_kartlari([{**d, "ilce": ilce, "durum": "Boş"} for d in daireler[:3]])
    tablo(daireler, "Bu ilçede boş daire yok.")
    if not daireler:
        return

    st.subheader(":material/contract_edit: Sözleşme yap")
    secenekler = {d["id"]: f"No {d['id']}: {d['bina']} / Daire {d['daire_no']}, "
                           f"{d['oda_tipi']}, {int(d['kira_bedeli'])} ₺" for d in daireler}
    with st.form("sozlesme"):
        daire_id = secim_kutusu(st, "Daire", secenekler)
        sol, sag = st.columns(2)
        baslangic = sol.date_input("Başlangıç", date.today(), min_value=date.today(), format="DD.MM.YYYY")
        sure_ay = sag.number_input("Süre (ay)", min_value=1, max_value=60, value=12)
        gonderildi = st.form_submit_button("Sözleşmeyi yap", type="primary")
    if gonderildi and not daire_id:
        form_hatasi("Daire seçilmedi veya seçtiğiniz daire artık boş değil.")
    elif gonderildi:
        # Madde 8: sozlesme_no yazılmaz, sequence'ten otomatik gelir
        # Madde 12a: insert, ödeme planını oluşturan trigger'ı çalıştırır
        # Daire dolduysa veya başlangıç geçmişteyse hiçbir satır eklenmez
        kaydet("""
            INSERT INTO sozlesme (daire_id, kiraci_id, baslangic, bitis, aylik_kira)
            SELECT d.id, %(kiraci_id)s, %(baslangic)s::date,
                   (%(baslangic)s::date + %(sure_ay)s * INTERVAL '1 month')::date, d.kira_bedeli
            FROM daire d
            WHERE d.id = %(daire_id)s
              AND %(baslangic)s::date >= CURRENT_DATE
              AND NOT EXISTS (SELECT 1 FROM sozlesme s
                              WHERE s.daire_id = d.id AND s.bitis >= CURRENT_DATE)
        """, {"kiraci_id": kiraci_id, "daire_id": daire_id, "baslangic": baslangic, "sure_ay": sure_ay},
            "Sözleşme yapıldı.", "Sözleşme yapılamadı: daire artık boş değil.")


def odemelerim(kiraci_id):
    odemeler = sorgu("""
        SELECT o.id, b.ad AS bina, d.daire_no, o.son_odeme_tarihi, o.odeme_tarihi, o.tutar,
               CASE WHEN o.odeme_tarihi > o.son_odeme_tarihi THEN 'Geç ödendi'
                    WHEN o.odeme_tarihi IS NOT NULL          THEN 'Ödendi'
                    WHEN o.son_odeme_tarihi < CURRENT_DATE   THEN 'Gecikti'
                    ELSE 'Bekliyor' END AS durum,
               u.mesaj AS uyari_mesaji
        FROM odeme o
        JOIN sozlesme s   ON s.sozlesme_no = o.sozlesme_no
        JOIN daire d      ON d.id = s.daire_id
        JOIN bina b       ON b.id = d.bina_id
        LEFT JOIN uyari u ON u.odeme_id = o.id
        WHERE s.kiraci_id = %s
        ORDER BY o.son_odeme_tarihi, o.id
    """, (kiraci_id,))

    baslik("Ödemelerim", "Kira ödemeleriniz ve gecikme uyarıları",
           ("warning", "Geciken", sum(o["durum"] == "Gecikti" for o in odemeler)),
           ("schedule", "Bekleyen", sum(o["durum"] == "Bekliyor" for o in odemeler)),
           ("check_circle", "Ödenen", sum(o["odeme_tarihi"] is not None for o in odemeler)))

    odenmemis = {o["id"]: f"{o['son_odeme_tarihi']:%d.%m.%Y}, {o['bina']} / Daire {o['daire_no']}, "
                          f"{int(o['tutar'])} ₺ ({o['durum']})"
                 for o in odemeler if o["odeme_tarihi"] is None}
    if odenmemis:
        with st.form("odeme"):
            odeme_id = secim_kutusu(st, "Ödenecek kira", odenmemis)
            st.caption("Ödeme bugünün tarihiyle kaydedilir.")
            gonderildi = st.form_submit_button("Ödemeyi yap", type="primary")
        if gonderildi and not odeme_id:
            form_hatasi("Lütfen ödenecek kirayı seçin.")
        elif gonderildi:
            # Madde 12b: odeme_tarihi güncellenince gecikmeyi kontrol eden trigger çalışır
            # Tarihi kiracı seçmez, veritabanı verir; geç ödeme eski tarihle gizlenemez
            kaydet("""
                UPDATE odeme o
                SET odeme_tarihi = CURRENT_DATE
                FROM sozlesme s
                WHERE s.sozlesme_no = o.sozlesme_no
                  AND o.id = %(odeme_id)s
                  AND s.kiraci_id = %(kiraci_id)s
                  AND o.odeme_tarihi IS NULL
            """, {"odeme_id": odeme_id, "kiraci_id": kiraci_id}, "Ödeme kaydedildi.")
    tablo(odemeler, "Ödeme kaydınız yok.")


def ilce_analizi(kiraci_id):
    ust = st.container()  # başlıktaki sayılar, sorgudan sonra buraya yazılır
    tutar = st.container(key="kart_tutar").number_input("Ortalama kirası şu tutarın üstünde olan ilçeler (₺)",
                                                        min_value=0, max_value=99_999_999, value=30_000, step=1000)
    # Madde 10: aggregate fonksiyonlar ve HAVING
    satirlar = sorgu("""
        SELECT b.ilce, COUNT(*) AS daire_sayisi, ROUND(AVG(d.kira_bedeli), 2) AS ortalama_kira
        FROM daire d
        JOIN bina b ON b.id = d.bina_id
        GROUP BY b.ilce
        HAVING AVG(d.kira_bedeli) > %s
        ORDER BY ortalama_kira DESC
    """, (tutar,))
    with ust:
        baslik("İlçe kira analizi", "Ortalama kirası belirlediğiniz tutarı aşan ilçeler",
               ("location_city", "İlçe sayısı", len(satirlar)),
               ("trending_up", "En pahalı ilçe", satirlar[0]["ilce"] if satirlar else "-"),
               ("trending_down", "Listedeki en uygun", satirlar[-1]["ilce"] if satirlar else "-"))
    tablo(satirlar, "Bu tutarın üstünde ortalaması olan ilçe yok.", madalya=True)


# ---------- Menü ----------

# Madde 13: her rolün menüsü farklı
MENULER = {
    "ev_sahibi": {
        "Dairelerim": dairelerim,
        "Aktif sözleşmeler": aktif_sozlesmeler,
        "Kiracı ödeme geçmişi": kiraci_odeme_gecmisi,
        "Gelir": gelir,
        "Geciken ödemeler": geciken_odemeler,
    },
    "kiraci": {
        "Daire ara": daire_arama,
        "Boş daireler ve sözleşme": bos_daireler,
        "Ödemelerim": odemelerim,
        "İlçe kira analizi": ilce_analizi,
    },
}

IKONLAR = {
    "Dairelerim": "home_work", "Aktif sözleşmeler": "contract", "Kiracı ödeme geçmişi": "history",
    "Gelir": "payments", "Geciken ödemeler": "alarm", "Daire ara": "search",
    "Boş daireler ve sözleşme": "key", "Ödemelerim": "receipt_long", "İlçe kira analizi": "location_city",
}

st.session_state.setdefault("mesajlar", [])

if "kullanici" not in st.session_state:
    giris_ekrani()
else:
    kullanici = st.session_state.kullanici
    menu = MENULER[kullanici["rol"]]
    with st.sidebar:
        st.html('<div class="logo"><span class="ikon">home_work</span>RentDesk</div>')
        secim = st.radio("Menü", menu, on_change=mesajlari_temizle, label_visibility="collapsed", width="stretch",
                         format_func=lambda ad: f":material/{IKONLAR[ad]}: {ad}")
        with st.container(key="hesap"):
            ad = escape(kullanici["ad_soyad"])
            st.html(f'<div class="kisi"><span class="harf">{ad[0]}</span>'
                    f'<div><b>{ad}</b><small>{ROLLER[kullanici["rol"]]}</small></div></div>')
            if st.button("Çıkış yap", icon=":material/logout:", width="stretch"):
                st.session_state.clear()
                st.rerun()
    mesajlari_goster()
    menu[secim](kullanici["id"])
