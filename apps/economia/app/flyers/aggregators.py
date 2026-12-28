"""Os sites que juntam os folhetos das lojas."""
import html as html_mod
import os
import re
import threading
import time
import urllib.request
from datetime import datetime, timedelta, timezone

from data import files as data_files
from helpers import dates, text
from integrations import web
import settings

# ---------- folhetos dos sites de encartes (Kimbino, Seus Folhetos) ----------
# O folheto da semana de cada loja escolhida em Mais › Lojas é lido uma vez pela IA de fotos e guardado até vencer.
# Nas buscas seguintes os preços vêm do que foi guardado, e os itens novos da lista são casados com as ofertas
# do folheto pelo nome, sem IA.
AGREGADORES = [
    {"id": "kimbino", "nome": "Kimbino", "base": "https://www.kimbino.com.br", "loja": "/{}/",
     "variantes": ["{}", "{}-atacadista", "{}-supermercados", "supermercados-{}", "{}-supermercado"]},
    {"id": "seusfolhetos", "nome": "Seus Folhetos", "base": "https://seusfolhetos.com.br", "loja": "/{}-ofertas",
     "variantes": ["{}", "{}-atacadista", "supermercados-{}"]},
    # Portafolhetos: da mesma empresa do Kimbino, com o mesmo formato (imagens no leafletscdn)
    {"id": "portafolhetos", "tipo": "kimbino", "nome": "Portafolhetos", "base": "https://www.portafolhetos.com.br", "loja": "/{}/",
     "variantes": ["{}", "{}-atacadista", "{}-supermercados", "supermercados-{}"]},
    # Catálogos Ofertas: o robots.txt libera /lojas/ e /vista/ofertas/ (sem parâmetros) e não define sinal de IA
    {"id": "catalogosofertas", "nome": "Catálogos Ofertas", "base": "https://www.catalogosofertas.com.br", "loja": "/lojas/{}/ofertas-catalogos",
     "variantes": ["{}", "{}-atacadista", "supermercados-{}"]},
]
PERIODO_MES = re.compile(r"(\d{1,2})\s+(jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez)\w*\.?\s*(?:-|–|a|até)\s*(\d{1,2})\s+(jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez)", re.I)
PERIODO_TRACO = re.compile(r"(\d{2})-(\d{2})-(\d{4})\D{1,12}?(\d{2})-(\d{2})-(\d{4})")
CO_IMG = re.compile(r"(?:https?://[^\"'\s<>]*?)?/assets/uploads/flyers/(\d+)/([A-Za-z0-9_]+)/([a-z0-9-]+?)-(\d+)-(\d+)-([0-9a-f]+)\.(webp|jpe?g|png)", re.I)
# tamanhos que a página do folheto não mostra (ela traz só miniaturas de 260 px): o add-on testa e guarda o que existir
CO_TAMANHOS = ["1040x1080WebP", "780x810WebP", "1300x1350WebP", "1000x1000WebP", "1200x1200WebP", "1500x1500WebP", "800x800WebP",
               "normalWebP", "normal", "largeWebP", "large", "bigWebP", "big", "zoomWebP", "zoom", "original", "520x540WebP"]
CO_LARGURA_MIN = 700
CO_TAMANHO_ARQ = os.path.join(settings.DATA, "catalogos_tamanho.json")
_robots_agreg = {}


def periodo_mes(t):
    """"30 out. até 10 nov." → ("2026-10-30", "2026-11-10"). Sem o ano escrito, vale o período mais perto de hoje: em janeiro, "31 dez. até 8 jan."
    começou no ano que passou, e com o ano de hoje o folheto só valeria no fim do ano."""
    m = PERIODO_MES.search(str(t or ""))
    if not m:
        return None, None
    m1, m2, hoje, perto = dates.MESES[m.group(2).lower()[:3]], dates.MESES[m.group(4).lower()[:3]], datetime.fromisoformat(dates.hoje_br()), []
    for ano in (hoje.year - 1, hoje.year, hoje.year + 1):
        try:
            de, ate = datetime(ano, m1, int(m.group(1))), datetime(ano + (1 if m2 < m1 else 0), m2, int(m.group(3)))
        except ValueError:  # o dia que não existe naquele ano
            continue
        perto.append((max((de - hoje).days, (hoje - ate).days, 0), de.date().isoformat(), ate.date().isoformat()))
    return min(perto)[1:] if perto else (None, None)


