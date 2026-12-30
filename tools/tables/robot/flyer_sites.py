"""Os sites que juntam os folhetos das lojas (flyer-sites.json): toda semana, o robô abre em cada um a página de uma loja de exemplo e a de um folheto dela, com calma e só se o
robots.txt deixa, como o EconomIA faz na casa. Diz quando um site fechou a porta, mudou de forma ou passou as imagens para outro endereço. Não troca nada sozinho."""
import http.client
import re
import urllib.parse

import fetch
import links

TABLE = "flyer-sites"
PAGE_BYTES = 3 * 1024 * 1024
FLYER = {"kimbino": r"{path}[a-z0-9-]+-\d{{6,}}/?", "seusfolhetos": r"{path}/[a-z0-9-]*folheto[a-z0-9-]*", "catalogosofertas": r"/vista/ofertas/[a-z0-9-]*{store}[a-z0-9-]*-\d{{5,}}"}
AI_REFUSED = re.compile(r"(?im)^\s*content-signal\s*:[^\n]*\bai-input\s*=\s*no\b")


class Closed(Exception):
    """O site não serve mais como está na tabela: o porquê, para a issue."""


def open_page(url, visitor):
    """O texto de uma página, com o mesmo cuidado do links.py. OSError: não respondeu."""
    for _ in range(links.HOPS):
        parts = urllib.parse.urlsplit(url)
        root = f"{parts.scheme}://{parts.netloc}"
        code, _, body = visitor.request(f"{root}/robots.txt", links.ROBOTS_BYTES)
        if code == 200 and AI_REFUSED.search(body.decode("utf-8", "replace")):
            raise Closed(f"o robots.txt de {parts.netloc} diz que o conteúdo não pode ir para uma IA (ai-input=no)")
        if 200 < code < 300 or code >= 500 or code == 429:  # às vezes ele só recusa o computador do GitHub: numa casa, abre
            raise OSError(f"o robots.txt respondeu {code}")
        if not visitor.may_open(url):
            raise Closed(f"o robots.txt de {parts.netloc} não deixa um programa abrir {parts.path}")
        code, moved, body = visitor.request(url, PAGE_BYTES)
        if moved:
            url = urllib.parse.urljoin(url, moved)
            continue
        if 200 < code < 300 or code >= 500 or code == 429:
            raise OSError(f"respondeu {code}")
        if code != 200 or len(body) < 2048:
            raise Closed(f"{url} respondeu {code}, com {len(body)} letras" + (": é a verificação de robô, ou a página saiu" if code != 404 else ""))
        return url, body.decode("utf-8", "replace")
    raise Closed(f"{url} manda de uma página para outra sem parar")


def check(site, visitor):
    """O endereço do folheto que abriu, ou None: um leitor que este robô não conhece. Closed: o que mudou."""
    if site["leitor"] not in FLYER:
        return None
    asked = site["site"] + site["loja"].format(site["exemplo"])
    page, text = open_page(asked, visitor)
    if urllib.parse.urlsplit(page).path.rstrip("/") != urllib.parse.urlsplit(asked).path.rstrip("/"):
        raise Closed(f"a página da loja de exemplo manda para {page}")
    path = urllib.parse.urlsplit(asked).path
    found = re.search(r"(?:https?://[^\"'\s<>/]+)?" + FLYER[site["leitor"]].format(path=re.escape(path), store=re.escape(site["exemplo"])), text)
    if not found:
        raise Closed(f"a página da loja de exemplo abriu, mas o módulo não acha folheto nela: {asked}")
    flyer, text = open_page(urllib.parse.urljoin(page, found[0]), visitor)
    hosts = {(h or urllib.parse.urlsplit(flyer).hostname).lower() for h in re.findall(rf"(?:https?://([a-z0-9.-]+)[^\"'\s<>]*?)?{re.escape(site['pasta'])}\d", text)}
    if not hosts:
        raise Closed(f"o folheto abriu, mas nenhuma imagem está em {site['pasta']}: {flyer}")
    if not any(f".{h}".endswith(f".{domain}") for h in hosts for domain in site["imagens"]):
        raise Closed(f"as imagens do folheto agora vêm de {', '.join(sorted(hosts))[:200]}, e a tabela diz {', '.join(site['imagens'])}")
    return flyer


def review(table, today, visitor=None):
    """(as issues, o resumo, o que não respondeu)."""
    visitor, issues, silent, good = visitor or links.Visitor(), [], [], []
    for site in table["data"]["sites"]:
        try:
            if check(site, visitor):
                good.append(site["nome"])
        except Closed as e:
            issues.append({"mark": f"flyers {site['id']} {today[:7]}", "title": f"Folhetos: o {site['nome']} mudou",
                           "body": f"**Onde:** {site['site']}\n\n{e}.\n\n**O que continua valendo:** as casas seguem procurando nos outros sites, e quem quiser põe a página do encarte da loja em **Adicionar site**.\n\n"
                                   f"**O que fazer:** abra a página no navegador. Mudou só um endereço? Corrija a `tables/{TABLE}.json` e ponha o dia de hoje em `updated`. Mudou de forma? O `flyers/aggregators.py` do EconomIA precisa aprender a nova. "
                                   "Passou a proibir? Tire o site da tabela."})
        except (OSError, http.client.HTTPException, ValueError) as e:
            silent.append(f"{site['nome']} ({str(e)[:60] or type(e).__name__})")
    if silent and not good and not issues:
        raise fetch.FetchError(f"nenhum respondeu: {', '.join(silent)}")
    return issues, f"abriram {', '.join(good) or 'nenhum'}" + (f"; sem resposta {', '.join(silent)}" if silent else "")
