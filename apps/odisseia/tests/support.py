"""Apoio dos testes: um TMDB e um IGDB de mentira (com títulos e jogos inventados), o servidor do OdisseIA numa porta livre e pedidos.

Os títulos, os nomes e as capas são inventados.

Os testes não deixam lixo na pasta temporária: tudo o que o tempfile cria (a pasta do app, as dos testes, os perfis do Chromium do Playwright e o que
os processos filhos criam) fica numa pasta só deste processo (TEMP_ROOT), que sai no fim, também quando um teste falha."""
import contextlib
import atexit
import base64
import json
import os
import re
import shutil
import socket
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app")
sys.path[:0] = [APP, os.path.join(ROOT, "tests")]



def fonte_da_tela():
    """A tela como foi escrita (as partes da web/, sem os import), para o teste que lê o código: o app.js é montado, com outras aspas e outros nomes."""
    parts = []
    for folder, folders, names in os.walk(os.path.join(ROOT, "web")):
        folders[:] = sorted(p for p in folders if p != "vendor")
        for n in sorted(n for n in names if n.endswith(".js")):
            with open(os.path.join(folder, n), encoding="utf-8") as f:
                parts.append(re.sub(r"^import [^\n]*;\n|^export (?=const |let |function |async function )", "", f.read(), flags=re.M))
    return "".join(parts)


KEY = "a" * 32
TOKEN = "eyJteste.token.leitura"
REFUSED_KEY = "c" * 32  # passa na porta, mas o /authentication diz que não
COVERS = {
    "/viagem.jpg": base64.b64decode("/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAA0JCgsKCA0LCgsODg0PEyAVExISEyccHhcgLikxMC4pLSwzOko+MzZGNywtQFdBRkxOUlNSMj5aYVpQYEpRUk//2wBDAQ4ODhMREyYVFSZPNS01T09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT0//wAARCABaADwDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwCjRRRXvGwUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRXVf8Id/1EP8AyD/9lUTqwp/ExN2OVorqv+EO/wCoh/5B/wDsqP8AhDv+oh/5B/8Asqz+tUu/5i5kcrRXVf8ACHf9RD/yD/8AZUf8Id/1EP8AyD/9lR9apd/zDmRytFbWs6D/AGXaJP8AavN3SBNvl7exOep9Kxa1hOM1eI07hXqdeWV6nXFjvs/MmYUUUVwEBRRRQBgeMv8AkExf9dx/6C1cXXaeMv8AkExf9dx/6C1cXXq4T+GaR2Crf9p6h/z/AF1/3+b/ABqpRXQ0nuUW/wC09Q/5/rr/AL/N/jR/aeof8/11/wB/m/xqpRS5I9hFv+09Q/5/rr/v83+NH9p6h/z/AF1/3+b/ABqpRRyR7ATzXl1cIEnuZpVByA7lhn8agooqkkthn//Z"),
    "/estrelas.jpg": base64.b64decode("/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAA0JCgsKCA0LCgsODg0PEyAVExISEyccHhcgLikxMC4pLSwzOko+MzZGNywtQFdBRkxOUlNSMj5aYVpQYEpRUk//2wBDAQ4ODhMREyYVFSZPNS01T09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT0//wAARCABaADwDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwDNooor3jxwooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiur/AOEM/wCoh/5B/wDsqznVhT+Jlwpyn8JylFdX/wAIZ/1EP/IP/wBlR/whn/UQ/wDIP/2VZ/WqXf8AMv6vU7HKUV1f/CGf9RD/AMg//ZUf8IZ/1EP/ACD/APZUfWqXf8w+r1OxylFbeteH/wCybNLj7V5u6QJt8vb2Jz1PpWJWsJxmrxM5RcXZhXq9eUV6vXHjfs/M6sJ1CiiiuA7AooooA57xr/yCIv8AruP/AEFq4mu28a/8giL/AK7j/wBBauJr1MJ/DPOxPxhVr+1NR/5/7r/v83+NVaK6Wk9zFNrYtf2pqP8Az/3X/f5v8aP7U1H/AJ/7r/v83+NVaKXJHsHM+5a/tTUf+f8Auv8Av83+NH9qaj/z/wB1/wB/m/xqrRRyR7BzPuTT3l3cIEuLmaVQchXkLDPrzUNFFNJLYTdz/9k="),
    "/texto.jpg": b"isto nao e uma imagem",
    "/farol.jpg": base64.b64decode("/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAA0JCgsKCA0LCgsODg0PEyAVExISEyccHhcgLikxMC4pLSwzOko+MzZGNywtQFdBRkxOUlNSMj5aYVpQYEpRUk//2wBDAQ4ODhMREyYVFSZPNS01T09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT0//wAARCABaADwDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwCtRRRSPBCiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKK6f8A4RH/AKf/APyD/wDZUGkKU6nwo5iiun/4RH/p/wD/ACD/APZUf8Ij/wBP/wD5B/8AsqZp9Vq9vyOYorp/+ER/6f8A/wAg/wD2VH/CI/8AT/8A+Qf/ALKgPqtXt+RzFFbGsaF/Zlqs/wBp83c4THl7exPqfSsekZThKDtIK9OrzGvTqZ2YL7XyCiiig7wooooAwvF//IKi/wCu4/8AQWrjq7Hxf/yCov8AruP/AEFq46g8vF/xAq1/aV//AM/1z/39b/GqtFI5k2ti1/aV/wD8/wBc/wDf1v8AGj+0r/8A5/rn/v63+NVaKB88u5a/tK//AOf65/7+t/jR/aV//wA/1z/39b/GqtFAc8u5NNd3M6BJ7iaRQcgO5Iz+NQ0UUCbb3P/Z"),
}
WHERE = {"results": {"BR": {"link": "https://www.themoviedb.org/movie/101/watch?locale=BR",
                           "flatrate": [{"provider_name": "Cine Lumen"}], "rent": [{"provider_name": "Loja Pipoca"}]},
                    "US": {"flatrate": [{"provider_name": "Outro"}]}}}