def tamanho_imagem(d):
    """(largura, altura) pelo cabeçalho de um WebP, JPEG ou PNG."""
    try:
        if d[:4] == b"RIFF" and d[8:12] == b"WEBP":
            c = d[12:16]
            if c == b"VP8X":
                return 1 + int.from_bytes(d[24:27], "little"), 1 + int.from_bytes(d[27:30], "little")
            if c == b"VP8 ":
                return int.from_bytes(d[26:28], "little") & 0x3FFF, int.from_bytes(d[28:30], "little") & 0x3FFF
            if c == b"VP8L":
                b = int.from_bytes(d[21:25], "little")
                return (b & 0x3FFF) + 1, ((b >> 14) & 0x3FFF) + 1
        if d[:8] == b"\x89PNG\r\n\x1a\n":
            return int.from_bytes(d[16:20], "big"), int.from_bytes(d[20:24], "big")
        if d[:2] == b"\xff\xd8":
            i = 2
            while i + 9 < len(d):
                if d[i] != 0xFF:
                    i += 1
                    continue
                mk = d[i + 1]
                if 0xC0 <= mk <= 0xCF and mk not in (0xC4, 0xC8, 0xCC):
                    return int.from_bytes(d[i + 7:i + 9], "big"), int.from_bytes(d[i + 5:i + 7], "big")
                i += 2 + int.from_bytes(d[i + 2:i + 4], "big")
    except (IndexError, ValueError):
        pass
    return None


def agreg_permite(url):
    """O robots.txt do site de encartes deixa programas abrirem este endereço? (lido uma vez por dia)"""
    sp = urllib.parse.urlsplit(url)
    if settings.FOLHETOS_TESTE and url.startswith(settings.FOLHETOS_TESTE):
        base, caminho = settings.FOLHETOS_TESTE.rstrip("/") + "/" + sp.path.strip("/").split("/")[0], "/" + "/".join(sp.path.strip("/").split("/")[1:])
    else:
        base, caminho = f"{sp.scheme}://{sp.netloc}", sp.path or "/"
    g = _robots_agreg.get(base)
    if not g or g[0] < time.time() - 86400:
        motivo = "o robots.txt do site não deixa"
        try:
            txt = web.pagina_txt(base + "/robots.txt")
            regras = web.robots_regras(txt)
            # sinal de conteúdo (Cloudflare): "ai-input=no" proíbe mandar o conteúdo para uma IA, que é o que o folheto faz
            if re.search(r"(?im)^\s*content-signal\s*:.*\bai-input\s*=\s*no\b", txt):
                regras = [("disallow", "/")]
                motivo = "o site não deixa mandar o conteúdo para IA (ai-input=no)"
                settings.log(f"{base}: {motivo}")
        except urllib.error.HTTPError as e:
            regras = [] if e.code == 404 else [("disallow", "/")]
            if e.code != 404:
                motivo = f"o site recusou o acesso de programas (erro {e.code})" if e.code in (401, 403, 429) else f"o site respondeu com erro {e.code}"
        except Exception as e:  # noqa: BLE001
            regras = [("disallow", "/")]  # sem resposta: não abre
            motivo = settings.com_motivo("o site não respondeu", f"{base}: {getattr(e, 'reason', e)}")
        g = _robots_agreg[base] = (time.time(), regras, motivo)
    if web.robots_permite(g[1], caminho + (("?" + sp.query) if sp.query else "")):
        return True
    _robots_agreg["_ultimo"] = g[2] if len(g) > 2 else "o robots.txt do site não deixa"
    return False
MAX_FOLHETOS_LOJA = 2
MAX_PAGINAS = 12
DATA_BR = re.compile(r"(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?")
PERIODO = re.compile(r"(\d{1,2}/\d{1,2}(?:/\d{2,4})?)\s*(?:-|–|a|até)\s*(\d{1,2}/\d{1,2}/\d{2,4})", re.I)
KIMBI_IMG = re.compile(r"https?://[^\"'\s<>]*(?:kimbicdn|leafletscdn)\.com/[^\"'\s<>]*?/data/(\d+/\d+)/(\d+)\.(?:jpe?g|png|webp)[^\"'\s<>,]*", re.I)
SF_IMG = re.compile(r"(?:https?://[^\"'\s<>/]+)?/public/gimg/(?:\d+/)+(\d+)-(\d+)-(\d+)\.(?:jpe?g|png|webp)", re.I)
_folhetos_trava = threading.Lock()


def agreg_base(a):
    return settings.FOLHETOS_TESTE.rstrip("/") + "/" + a["id"] if settings.FOLHETOS_TESTE else a["base"]


def periodo_de(m):
    """"28/12 a 03/01/2027" → ("2026-12-28", "2027-01-03"): o ano escrito é o do fim, e o começo vem antes dele."""
    a, b = m.group(1), m.group(2)
    if a.count("/") == 2:
        return dates.data_iso(a), dates.data_iso(b)
    ano = b.split("/")[-1]
    de, ate = dates.data_iso(f"{a}/{ano}"), dates.data_iso(b)
    if de and ate and de > ate:
        de = dates.data_iso(f"{a}/{int(ate[:4]) - 1}")
    return de, ate


