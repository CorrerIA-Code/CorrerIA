"""As versões das APIs de fora: compara as da tabela api-versions com as que o Google, a Microsoft e o Spotify publicam. Abre uma issue por versão nova e por versão nossa com o fim
marcado. Nada é trocado sozinho: a versão nova pode responder de outro jeito, e uma pessoa testa antes. A Meta não deixa um robô ler a página dela: vai no BY_HAND."""
import json
import re

import fetch

TABLE, NAME = "api-versions", "Versões das APIs"
DIRECTORY = "https://www.googleapis.com/discovery/v1/apis?name={}"  # o catálogo do próprio Google: as versões no ar de cada API
# o Gemini Notebook, o Gemini e as Rotas não estão no catálogo, mas a descrição ou o manual de cada versão diz se ela existe
NOTEBOOK = "https://notebook.googleapis.com/$discovery/rest?version={}"
GEMINI = "https://generativelanguage.googleapis.com/$discovery/rest?version={}"
ROUTES = "https://developers.google.com/maps/documentation/routes/reference/rest/{}/TopLevel/computeRoutes?hl=en"
MICROSOFT = "https://learn.microsoft.com/en-us/graph/versioning-and-support"
SPOTIFY = "https://developer.spotify.com/reference/web-api/open-api-schema.yaml"
DOCS = "https://developers.google.com/{}?hl=en"  # em português, a frase do fim seria outra
# {serviço: (o nome no catálogo, o nome nas páginas, onde o Google conta o que mudou)}
GOOGLE = {"google_calendar": ("calendar", "Calendar", DOCS.format("workspace/calendar/release-notes")), "google_tasks": ("tasks", "Tasks", DOCS.format("workspace/tasks/reference/rest")),
          "google_drive": ("drive", "Drive", DOCS.format("workspace/drive/release-notes")), "google_sheets": ("sheets", "Sheets", DOCS.format("workspace/sheets/release-notes")),
          "gmail": ("gmail", "Gmail", DOCS.format("workspace/gmail/release-notes")), "youtube": ("youtube", "YouTube Data", DOCS.format("youtube/v3/revision_history")),
          "safe_browsing": ("safebrowsing", "Safe Browsing", DOCS.format("safe-browsing/reference")),
          "google_places": ("places", "Places", DOCS.format("maps/documentation/places/web-service/release-notes")), "google_books": ("books", "Books", DOCS.format("books/docs/v1/reference")),
          "vision": ("vision", "Vision", "https://docs.cloud.google.com/vision/docs/release-notes?hl=en")}
NAMES = {"google_calendar": "Google Agenda", "google_tasks": "Google Tasks", "google_drive": "Google Drive", "google_sheets": "Google Planilhas", "gmail": "Gmail", "youtube": "YouTube",
         "safe_browsing": "Google Safe Browsing", "gemini_notebook": "Gemini Notebook", "microsoft_graph": "Microsoft Graph", "spotify": "Spotify",
         "google_places": "Google Places", "google_books": "Google Books", "vision": "Google Cloud Vision", "gemini": "Gemini", "google_routes": "Google Routes"}
STABLE = re.compile(r"v(\d{1,3}(?:\.\d{1,2})?)")
TEST = re.compile(r"v(\d{1,3})beta\d{0,2}")  # só o Gemini: o que os módulos usam só existe na de teste
ENDING = r"(?:deprecated|turned down|shut ?down|shut off|sunset|discontinued|retired|removed)"
WHAT_TO_DO = ("**O que fazer:** leia o que muda e teste com o módulo ligado ao serviço. Se a resposta tem a mesma forma, troque só o número em `tables/api-versions.json` e ponha o dia de hoje em "
              "`updated`: as casas recebem em até um dia. Se mudou de forma, o código muda primeiro. ")


def number(version):
    m = STABLE.fullmatch(str(version))
    return tuple(int(n) for n in m[1].split(".")) if m else ()


def rank(version):
    """A ordem entre a nossa e a que saiu: o número e, no mesmo número, a de teste antes da estável."""
    m = TEST.fullmatch(str(version))
    return ((int(m[1]),), 0) if m else (number(version), 1)