MOVIES = {
    101: {"id": 101, "title": "A Grande Viagem", "original_title": "The Long Trip", "release_date": "2019-05-10", "runtime": 132,
          "genres": [{"name": "Aventura"}, {"name": "Drama"}], "overview": "Uma família cruza o país num ônibus velho.",
          "poster_path": "/viagem.jpg", "status": "Released", "watch/providers": WHERE,
          # Os vídeos: o trailer em português vem antes do em inglês, e o do Vimeo não conta
          "videos": {"results": [{"site": "YouTube", "type": "Clip", "key": "clipe000001", "iso_639_1": "pt"},
                                 {"site": "Vimeo", "type": "Trailer", "key": "vimeo000001", "iso_639_1": "pt"},
                                 {"site": "YouTube", "type": "Trailer", "key": "trailerEN01", "iso_639_1": "en", "official": True, "published_at": "2019-04-01T00:00:00.000Z"},
                                 {"site": "YouTube", "type": "Trailer", "key": "trailerPT01", "iso_639_1": "pt", "official": True, "published_at": "2019-03-01T00:00:00.000Z"}]},
          # A idade indicada, a mais alta das do Brasil
          "release_dates": {"results": [{"iso_3166_1": "US", "release_dates": [{"certification": "R", "type": 3, "release_date": "2019-05-01T00:00:00.000Z"}]},
                                        {"iso_3166_1": "BR", "release_dates": [{"certification": "10", "type": 3, "release_date": "2019-05-10T00:00:00.000Z"}, {"certification": "12", "type": 4, "release_date": "2019-09-10T00:00:00.000Z"}]}]},
          "belongs_to_collection": {"id": 301, "name": "Coleção A Grande Viagem", "poster_path": "/viagem.jpg"}},
    105: {"id": 105, "title": "A Grande Viagem 2", "original_title": "The Long Trip 2", "release_date": "2022-07-01", "runtime": 120, "genres": [],
          "overview": "A família volta para a estrada.", "poster_path": "/viagem.jpg", "watch/providers": {"results": {}},
          "belongs_to_collection": {"id": 301, "name": "Coleção A Grande Viagem", "poster_path": "/viagem.jpg"}},
    106: {"id": 106, "title": "A Grande Viagem 3", "original_title": "The Long Trip 3", "release_date": "2027-06-01", "runtime": None, "genres": [],
          "overview": "", "poster_path": None, "watch/providers": {"results": {}}, "belongs_to_collection": {"id": 301, "name": "Coleção A Grande Viagem", "poster_path": "/viagem.jpg"}},
    103: {"id": 103, "title": "Farol Distante", "original_title": "Farol Distante", "release_date": "2021-08-01", "runtime": 95,
          "genres": [{"name": "Suspense"}], "overview": "", "poster_path": "/farol.jpg", "status": "Released", "watch/providers": {"results": {}}},
}
SERIES = {
    202: {"id": 202, "name": "Mar de Estrelas", "original_name": "Sea of Stars", "first_air_date": "2023-02-01", "status": "Returning Series",
          "genres": [{"name": "Ficção científica"}], "overview": "Uma tripulação perdida tenta voltar para casa.", "poster_path": "/estrelas.jpg",
          "seasons": [{"season_number": 0, "episode_count": 2}, {"season_number": 1, "episode_count": 3}, {"season_number": 2, "episode_count": 4}],
          "last_episode_to_air": {"air_date": "2026-11-20", "season_number": 2, "episode_number": 2, "name": "A Volta"},
          "next_episode_to_air": {"air_date": "2026-11-27", "season_number": 2, "episode_number": 3, "name": "O Farol"},
          "watch/providers": {"results": {"BR": {"flatrate": [{"provider_name": "Cine Lumen"}]}}},
          "content_ratings": {"results": [{"iso_3166_1": "US", "rating": "TV-MA"}, {"iso_3166_1": "BR", "rating": "A14"}]}},
    204: {"id": 204, "name": "Casa no Morro", "original_name": "Casa no Morro", "first_air_date": "2018-03-01", "status": "Ended",
          "genres": [{"name": "Comédia"}], "overview": "Três irmãos dividem uma casa.", "poster_path": None,
          "seasons": [{"season_number": 1, "episode_count": 2}],
          "last_episode_to_air": {"air_date": "2018-04-01", "season_number": 1, "episode_number": 2, "name": "Fim"},
          "next_episode_to_air": None, "watch/providers": {"results": {}}},
}


