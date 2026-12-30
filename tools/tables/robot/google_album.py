"""O álbum do Google Fotos no quadro Fotos do CorrerIA: o Google não tem um caminho oficial para um álbum compartilhado, e o robots.txt dele não deixa um robô abrir o de
alguém. Toda semana, o robô lê o projeto aberto de onde veio o jeito de ler e confere que ele ainda faz igual: quando o Google muda, é lá que o conserto aparece primeiro."""
import re

import fetch

NAME = "Álbum do Google Fotos"
SOURCE = "https://github.com/eyalgal/album_slideshow"
FILE = "https://raw.githubusercontent.com/eyalgal/album_slideshow/main/custom_components/album_slideshow/google_scraper.py"
FILE_BYTES = 512 * 1024
# o que o photo_album.py do CorrerIA também usa
SAME = {"o endereço": r"photos\.google\.com/u/0/_/PhotosUi/data/batchexecute", "o nome do pedido": r'\["snAcKc", ?\w+, ?None, ?"generic"\]',
        "o que vai no pedido": r"json\.dumps\(\[[\w.]*album_key, ?\w+, ?None, ?[\w.]*auth_key\]\)", "como achar o álbum na página": r"snAcKc\[\^\}\]\*\?request:", "a marca de um vídeo": r"\b76647426\b"}


def review(get=fetch.download):
    """O resumo de que está tudo igual. WrongPage: o que o projeto passou a fazer de outro jeito."""
    code = get(FILE, FILE_BYTES).decode("utf-8", "replace")
    other = [what for what, pattern in SAME.items() if not re.search(pattern, code)]
    if other:
        raise fetch.WrongPage(f"o projeto não faz mais igual: {', '.join(other)}")
    return "o projeto aberto lê o álbum do mesmo jeito"