def says_the_end(text, name, version):
    """A frase da página que marca o fim da versão: «Sheets API v3 is turned down», «Safe Browsing APIs (v4) are deprecated». Só com o nome da API colado na versão: o fim de um
    campo, ou de outra API do mesmo produto, não conta."""
    m = re.search(rf"[^.]{{0,60}}\b{re.escape(name)} APIs? \(?{re.escape(version)}\)?(?![\w.]*\d)[^.]{{0,80}}?\b{ENDING}\b[^.]{{0,120}}", text, re.I)
    return m[0].strip() if m else ""


def of_google(service, ours, get):
    api, name, notes = GOOGLE[service]
    try:
        versions = [str(x["version"]) for x in json.loads(get(DIRECTORY.format(api)))["items"] if number(x["version"])]
    except (ValueError, LookupError, TypeError) as e:
        raise fetch.WrongPage(f"o catálogo do Google não diz mais as versões do {NAMES[service]}") from e
    return max(versions, key=number), "o catálogo do Google não tem mais esta versão" if ours not in versions else says_the_end(fetch.plain(get(notes)), name, ours), notes


def exists(place, version, get):
    try:
        page = get(place.format(version))
        return place == ROUTES or page.lstrip().startswith("{")
    except fetch.FetchError as e:
        if "404" in str(e):
            return False
        raise


def of_notebook(_service, ours, get):
    return described(NOTEBOOK, ours, (f"v{number(ours)[0] + 1}",), get)


def of_gemini(_service, ours, get):
    following = f"v{rank(ours)[0][0] + 1}"
    return described(GEMINI, ours, (following, f"{following}beta"), get)


def of_routes(_service, ours, get):
    return described(ROUTES, ours, (f"v{number(ours)[0] + 1}",), get)


def described(place, ours, following, get):
    """O que o Google só diz por versão: a primeira das seguintes que já existe, e se a nossa continua lá."""
    return next((v for v in following if exists(place, v, get)), ours), "" if exists(place, ours, get) else "o Google não descreve mais esta versão", place.format(ours)


def of_microsoft(_service, _ours, get):
    m = re.search(r"current version of Microsoft Graph is (v\d+\.\d+)", fetch.plain(get(MICROSOFT)))
    if not m:
        raise fetch.WrongPage("a página da Microsoft não diz mais qual é a versão de hoje")
    return m[1], "", MICROSOFT


def of_spotify(_service, _ours, get):
    found = re.findall(r"(?m)^\s*-?\s*url:\s*['\"]?https://api\.spotify\.com/(v\d+)\b", get(SPOTIFY))
    if not found:
        raise fetch.WrongPage("o arquivo do Spotify não diz mais o endereço da API")
    return max(found, key=number), "", SPOTIFY


READ = {**dict.fromkeys(GOOGLE, of_google), "gemini_notebook": of_notebook, "gemini": of_gemini, "google_routes": of_routes, "microsoft_graph": of_microsoft, "spotify": of_spotify}


def review(data, get=fetch.page):
    """(as issues, o que foi lido, o que não respondeu). data: a tabela. Uma issue por versão nova e uma por fim marcado: fechada, não volta."""
    issues, read, silent = [], [], []
    for service, of in READ.items():
        ours, name = data[service], NAMES[service]
        try:
            newest, end, where = of(service, ours, get)
        except fetch.WrongPage as e:
            issues.append({"mark": f"api-versions page {service}", "title": f"{NAME}: não entendi a página do {name}",
                           "body": f"{e}.\n\n**O que fazer:** abra a página que o `robot/api_versions.py` lê e ensine a nova forma a ele."})
            continue
        except fetch.FetchError as e:
            silent.append(f"{name} ({e})")
            continue
        read.append(f"{name} {ours}" + (f", e já há a {newest}" if rank(newest) > rank(ours) else ""))
        if rank(newest) > rank(ours):
            issues.append({"mark": f"api-versions new {service} {newest}", "title": f"{name}: saiu a versão {newest} da API",
                           "body": f"**Onde:** {where}\n\nOs módulos usam a {ours} (`{service}` em `tables/api-versions.json`).\n\n{WHAT_TO_DO}Se for esperar, feche esta issue: esta versão não avisa de novo."})
        if end:
            issues.append({"mark": f"api-versions end {service} {ours}", "title": f"{name}: a versão {ours} da API vai sair do ar",
                           "body": f"**Onde:** {where}\n\n```\n{end.replace('```', '')}\n```\n\nOs módulos usam a {ours} (`{service}` em `tables/api-versions.json`).\n\n{WHAT_TO_DO}"})
    return issues, read, silent