# Os episódios de cada temporada, na página dela
EPISODES = {(202, 1): ["A Partida", "À Deriva", "O Sinal"], (202, 2): ["O Retorno", "A Volta", "O Farol", "Terra à Vista"]}

COLLECTIONS = {
    301: {"id": 301, "name": "Coleção A Grande Viagem", "original_name": "The Long Trip Collection", "overview": "Os três filmes da família na estrada.",
          "poster_path": "/viagem.jpg", "parts": [{"id": 106, "title": "A Grande Viagem 3", "release_date": "2027-06-01"},
                                                  {"id": 101, "title": "A Grande Viagem", "original_title": "The Long Trip", "release_date": "2019-05-10", "poster_path": "/viagem.jpg"},
                                                  {"id": 105, "title": "A Grande Viagem 2", "release_date": "2022-07-01"}, {"id": "x"}]},
}


IGDB_ID = "idteste0123456789abcd"
IGDB_SECRET = "segredoteste0123456789"


def _when(iso):
    return int(datetime.fromisoformat(iso + "T12:00:00").replace(tzinfo=timezone.utc).timestamp())


SAGA = [{"id": 501, "name": "Saga da Torre"}]
# O tempo para terminar, em segundos (o 705 sem nada; o 702 só com tudo)
DURATIONS = {701: {"hastily": 43200, "normally": 72000, "completely": 144000}, 702: {"completely": 90000}, 709: {"hastily": 3600 * 80}, 710: {"hastily": 2400}}
GAMES = {
    701: {"id": 701, "name": "Torre do Relógio", "first_release_date": _when("2021-06-15"), "cover": {"id": 1, "image_id": "co1torre"},
          "game_type": 0, "summary": "A clock tower puzzle adventure.", "genres": [{"id": 1, "name": "Puzzle"}, {"id": 2, "name": "Adventure"}],
          "platforms": [{"id": 6, "name": "PC (Microsoft Windows)"}, {"id": 167, "name": "PlayStation 5"}, {"id": 6, "name": "PC (Microsoft Windows)"}],
          "collections": SAGA, "videos": [{"name": "Gameplay", "video_id": "jogando0001"}, {"name": "Launch Trailer", "video_id": "jogotrailer"}],
          "url": "https://www.igdb.com/games/torre-do-relogio", "total_rating": 88, "total_rating_count": 400},
    702: {"id": 702, "name": "Torre do Relógio 2", "first_release_date": _when("2024-03-01"), "cover": {"id": 2, "image_id": "co2torre"},
          "category": 0, "summary": "The tower again.", "platforms": [{"id": 130, "name": "Nintendo Switch"}], "collections": SAGA},
    703: {"id": 703, "name": "Torre do Relógio 3", "first_release_date": _when("2027-03-01"), "game_type": 0, "collections": SAGA},
    704: {"id": 704, "name": "Torre do Relógio Remasterizado", "first_release_date": _when("2025-01-10"), "game_type": 9, "collections": SAGA,
          "cover": {"id": 4, "image_id": "co4torre"}},
    705: {"id": 705, "name": "Ilha dos Ventos", "first_release_date": _when("2025-10-01"), "cover": {"id": 5, "image_id": "co5ilha"},
          "game_type": 0, "summary": "Sail between windy islands.", "platforms": [{"id": 130, "name": "Nintendo Switch"}, {"id": 82, "name": "Web browser"}],
          "total_rating": 91, "total_rating_count": 300, "hypes": 50, "url": "https://outro.site/ilha"},
    706: {"id": 706, "name": "Torre do Relógio Pacote", "game_type": 3, "collections": SAGA},
    707: {"id": 707, "name": "Torre do Relógio Trilha Sonora", "game_type": 1},
    708: {"id": 708, "name": "Torre do Relógio Deluxe", "game_type": 0, "version_parent": 701},
    # Os jogos das lojas de mentira (tests/fake_stores.py), para pôr da Biblioteca na lista
    709: {"id": 709, "name": "Rio de Pedra", "first_release_date": _when("2024-08-20"), "game_type": 0, "platforms": [{"id": 6, "name": "PC (Microsoft Windows)"}]},
    710: {"id": 710, "name": "Coral Runner", "first_release_date": _when("2023-02-10"), "game_type": 0},
    711: {"id": 711, "name": "Farol Distante", "first_release_date": _when("2026-03-05"), "game_type": 0},
    # Um jogo da comunidade (mod) que o search do IGDB deixa fora dos 40 (os mais conhecidos da série na frente)
    712: {"id": 712, "name": "Torre do Relógio: Para Sempre", "first_release_date": _when("2026-05-01"), "game_type": 5,
          "url": "https://www.igdb.com/games/torre-do-relogio-para-sempre", "fora_da_busca": True, "apelidos": ["TDR Para Sempre"]},
}
GAME_COLLECTIONS = {501: {"id": 501, "name": "Saga da Torre"}}
POPULAR = {1: [705, 707, 701, 702, 999], 3: [701]}
POPULARITY_TYPES = [{"id": 1, "popularity_source": 121, "name": "Visits"}, {"id": 2, "popularity_source": 121, "name": "Want to Play"}, {"id": 3, "popularity_source": 121, "name": "Playing"},
                    {"id": 5, "popularity_source": 1, "name": "24hr Peak Players"}]


