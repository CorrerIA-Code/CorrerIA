"""O álbum do Google Fotos no quadro Fotos do CorrerIA: o Google não tem um caminho oficial para um álbum compartilhado, e o robots.txt dele não deixa um robô abrir o de
alguém. Toda semana, o robô lê o projeto aberto de onde veio o jeito de ler, confere que ele ainda faz igual e compara os códigos dele com os da tabela google-photos: quando o Google muda, é lá que o conserto
aparece primeiro."""
import re

import fetch

TABLE, NAME = "google-photos", "Álbum do Google Fotos"
SOURCE = "https://github.com/eyalgal/album_slideshow"
FILE = "https://raw.githubusercontent.com/eyalgal/album_slideshow/main/custom_components/album_slideshow/google_scraper.py"
FILE_BYTES = 512 * 1024
# o que o photo_album.py do CorrerIA também usa; {rota} é o código da tabela
SAME = {"o endereço": r"photos\.google\.com/u/0/_/PhotosUi/data/batchexecute", "o que vai no pedido": r"json\.dumps\(\[[\w.]*album_key, ?\w+, ?None, ?[\w.]*auth_key\]\)",
        "como achar o álbum na página": r"{rota}\[\^\}\]\*\?request:"}
# {o nome na tabela: (o que é, onde o projeto o escreve)}
CODES = {"rota": ("o nome do pedido", r'\["([A-Za-z][A-Za-z0-9]{3,11})", ?\w+, ?None, ?"generic"\]'), "video": ("a marca de um vídeo", r"(?m)^_VIDEO\w*\s*=\s*[\"']?(\d{5,12})\b")}


def review(data, get=fetch.download):
    """O resumo de que está tudo igual. WrongPage: o código que mudou e o que o projeto passou a fazer de outro jeito."""
    code = get(FILE, FILE_BYTES).decode("utf-8", "replace")
    other, route = [], data["rota"]
    for field, (what, pattern) in CODES.items():
        m = re.search(pattern, code)
        if not m:
            other.append(f"{what} (`{field}`) não está mais onde ficava")
        elif m[1] != data[field]:
            other.append(f"{what} (`{field}`) agora é `{m[1]}`, e a tabela diz `{data[field]}`")
            route = m[1] if field == "rota" else route
    other += [what for what, pattern in SAME.items() if not re.search(pattern.replace("{rota}", re.escape(route)), code)]
    if other:
        raise fetch.WrongPage(f"o projeto não faz mais igual: {', '.join(other)}")
    return "o projeto aberto lê o álbum do mesmo jeito, com os códigos da tabela"
