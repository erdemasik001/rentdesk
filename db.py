"""PostgreSQL bağlantısı. SQL'ler app.py'de açık yazılır, değerler parametreyle gelir."""
import psycopg
from psycopg.rows import dict_row

BAGLANTI = "host=localhost dbname=rentdesk"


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


def sorgu(sql, parametreler=()):
    """Yalnızca satırları isteyen ekranlar için kısa yol."""
    return calistir(sql, parametreler)[0]