# a Open Library de mentira: livros, autores e ISBN inventados
BOOKS = {
    901: {"key": "/works/OL901W", "title": "O Farol das Marés", "author_name": ["Ana Autora"], "first_publish_year": 2001, "cover_i": 5001,
          "number_of_pages_median": 320, "isbn": ["9786500000016", "6500000013"], "subject": ["Aventura", "Mar"]},
    902: {"key": "/works/OL902W", "title": "A Torre de Vidro", "author_name": ["Beto Escritor", "Ana Autora"], "first_publish_year": 1998,
          "isbn": ["9786500000023"], "subject": ["Mistério"]},
    903: {"key": "/works/OL903W", "title": "The Glass Lighthouse", "author_name": ["Carla Writer"], "first_publish_year": 2015, "cover_i": 5003,
          "number_of_pages_median": 210, "isbn": ["9786500000030"], "editions": {"docs": [{"title": "O Farol de Vidro", "language": ["por"]}]}},
}
BOOK_SYNOPSES = {901: {"description": {"type": "/type/text", "value": "Uma faroleira e o mar que não devolve nada."}}, 902: {"description": "Um mistério numa torre."}, 903: {}}
BOOK_COVERS = {"5001": "/viagem.jpg", "5003": "/estrelas.jpg"}
# O Google Books e a BrasilAPI de mentira (livros e ISBN inventados, com o dígito do fim certo)
GB_KEY = "AIzaChaveDeMentiraDoGoogleBooks0001"
GB_VOLUMES = {
    "gbRioLua01": {"id": "gbRioLua01", "volumeInfo": {
        "title": "Rio Lua", "authors": ["Ana Autora"], "publisher": "Editora Sol", "publishedDate": "2019-03-01", "language": "pt",
        "description": "<p>Uma travessia de <b>canoa</b> sob a lua &amp; as estrelas.</p>", "pageCount": 240, "categories": ["Fiction / General"],
        "industryIdentifiers": [{"type": "ISBN_10", "identifier": "6500000048"}, {"type": "ISBN_13", "identifier": "9786500000047"}],
        "imageLinks": {"thumbnail": "http://books.google.com/x"}, "canonicalVolumeLink": "https://books.google.com/books/about/Rio_Lua.html?id=gbRioLua01"}},
    "gbCidadeSol": {"id": "gbCidadeSol", "volumeInfo": {
        "title": "Cidade Sol", "authors": ["Beto Escritor"], "publishedDate": "2021", "language": "pt", "pageCount": 180,
        "industryIdentifiers": [{"type": "ISBN_13", "identifier": "9786500000054"}]}},
    "gbSunCity01": {"id": "gbSunCity01", "volumeInfo": {
        "title": "Sun City Lua", "authors": ["Carla Writer"], "publishedDate": "2015-01-01", "language": "en", "pageCount": 300,
        "industryIdentifiers": [{"type": "ISBN_13", "identifier": "9786500000061"}], "imageLinks": {"smallThumbnail": "http://x"}}},
}
BRASILAPI_BOOKS = {
    "9786500000078": {"isbn": "9786500000078", "title": "Jogo Coral", "subtitle": None, "authors": ["Ana Autora"], "publisher": "Editora Mar",
                      "synopsis": "Um jogo de tabuleiro no fundo do mar.", "year": 2022, "page_count": 128, "subjects": ["Literatura", "literatura"],
                      "cover_url": None, "provider": "cbl"},
    "9786500000047": {"isbn": "9786500000047", "title": "Rio Lua", "authors": ["Ana Autora"], "publisher": "Editora Sol", "synopsis": "",
                      "year": 2019, "page_count": 240, "subjects": [], "cover_url": None, "provider": "cbl"},
}
GB_COVERS = {"gbRioLua01": "/viagem.jpg", "gbSunCity01": "/estrelas.jpg", "ISBN9786500000078": "/farol.jpg"}
ISBN_OL_COVERS = {"9786500000047": "/estrelas.jpg"}