def folhetos_da_pagina(a, url_loja, html_txt):
    """Os folhetos listados na página da loja: [{url, id, de, ate}]."""
    caminho = urllib.parse.urlsplit(url_loja).path.rstrip("/")
    if a["id"] == "catalogosofertas":
        loja_slug = caminho.split("/lojas/", 1)[-1].split("/")[0]
        out, vistos = [], set()
        achados = list(re.finditer(r"((?:https?:)?(?:\\?/\\?/[^/\"'\s]+)?(?:\\?/[a-z0-9-]+)?\\?/vista\\?/ofertas\\?/([a-z0-9-]+)-(\d{5,}))(?![\d])", html_txt, re.I))
        for i, m in enumerate(achados):
            if loja_slug not in m.group(2) or m.group(3) in vistos:
                continue  # "encartes parecidos" de outras lojas ficam de fora
            vistos.add(m.group(3))
            fim = next((x.start() for x in achados[i + 1:] if x.group(3) != m.group(3)), min(len(html_txt), m.end() + 3000))
            de, ate = periodo_mes(text.sem_tags(html_txt[m.start():min(fim, m.end() + 3000)]))
            caminho_f = m.group(1).replace("\\/", "/")
            out.append({"url": urllib.parse.urljoin(url_loja, html_mod.unescape(caminho_f)), "id": a["id"] + ":" + m.group(3), "de": de, "ate": ate})
        return out
    if a.get("tipo", a["id"]) == "kimbino":
        padrao = re.compile(r"href=[\"']((?:https?://[^/\"']+)?" + re.escape(caminho) + r"/[a-z0-9-]+-(\d{6,})/?)[\"']", re.I)
    else:
        padrao = re.compile(r"href=[\"']((?:https?://[^/\"']+)?" + re.escape(caminho)
                            + r"/(?:folheto-(\d+)(?:-\d+)?|[a-z0-9-]*folheto[a-z0-9-]*))[\"']", re.I)
    achados = [(urllib.parse.urljoin(url_loja, html_mod.unescape(m.group(1))), m) for m in padrao.finditer(html_txt)]
    vistos, out, lido = set(), [], 0
    for i, (u, m) in enumerate(achados):
        if u in vistos:
            continue
        vistos.add(u)
        # o texto do folheto fica entre o link dele e o link do próximo folheto (ou, antes, desde o anterior). O que já
        # foi lido como texto do folheto anterior é dele: sem data própria, fica sem data (a página do folheto diz depois)
        ultimo = max(k for k, (x, _) in enumerate(achados) if x == u)
        prox = next((mm.start() for x, mm in achados[ultimo + 1:] if x != u), len(html_txt))
        ant = max([mm.end() for x, mm in achados[:i] if x != u] + [lido])
        ini = max(0, html_txt.rfind("<", 0, m.start()))
        fim = min(prox, ini + 2500)
        de, ate = None, None
        for trecho in (html_txt[ini:fim], html_txt[max(ant, ini - 1500):ini] if ant < ini else ""):
            mp = PERIODO.search(text.sem_tags(trecho))
            if mp:
                de, ate = periodo_de(mp)
                break
        if not de:
            d = re.search(r"-(\d{2})-(\d{2})-(\d{4})-\d{6,}/?$", u)
            if d:
                de = f"{d.group(3)}-{d.group(2)}-{d.group(1)}"
        lido = max(lido, fim)
        out.append({"url": u, "id": a["id"] + ":" + (m.group(2) or text.slug(urllib.parse.urlsplit(u).path, 60)), "de": de, "ate": ate})
    return out


