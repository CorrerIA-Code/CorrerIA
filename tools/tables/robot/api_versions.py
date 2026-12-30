"""As versões das APIs de fora: compara as da tabela api-versions com as que o Google, a Microsoft e o Spotify publicam. Abre uma issue por versão nova e por versão nossa com o fim
marcado. Nada é trocado sozinho: a versão nova pode responder de outro jeito, e uma pessoa testa antes. A Meta não deixa um robô ler a página dela: vai no BY_HAND."""
import json
import re

import fetch

TABLE, NAME = "api-versions", "Versões das APIs"
DIRECTORY = "https://www.googleapis.com/discovery/v1/apis?name={}"  # o catálogo do próprio Google: as versões no ar de cada API
NOTEBOOK = "https://notebook.googleapis.com/$discovery/rest?version={}"  # o Gemini Notebook não está no catálogo, mas diz se uma versão existe
MICROSOFT = "https://learn.microsoft.com/en-us/graph/versioning-and-support"
SPOTIFY = "https://developer.spotify.com/reference/web-api/open-api-schema.yaml"
DOCS = "https://developers.google.com/{}?hl=en"  # em português, a frase do fim seria outra
# {serviço: (o nome no catálogo, o nome nas páginas, onde o Google conta o que mudou)}
GOOGLE = {"google_calendar": ("calendar", "Calendar", DOCS.format("workspace/calendar/release-notes")), "google_tasks": ("tasks", "Tasks", DOCS.format("workspace/tasks/reference/rest")),
          "google_drive": ("drive", "Drive", DOCS.format("workspace/drive/release-notes")), "google_sheets": ("sheets", "Sheets", DOCS.format("workspace/sheets/release-notes")),
          "gmail": ("gmail", "Gmail", DOCS.format("workspace/gmail/release-notes")), "youtube": ("youtube", "YouTube Data", DOCS.format("youtube/v3/revision_history")),
          "safe_browsing": ("safebrowsing", "Safe Browsing", DOCS.format("safe-browsing/reference"))}
NAMES = {"google_calendar": "Google Agenda", "google_tasks": "Google Tasks", "google_drive": "Google Drive", "google_sheets": "Google Planilhas", "gmail": "Gmail", "youtube": "YouTube",
         "safe_browsing": "Google Safe Browsing", "gemini_notebook": "Gemini Notebook", "microsoft_graph": "Microsoft Graph", "spotify": "Spotify"}
STABLE = re.compile(r"v(\d{1,3}(?:\.\d{1,2})?)")
ENDING = r"(?:deprecated|turned down|shut ?down|shut off|sunset|discontinued|retired|removed)"
WHAT_TO_DO = ("**O que fazer:** leia o que muda e teste com o módulo ligado ao serviço. Se a resposta tem a mesma forma, troque só o número em `tables/api-versions.json` e ponha o dia de hoje em "
              "`updated`: as casas recebem em até um dia. Se mudou de forma, o código muda primeiro. ")


def number(version):
    m = STABLE.fullmatch(str(version))
    return tuple(int(n) for n in m[1].split(".")) if m else ()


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


def exists(version, get):
    try:
        return get(NOTEBOOK.format(version)).lstrip().startswith("{")
    except fetch.FetchError as e:
        if "404" in str(e):
            return False
        raise


def of_notebook(_service, ours, get):
    following = f"v{number(ours)[0] + 1}"
    return following if exists(following, get) else ours, "" if exists(ours, get) else "o Google não descreve mais esta versão", NOTEBOOK.format(ours)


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


READ = {**dict.fromkeys(GOOGLE, of_google), "gemini_notebook": of_notebook, "microsoft_graph": of_microsoft, "spotify": of_spotify}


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
        read.append(f"{name} {ours}" + (f", e já há a {newest}" if number(newest) > number(ours) else ""))
        if number(newest) > number(ours):
            issues.append({"mark": f"api-versions new {service} {newest}", "title": f"{name}: saiu a versão {newest} da API",
                           "body": f"**Onde:** {where}\n\nOs módulos usam a {ours} (`{service}` em `tables/api-versions.json`).\n\n{WHAT_TO_DO}Se for esperar, feche esta issue: esta versão não avisa de novo."})
        if end:
            issues.append({"mark": f"api-versions end {service} {ours}", "title": f"{name}: a versão {ours} da API vai sair do ar",
                           "body": f"**Onde:** {where}\n\n```\n{end.replace('```', '')}\n```\n\nOs módulos usam a {ours} (`{service}` em `tables/api-versions.json`).\n\n{WHAT_TO_DO}"})
    return issues, read, silent