class FakeTMDB:
    """O TMDB de mentira: a mesma forma das respostas de verdade, só com os títulos daqui. pedidos: o que chegou."""

    def __init__(self):
        self.requests = []
        self.tokens = set()
        self.n_token = 0
        self.igdb_failure, self.weather_failure = 0, False
        self.ol_failure = 0  # o código que a Open Library de mentira responde (0: funciona)
        self.gb_failure = 0  # O do Google Books (429: a cota sem chave acabou) e o da BrasilAPI
        self.brasilapi_failure = 0
        self.imdb = {}  # {o número do TMDB: o código do IMDb}
        owner = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                u = urlparse(self.path)
                q = {k: v[0] for k, v in parse_qs(u.query).items()}
                owner.requests.append((u.path, q, self.headers.get("Authorization")))
                if u.path.startswith("/igdb/image/upload/"):
                    datum = COVERS.get({"co1torre": "/viagem.jpg", "co2torre": "/estrelas.jpg", "co5ilha": "/farol.jpg", "co4torre": "/texto.jpg"}.get(u.path.rsplit("/", 1)[-1][:-4], ""))
                    return self.resp(200, datum, "image/jpeg") if datum else self.resp(404, b"{}")
                if u.path.startswith("/gb/books/v1/"):
                    key = self.headers.get("X-Goog-Api-Key")
                    if key and key != GB_KEY:
                        return self.resp(400, {"error": {"code": 400, "message": "API key not valid."}})
                    if owner.gb_failure and not (key and owner.gb_failure == 429):
                        return self.resp(owner.gb_failure, {"error": {"code": owner.gb_failure}})
                    if u.path == "/gb/books/v1/volumes":
                        target = q.get("q", "").lower()
                        vs = [v for v in GB_VOLUMES.values() if (target[5:] in [i["identifier"] for i in v["volumeInfo"]["industryIdentifiers"]]
                              if target.startswith("isbn:") else target in v["volumeInfo"]["title"].lower() or any(target in a.lower() for a in v["volumeInfo"]["authors"]))]
                        if q.get("langRestrict"):
                            vs = [v for v in vs if v["volumeInfo"]["language"] == q["langRestrict"]]
                        return self.resp(200, {"kind": "books#volumes", "totalItems": len(vs), **({"items": vs + (["x"] if target == "lua" else [])} if vs else {})})
                    v = GB_VOLUMES.get(u.path.rsplit("/", 1)[-1])
                    return self.resp(200, v) if v else self.resp(404, {"error": {"code": 404}})
                if u.path == "/gbimg":
                    datum = COVERS.get(GB_COVERS.get(q.get("id") or q.get("vid") or "", ""))
                    return self.resp(200, datum, "image/jpeg") if datum else self.resp(200, b"\x89PNG" + b"0" * 200, "image/png")
                if u.path.startswith("/brasilapi/api/isbn/v1/"):
                    if owner.brasilapi_failure:
                        return self.resp(owner.brasilapi_failure, {})
                    v = BRASILAPI_BOOKS.get(u.path.rsplit("/", 1)[-1])
                    return self.resp(200, v) if v else self.resp(404, {"message": "ISBN não encontrado", "type": "not_found"})
                if u.path.startswith("/olimg/b/isbn/"):
                    datum = COVERS.get(ISBN_OL_COVERS.get(u.path.rsplit("/", 1)[-1].split("-")[0], ""))
                    return self.resp(200, datum, "image/jpeg") if datum else self.resp(404, b"{}")
                if u.path.startswith("/olimg/b/id/"):
                    datum = COVERS.get(BOOK_COVERS.get(u.path.rsplit("/", 1)[-1].split("-")[0], ""))
                    return self.resp(200, datum, "image/jpeg") if datum else self.resp(404, b"{}")
                if u.path.startswith("/ol/"):
                    owner.ua_ol = self.headers.get("User-Agent")
                    if owner.ol_failure:
                        return self.resp(owner.ol_failure, {})
                    if u.path == "/ol/search.json":
                        target = q.get("q", "").lower()
                        if target.startswith("isbn:"):
                            docs = [v for v in BOOKS.values() if target[5:] in [i.lower() for i in v["isbn"]]]
                        elif target.startswith("key:"):
                            docs = [v for v in BOOKS.values() if v["key"].lower() == target[4:]]
                        else:
                            docs = [v for v in BOOKS.values() if target in v["title"].lower() or any(target in a.lower() for a in v["author_name"])
                                    or any(target in e["title"].lower() for e in (v.get("editions") or {}).get("docs", []))]
                        return self.resp(200, {"numFound": len(docs), "docs": docs + (["x", {"key": "/authors/OL1A", "title": "Não é obra"}] if target == "estranho" else [])})
                    m = re.match(r"^/ol/works/OL(\d+)W\.json$", u.path)
                    if m and int(m.group(1)) in BOOK_SYNOPSES:
                        return self.resp(200, BOOK_SYNOPSES[int(m.group(1))])
                    return self.resp(404, {})
                if u.path.startswith("/t/p/"):
                    datum = COVERS.get("/" + u.path.rsplit("/", 1)[-1])
                    return self.resp(200, datum, "image/jpeg") if datum else self.resp(404, b"{}")
                if q.get("api_key") not in (KEY, REFUSED_KEY) and self.headers.get("Authorization") != "Bearer " + TOKEN:
                    return self.resp(401, {"success": False, "status_message": "Invalid API key"})
                if u.path == "/3/authentication":
                    return self.resp(200, {"success": q.get("api_key") != REFUSED_KEY})
                if u.path.endswith("/external_ids"):
                    n = u.path.split("/")[3]
                    return self.resp(200, {"id": int(n), "imdb_id": owner.imdb.get(n), "wikidata_id": None})
                if u.path in ("/3/movie/429", "/3/movie/500"):
                    return self.resp(int(u.path[-3:]), {})
                m = u.path.split("/")
                if u.path == "/3/search/collection":
                    target = q.get("query", "").lower()
                    return self.resp(200, {"results": [c for c in COLLECTIONS.values() if target in c["name"].lower()] + ["x"]})
                if u.path.startswith("/3/collection/"):
                    n = int(u.path.rsplit("/", 1)[-1])
                    return self.resp(200, COLLECTIONS[n]) if n in COLLECTIONS else self.resp(404, {})
                item_list = re_list(u.path)
                if item_list:
                    page_no = int(q.get("page", 1))
                    return self.resp(200, {"page": page_no, "total_pages": 2, "results": item_list[(page_no - 1) * 2:page_no * 2]})
                if u.path.startswith("/3/search/"):
                    target = q.get("query", "").lower()
                    rs = []
                    if m[3] in ("multi", "movie"):
                        rs += [dict(f, media_type="movie") for f in MOVIES.values() if target in f["title"].lower() or target in f["original_title"].lower()]
                    if m[3] in ("multi", "tv"):
                        rs += [dict(s, media_type="tv") for s in SERIES.values() if target in s["name"].lower() or target in s["original_name"].lower()]
                    if target == "estranho":
                        rs += ["isto não é um título", {"id": 1, "media_type": "movie", "title": "Estranho", "poster_path": "/../x.jpg"}]
                    if m[3] == "multi" and "ana" in target:
                        rs.append({"id": 9, "media_type": "person", "name": "Ana Atriz"})
                    if m[3] != "multi":
                        for r in rs:
                            r.pop("media_type")
                    return self.resp(200, {"page": 1, "results": rs})
                if len(m) == 4 and m[2] == "movie" and int(m[3]) in MOVIES:
                    return self.resp(200, MOVIES[int(m[3])])
                if len(m) == 4 and m[2] == "tv" and int(m[3]) in SERIES:
                    return self.resp(200, SERIES[int(m[3])])
                if len(m) == 6 and m[4] == "season" and (int(m[3]), int(m[5])) in EPISODES:
                    return self.resp(200, {"episodes": [{"episode_number": i, "name": n} for i, n in enumerate(EPISODES[int(m[3]), int(m[5])], 1)]})
                return self.resp(404, {"success": False})

            def do_POST(self):
                u = urlparse(self.path)
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
                owner.requests.append((u.path, body, self.headers.get("Authorization")))
                if u.path == "/oauth2/token":
                    f = {k: v[0] for k, v in parse_qs(body).items()}
                    if f.get("client_id") == IGDB_ID and f.get("client_secret") == IGDB_SECRET and f.get("grant_type") == "client_credentials":
                        owner.n_token += 1
                        owner.tokens.add(f"tok{owner.n_token}")
                        return self.resp(200, {"access_token": f"tok{owner.n_token}", "expires_in": 5000000, "token_type": "bearer"})
                    return self.resp(403, {"status": 403, "message": "invalid client secret"})
                if self.headers.get("Client-ID") != IGDB_ID or (self.headers.get("Authorization") or "")[7:] not in owner.tokens:
                    return self.resp(401, {"message": "Authorization Failure"})
                if owner.igdb_failure:
                    return self.resp(owner.igdb_failure, [])
                route = u.path.rsplit("/", 1)[-1]
                limit = int((re.search(r"limit (\d+);", body) or [0, 10])[1])
                since = int((re.search(r"offset (\d+);", body) or [0, 0])[1])
                if route == "popularity_types":
                    return self.resp(200, POPULARITY_TYPES)
                if route == "popularity_primitives":
                    tp = int(re.search(r"popularity_type = (\d+)", body)[1])
                    return self.resp(200, [{"game_id": g, "value": 1.0 / (i + 1)} for i, g in enumerate(POPULAR.get(tp, []))][since:since + limit])
                if route == "game_time_to_beats":
                    if owner.weather_failure:
                        return self.resp(500, [])
                    ids = [int(x) for x in re.search(r"where game_id = \(([\d,]+)\)", body)[1].split(",")]
                    return self.resp(200, [dict(DURATIONS[i], id=i + 9000, game_id=i) for i in ids if i in DURATIONS][:limit])
                if route == "collections":
                    if m := re.search(r'name ~ \*"([^"]*)"\*', body):
                        return self.resp(200, [c for c in GAME_COLLECTIONS.values() if m[1].lower() in c["name"].lower()])
                    n = int(re.search(r"where id = (\d+)", body)[1])
                    return self.resp(200, [GAME_COLLECTIONS[n]] if n in GAME_COLLECTIONS else [])
                rs = list(GAMES.values())
                if m := re.search(r'search "([^"]*)"', body):
                    rs = [j for j in rs if m[1].lower() in j["name"].lower() and not j.get("fora_da_busca")]
                if m := re.search(r'where \(name ~ "([^"]*)" \| alternative_names\.name ~ "([^"]*)"\)', body):
                    rs = [j for j in rs if m[1].lower() == j["name"].lower() or m[2].lower() in [a.lower() for a in j.get("apelidos") or []]]
                if m := re.search(r'where slug = "([^"]*)"', body):
                    rs = [j for j in rs if (j.get("url") or "").endswith("/games/" + m[1])]
                if m := re.search(r"where id = \(([\d,]+)\)", body):
                    ids = {int(x) for x in m[1].split(",")}
                    rs = [j for j in rs if j["id"] in ids]
                if m := re.search(r"collections = \(([\d,]+)\)", body):
                    ns = {int(x) for x in m[1].split(",")}
                    rs = [j for j in rs if any(c["id"] in ns for c in j.get("collections") or [])]
                if "total_rating_count >" in body:
                    rs = sorted((j for j in rs if j.get("total_rating_count")), key=lambda j: -j["total_rating"])
                if "hypes > 0" in body:
                    rs = [j for j in rs if j.get("hypes")]
                if "version_parent = null" in body:
                    rs = [j for j in rs if not j.get("version_parent")]
                return self.resp(200, rs[since:since + limit] + (["x"] if "search" in body else []))

            def resp(self, st, body, kind="application/json"):
                b = body if isinstance(body, bytes) else json.dumps(body).encode()
                self.send_response(st)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