def paginas_folheto(a, f):
    """Endereços das páginas do folheto, na ordem (e a validade, se a página do folheto disser)."""
    if f.get("paginas") is not None:
        return f["paginas"]
    if not agreg_permite(f["url"]):
        f["paginas"] = []
        return []
    try:
        html_txt = web.pagina_txt(f["url"])
    except Exception as e:  # noqa: BLE001
        settings.log(f"folheto {f['url']}: {e}")
        f["paginas"] = []
        return []
    if not f.get("ate"):
        desc = re.search(r"(?:name|property)=[\"'](?:og:)?description[\"'][^>]*content=[\"']([^\"']+)", html_txt, re.I)
        m = (PERIODO.search(html_mod.unescape(desc.group(1))) if desc else None) or PERIODO.search(text.sem_tags(html_txt)[:20000])
        if m:
            f["de"], f["ate"] = periodo_de(m)
    if not f.get("ate") and a["id"] == "catalogosofertas":
        m = PERIODO_TRACO.search(html_txt)
        if m:
            f["de"], f["ate"] = f"{m.group(3)}-{m.group(2)}-{m.group(1)}", f"{m.group(6)}-{m.group(5)}-{m.group(4)}"
        else:
            f["de"], f["ate"] = periodo_mes(text.sem_tags(html_txt)[:20000])
    paginas = {}
    if a["id"] == "catalogosofertas":
        fid = f["id"].split(":", 1)[-1]
        for m in CO_IMG.finditer(html_txt):
            n = int(m.group(4))
            # a mesma página pode vir em JPEG e em WebP: fica a WebP, que é o formato das pastas grandes
            if m.group(1) == fid and (n not in paginas or (m.group(7).lower() == "webp" and not paginas[n].lower().endswith(".webp"))):
                paginas[n] = urllib.parse.urljoin(f["url"], m.group(0))
        grandes = paginas_grandes([paginas[k] for k in sorted(paginas)][:MAX_PAGINAS])
        f["pequeno"] = bool(paginas) and not grandes
        f["paginas"] = grandes
        return grandes
    if a.get("tipo", a["id"]) == "kimbino":
        achados = [(m.group(1), int(m.group(2)), m.group(0).replace("&amp;", "&").rstrip(",")) for m in KIMBI_IMG.finditer(html_txt)]
        # o folheto é a pasta que mais aparece (as outras são capas de folhetos sugeridos)
        conta = {}
        for pasta, _, _ in achados:
            conta[pasta] = conta.get(pasta, 0) + 1
        if conta:
            pasta = max(conta, key=conta.get)
            for p_, n, u in achados:
                if p_ != pasta:
                    continue
                atual = paginas.get(n)
                if atual is None or ("/0x0/" in u and "/0x0/" not in atual):
                    paginas[n] = u
    else:
        achados = [(int(m.group(1)), int(m.group(2)), int(m.group(3)), urllib.parse.urljoin(f["url"], m.group(0))) for m in SF_IMG.finditer(html_txt)]
        # as páginas usam o mesmo tamanho, comprido; capas de outros folhetos e a imagem de compartilhar usam outros
        conta = {}
        for _, w, h, _ in achados:
            if h >= 2000:
                conta[(w, h)] = conta.get((w, h), 0) + 1
        if conta:
            tam = max(conta, key=lambda k: (conta[k], k[0]))
            for i, w, h, u in achados:
                if (w, h) == tam:
                    paginas.setdefault(i, u)
    f["paginas"] = [paginas[k] for k in sorted(paginas)][:MAX_PAGINAS]
    if f["paginas"] and not agreg_permite(f["paginas"][0]):  # o servidor de imagens também precisa deixar
        f["paginas"] = []
    return f["paginas"]


def paginas_grandes(miniaturas):
    """Troca a pasta de tamanho das miniaturas pela maior que o servidor de imagens tiver (o tamanho achado fica guardado)."""
    if not miniaturas:
        return []
    g = data_files.ler_json(CO_TAMANHO_ARQ, {}) or {}
    mes = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat(timespec="seconds")
    semana = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat(timespec="seconds")
    troca = lambda u, t: re.sub(r"(/assets/uploads/flyers/\d+/)[A-Za-z0-9_]+/", r"\g<1>" + t + "/", u)  # noqa: E731
    if g.get("pasta") and g.get("em", "") >= mes:
        return [troca(u, g["pasta"]) for u in miniaturas]
    if g.get("nenhum") and g.get("em", "") >= semana:
        return []
    melhor = None
    for t in CO_TAMANHOS:
        u = troca(miniaturas[0], t)
        if not agreg_permite(u):
            continue
        try:
            dado, _ = web.baixar(u, 6_000_000, timeout=15)
        except Exception:  # noqa: BLE001
            continue
        wh = tamanho_imagem(dado)
        if wh and wh[0] >= CO_LARGURA_MIN and (not melhor or wh[0] > melhor[1]):
            melhor = (t, wh[0])
            if wh[0] >= 1000:
                break
    data_files.gravar_json(CO_TAMANHO_ARQ, {"pasta": melhor[0], "largura": melhor[1], "em": dates.agora()} if melhor else {"nenhum": True, "em": dates.agora()})
    settings.log("Catálogos Ofertas: " + (f"páginas em {melhor[0]} ({melhor[1]} px)" if melhor else "só miniaturas, pequenas demais para ler"))
    return [troca(u, melhor[0]) for u in miniaturas] if melhor else []