def re_list(full_path):
    """As listas prontas do TMDB de mentira: duas por página, duas páginas."""
    m = full_path.split("/")
    movies = [dict(f, media_type="movie") for f in MOVIES.values()]
    series_list = [dict(s, media_type="tv") for s in SERIES.values()]
    if len(m) == 5 and m[2] == "trending":
        return {"all": movies[:1] + series_list + movies[1:], "movie": movies, "tv": series_list}.get(m[3])
    if len(m) == 4 and m[2] == "movie" and m[3] in ("popular", "top_rated", "now_playing"):
        return movies
    if len(m) == 4 and m[2] == "tv" and m[3] in ("popular", "top_rated", "on_the_air"):
        return series_list + [{"id": "x"}]
    return None


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def delete_folder(folder, due_date=5.0):
    """Apaga a pasta e tudo o que há nela. No Windows, um arquivo que o servidor do teste acabou de fechar fica ocupado um
    instante (WinError 32) e um só de leitura não sai: tenta de novo até ela sumir, no máximo `prazo` segundos."""
    def release_access(func, full_path, _error):
        with contextlib.suppress(OSError):
            os.chmod(full_path, 0o700)
            func(full_path)
    end = time.monotonic() + due_date
    while True:
        if sys.version_info >= (3, 12):
            shutil.rmtree(folder, onexc=release_access)
        else:  # pragma: no cover (o GitHub usa o 3.12)
            shutil.rmtree(folder, onerror=release_access)
        if not os.path.exists(folder) or time.monotonic() > end:
            return
        time.sleep(0.05)


TEMP_ROOT = tempfile.mkdtemp(prefix="odisseia-testes-")
tempfile.tempdir = TEMP_ROOT
for _k in ("TMPDIR", "TEMP", "TMP"):
    os.environ[_k] = TEMP_ROOT
atexit.register(delete_folder, TEMP_ROOT)

TMDB = FakeTMDB()
FOLDER = tempfile.mkdtemp(prefix="odisseia-teste-")
os.environ.update(TABELAS_URL="http://127.0.0.1:9/tables", ODISSEIA_DEV="1", ODISSEIA_DATA=os.path.join(FOLDER, "data"), ODISSEIA_SHARE=os.path.join(FOLDER, "share", "odisseia"),
                  ODISSEIA_TMDB=f"http://127.0.0.1:{TMDB.port}/3", ODISSEIA_TMDB_IMG=f"http://127.0.0.1:{TMDB.port}/t/p",
                  ODISSEIA_URL_INTERNA="http://odisseia-teste:8099", ODISSEIA_IGDB=f"http://127.0.0.1:{TMDB.port}/v4",
                  ODISSEIA_TWITCH=f"http://127.0.0.1:{TMDB.port}/oauth2/token", ODISSEIA_IGDB_IMG=f"http://127.0.0.1:{TMDB.port}/igdb/image/upload",
                  ODISSEIA_OL=f"http://127.0.0.1:{TMDB.port}/ol", ODISSEIA_OL_IMG=f"http://127.0.0.1:{TMDB.port}/olimg", ODISSEIA_OL_INTERVALO="0",
                  ODISSEIA_GB=f"http://127.0.0.1:{TMDB.port}/gb/books/v1", ODISSEIA_GB_IMG=f"http://127.0.0.1:{TMDB.port}/gbimg",
                  ODISSEIA_BRASILAPI=f"http://127.0.0.1:{TMDB.port}/brasilapi/api", ODISSEIA_MOTN=f"http://127.0.0.1:{TMDB.port}/motn/v4",
                  ODISSEIA_CRONOLOGIA=os.path.join(FOLDER, "share", "cronologia", "integracao.json"),  # Some no limpar
                  ODISSEIA_GERENCIA=os.path.join(FOLDER, "share", "gerencia", "integracao.json"))
os.environ.pop("SUPERVISOR_TOKEN", None)
import facade  # noqa: E402
import server as S  # noqa: E402

facade.install(S, """settings shared.safe_files data.store data.progress integrations.catalogs integrations.home_assistant services.covers services.titles
services.search integrations.sensors data.backup services.watched integrations.correria_odisseia ai.tools ai.requests_odisseia services.news
services.stores services.free_games services.prices services.releases services.streaming ai.conversation services.stats services.together services.options shared.app_link shared.http_app""")
FREE_SPACE = S.free_space  # O de verdade; nos testes, o disco de quem roda não conta
S.free_space = lambda: 50_000_000_000


class Server:
    """O servidor do OdisseIA de verdade numa porta livre (uma vez para todos os testes)."""
    _srv = None

    @classmethod
    def do_upload(cls):
        if not cls._srv:
            cls._srv = ThreadingHTTPServer(("127.0.0.1", 0), S.Handler)
            threading.Thread(target=cls._srv.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{cls._srv.server_address[1]}"


TODAY = "2026-11-24T10:00:00"  # o "agora" dos testes: o próximo episódio do TMDB de mentira sai em 27/11/2026


def pin_today(teste):
    """O servidor acha que hoje é 24/11/2026 (nada depende do relógio de verdade)."""
    from unittest import mock
    p = mock.patch.object(S, "now_iso", return_value=TODAY)
    p.start()
    teste.addCleanup(p.stop)


def clear():
    """Começa sem dados (a pasta do app e a share vazias, nenhuma chave)."""
    with S.DATABASE.lock:  # um pedido da tela do teste de antes pode estar lendo
        for p in (S.DATA_DIR, os.path.dirname(S.SHARE_DIR)):
            shutil.rmtree(p, ignore_errors=True)
        os.makedirs(S.DATA_DIR, exist_ok=True)
        S.DATABASE.forget()
    # uma casa que já usava o Marcar quem vê (numa casa nova, ele começa desligado; o test_casa_nova confere)
    S.DATABASE.write("dados", {"ajustes": {"quem": True}})
    S.TMDB_STATE.update(erro="", em="")
    S.IGDB_STATE.update(erro="", em="")
    S.G._TOKENS.clear()
    TMDB.igdb_failure, TMDB.weather_failure = 0, False
    TMDB.ol_failure = 0
    TMDB.gb_failure = TMDB.brasilapi_failure = 0
    S.GB_STATE.update(erro="", em="")
    S.SEEN_BOOKS.clear()
    S.GB_PAUSE["ate"] = 0.0
    S.IMGS.clear()
    S.DETAILS.clear()
    S.CORRERIA._key = None
    S.CORRERIA.last = None
    S._people.update(v=None, t=0, falhou=0)
    S.COVER_TRIED.clear()


def dimension(pg, width, height):
    """Muda o tamanho da tela e espera ela se desenhar de novo (o render do «change» da largura vem no quadro seguinte: sem
    esperar, o teste pega as peças do desenho antigo, já fora da página, e o innerText delas vem sem os espaços)."""
    pg.set_viewport_size({"width": width, "height": height})
    pg.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")


def open_filters(pg):
    """No celular, os Filtros, o Agrupar por, o Ordenar por e o Ver como começam fechados, com o escolhido ao lado. O teste que não é disso abre o
    app com eles abertos (o que o aparelho já lembra vale mais)."""
    pg.add_init_script("""try { for (const [k, v] of [['odisseia-filtros', 'aberto'], ['odisseia-vistos-filtros', 'aberto'],
        ['odisseia-agrupar-fechado', '0'], ['odisseia-ordenar-fechado', '0'], ['odisseia-ver-fechado', '0']]) if (localStorage.getItem(k) === null) localStorage.setItem(k, v);
      } catch (e) { /* sem o armazenamento */ }""")


def ask_for(base, method, route, body=None, hdr=None):
    """(status, json ou bytes)."""
    datum = json.dumps(body).encode() if isinstance(body, (dict, list)) else body
    req = urllib.request.Request(base + route, data=datum, method=method, headers=dict({"Content-Type": "application/json"}, **(hdr or {})))
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            b, st, kind = r.read(), r.status, r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        b, st, kind = e.read(), e.code, e.headers.get("Content-Type", "")
    return st, (json.loads(b) if "json" in kind and b else b)
