"""Os sites que juntam os folhetos das lojas."""
import contextlib
import html as html_mod
import os
import re
import threading
import time
import urllib.request
from datetime import datetime, timedelta, timezone

from data import files as data_files
from flyers.flyer_sites import image_pattern, is_image_host, same_site
from helpers import dates, text_economia as text
from integrations import web
from search import answers
import settings
from shared import robots

# Os folhetos dos sites de encartes, que vêm da tabela (flyer_sites.py). O da semana de cada loja escolhida é lido uma vez pela IA de fotos e guardado
# até vencer. Nas buscas seguintes os preços vêm do guardado, e os itens novos da lista são casados com as ofertas dele pelo nome, sem IA.
MONTH_DATE_RANGE = re.compile(r"(\d{1,2})\s+(jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez)\w*\.?\s*(?:-|–|a|até)\s*(\d{1,2})\s+(jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez)", re.I)
DATE_RANGE_DASH = re.compile(r"(\d{2})-(\d{2})-(\d{4})\D{1,12}?(\d{2})-(\d{2})-(\d{4})")
CO_WIDTH_MIN = 700
CO_FILE_SIZE = os.path.join(settings.DATA, "catalogos_tamanho.json")
_robots_agreg = {}
SILENT_FOR, GIVES_UP = 300, 2  # o site que não respondeu por duas lojas seguidas espera cinco minutos: cada tentativa são 20 s de busca parada
_silent, _heard = {}, set()  # site -> (quantas lojas seguidas, quando); os que responderam nesta busca


def forget_silence():
    """Uma busca nova pergunta de novo a todos."""
    _silent.clear()
    _heard.clear()
    for base in [b for b, g in _robots_agreg.items() if isinstance(g, tuple) and answers.is_silence(g[2])]:
        del _robots_agreg[base]


def count_reply(a, replied):
    if replied:
        _silent.pop(a["id"], None)
        _heard.add(a["id"])
    else:
        _silent[a["id"]] = (_silent.get(a["id"], (0, 0))[0] + 1, time.time())


def is_silent(a):
    times, when = _silent.get(a["id"], (0, 0))
    return times >= GIVES_UP and when > time.time() - SILENT_FOR


def never_replied(a):
    """Perguntado nesta busca, e sem nenhuma resposta."""
    return a["id"] in _silent and a["id"] not in _heard


def month_date_range(t):
    """"30 out. até 10 nov." → ("2026-10-30", "2026-11-10"). Sem o ano escrito, vale o período mais perto de hoje: em janeiro, "31 dez. até 8 jan."
    começou no ano que passou, e com o ano de hoje o folheto só valeria no fim do ano."""
    m = MONTH_DATE_RANGE.search(str(t or ""))
    if not m:
        return None, None
    m1, m2, today, near = dates.MONTHS[m.group(2).lower()[:3]], dates.MONTHS[m.group(4).lower()[:3]], datetime.fromisoformat(dates.today_br()), []
    for year in (today.year - 1, today.year, today.year + 1):
        try:
            src, until = datetime(year, m1, int(m.group(1))), datetime(year + (1 if m2 < m1 else 0), m2, int(m.group(3)))
        except ValueError:  # o dia que não existe naquele ano
            continue
        near.append((max((src - today).days, (today - until).days, 0), src.date().isoformat(), until.date().isoformat()))
    return min(near)[1:] if near else (None, None)


def image_size(d):
    """(largura, altura) pelo cabeçalho de um WebP, JPEG ou PNG."""
    with contextlib.suppress(IndexError, ValueError):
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
    return None


def aggreg_allows(url):
    """O robots.txt do site de encartes deixa programas abrirem este endereço? (lido uma vez por dia; o que não respondeu, de novo daqui a pouco)"""
    sp = urllib.parse.urlsplit(url)
    if settings.TEST_FLYERS and url.startswith(settings.TEST_FLYERS):
        base, full_path = settings.TEST_FLYERS.rstrip("/") + "/" + sp.path.strip("/").split("/")[0], "/" + "/".join(sp.path.strip("/").split("/")[1:])
    else:
        base, full_path = f"{sp.scheme}://{sp.netloc}", sp.path or "/"
    g = _robots_agreg.get(base)
    if not g or g[0] < time.time() - (SILENT_FOR if answers.is_silence(g[2]) else 86400):
        reason = "o site não deixa o EconomIA ler os preços"
        try:
            txt = web.page_txt(base + "/robots.txt")
            rule_list = robots.parse_rules(txt)
            # sinal de conteúdo (Cloudflare): "ai-input=no" proíbe mandar o conteúdo para uma IA, que é o que o folheto faz
            if robots.refuses_ai(txt):
                rule_list = [("disallow", "/")]
                reason = "o site não deixa mandar o conteúdo para IA (ai-input=no)"
                settings.log(f"{base}: {reason}")
        except urllib.error.HTTPError as e:
            rule_list = [] if e.code == 404 else [("disallow", "/")]
            if e.code != 404:
                reason = f"o site recusou o acesso de programas (erro {e.code})" if e.code in (401, 403, 429) else f"o site respondeu com erro {e.code}"
        except Exception as e:  # noqa: BLE001
            rule_list = [("disallow", "/")]  # sem resposta: não abre
            reason = settings.with_reason(answers.SITE_SILENT, f"{base}: {getattr(e, 'reason', e)}")
        g = _robots_agreg[base] = (time.time(), rule_list, reason)
    if robots.is_allowed(g[1], full_path + (("?" + sp.query) if sp.query else "")):
        return True
    _robots_agreg["_ultimo"] = g[2]
    return False
MAX_STORE_FLYERS = 2
BR_DATE = re.compile(r"(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?")
DATE_RANGE = re.compile(r"(\d{1,2}/\d{1,2}(?:/\d{2,4})?)\s*(?:-|–|a|até)\s*(\d{1,2}/\d{1,2}/\d{2,4})", re.I)
flyers_lock = threading.Lock()


def aggreg_base(a):
    return settings.TEST_FLYERS.rstrip("/") + "/" + a["id"] if settings.TEST_FLYERS else a["base"]


def date_range_of(m):
    """"28/12 a 03/01/2027" → ("2026-12-28", "2027-01-03"): o ano escrito é o do fim, e o começo vem antes dele."""
    a, b = m.group(1), m.group(2)
    if a.count("/") == 2:
        return dates.iso_date(a), dates.iso_date(b)
    year = b.split("/")[-1]
    src, until = dates.iso_date(f"{a}/{year}"), dates.iso_date(b)
    if src and until and src > until:
        src = dates.iso_date(f"{a}/{int(until[:4]) - 1}")
    return src, until


def page_flyers(a, store_url, html_txt):
    """Os folhetos listados na página da loja: [{url, id, de, ate}]."""
    full_path = urllib.parse.urlsplit(store_url).path.rstrip("/")
    if a["leitor"] == "catalogosofertas":
        store_slug = full_path.split("/lojas/", 1)[-1].split("/")[0]
        out, seen_items = [], set()
        findings = list(re.finditer(r"((?:https?:)?(?:\\?/\\?/[^/\"'\s]+)?(?:\\?/[a-z0-9-]+)?\\?/vista\\?/ofertas\\?/([a-z0-9-]+)-(\d{5,}))(?![\d])", html_txt, re.I))
        for i, m in enumerate(findings):
            if store_slug not in m.group(2) or m.group(3) in seen_items:
                continue  # "encartes parecidos" de outras lojas ficam de fora
            seen_items.add(m.group(3))
            end = next((x.start() for x in findings[i + 1:] if x.group(3) != m.group(3)), min(len(html_txt), m.end() + 3000))
            src, until = month_date_range(text.strip_tags(html_txt[m.start():min(end, m.end() + 3000)]))
            path_f = m.group(1).replace("\\/", "/")
            url = urllib.parse.urljoin(store_url, html_mod.unescape(path_f))
            if same_site(url, store_url):
                out.append({"url": url, "id": a["id"] + ":" + m.group(3), "de": src, "ate": until})
        return out
    if a["leitor"] == "kimbino":
        default_value = re.compile(r"href=[\"']((?:https?://[^/\"']+)?" + re.escape(full_path) + r"/[a-z0-9-]+-(\d{6,})/?)[\"']", re.I)
    else:
        default_value = re.compile(r"href=[\"']((?:https?://[^/\"']+)?" + re.escape(full_path)
                            + r"/(?:folheto-(\d+)(?:-\d+)?|[a-z0-9-]*folheto[a-z0-9-]*))[\"']", re.I)
    findings = [(urllib.parse.urljoin(store_url, html_mod.unescape(m.group(1))), m) for m in default_value.finditer(html_txt)]
    seen_items, out, read_data = set(), [], 0
    for i, (u, m) in enumerate(findings):
        if u in seen_items or not same_site(u, store_url):
            continue
        seen_items.add(u)
        # O texto do folheto fica entre o link dele e o do próximo (ou, antes, desde o anterior). O que já foi lido como texto do anterior é
        # dele: sem data própria, fica sem data (a página do folheto diz depois)
        last = max(k for k, (x, _) in enumerate(findings) if x == u)
        nxt = next((mm.start() for x, mm in findings[last + 1:] if x != u), len(html_txt))
        ant = max([mm.end() for x, mm in findings[:i] if x != u] + [read_data])
        ini = max(0, html_txt.rfind("<", 0, m.start()))
        end = min(nxt, ini + 2500)
        src, until = None, None
        for excerpt in (html_txt[ini:end], html_txt[max(ant, ini - 1500):ini] if ant < ini else ""):
            mp = DATE_RANGE.search(text.strip_tags(excerpt))
            if mp:
                src, until = date_range_of(mp)
                break
        if not src:
            d = re.search(r"-(\d{2})-(\d{2})-(\d{4})-\d{6,}/?$", u)
            if d:
                src = f"{d.group(3)}-{d.group(2)}-{d.group(1)}"
        read_data = max(read_data, end)
        out.append({"url": u, "id": a["id"] + ":" + (m.group(2) or text.slug(urllib.parse.urlsplit(u).path, 60)), "de": src, "ate": until})
    return out


def flyer_pages(a, f):
    """Endereços das páginas do folheto, na ordem (e a validade, se a página do folheto disser). `mudo`: o site não respondeu."""
    if f.get("paginas") is not None:
        return f["paginas"]
    if not aggreg_allows(f["url"]):
        f["paginas"], f["mudo"] = [], answers.is_silence(_robots_agreg["_ultimo"])
        return []
    try:
        html_txt = web.page_txt(f["url"])
    except Exception as e:  # noqa: BLE001
        settings.log(f"folheto {f['url']}: {e}")
        f["paginas"], f["mudo"] = [], answers.fell(e)
        return []
    if not f.get("ate"):
        desc = re.search(r"(?:name|property)=[\"'](?:og:)?description[\"'][^>]*content=[\"']([^\"']+)", html_txt, re.I)
        m = (DATE_RANGE.search(html_mod.unescape(desc.group(1))) if desc else None) or DATE_RANGE.search(text.strip_tags(html_txt)[:20000])
        if m:
            f["de"], f["ate"] = date_range_of(m)
    if not f.get("ate") and a["leitor"] == "catalogosofertas":
        m = DATE_RANGE_DASH.search(html_txt)
        if m:
            f["de"], f["ate"] = f"{m.group(3)}-{m.group(2)}-{m.group(1)}", f"{m.group(6)}-{m.group(5)}-{m.group(4)}"
        else:
            f["de"], f["ate"] = month_date_range(text.strip_tags(html_txt)[:20000])
    pages = {}
    if a["leitor"] == "catalogosofertas":
        fid = f["id"].split(":", 1)[-1]
        for m in image_pattern(a).finditer(html_txt):
            n = int(m.group(4))
            # a mesma página pode vir em JPEG e em WebP: fica a WebP, que é o formato das pastas grandes
            if m.group(1) == fid and (n not in pages or (m.group(7).lower() == "webp" and not pages[n].lower().endswith(".webp"))):
                pages[n] = urllib.parse.urljoin(f["url"], m.group(0))
        big = large_pages(a, [pages[k] for k in sorted(pages)])
        f["mudo"] = big is None
        big = big or []
        f["pequeno"] = bool(pages) and not big and not f["mudo"]
        f["paginas"] = big
        return big
    if a["leitor"] == "kimbino":
        findings = [(m.group(1), int(m.group(2)), m.group(0).replace("&amp;", "&").rstrip(",")) for m in image_pattern(a).finditer(html_txt)]
        # o folheto é a pasta que mais aparece (as outras são capas de folhetos sugeridos)
        account = {}
        for folder, _, _ in findings:
            account[folder] = account.get(folder, 0) + 1
        if account:
            folder = max(account, key=account.get)
            for p_, n, u in findings:
                if p_ != folder:
                    continue
                current = pages.get(n)
                if current is None or ("/0x0/" in u and "/0x0/" not in current):
                    pages[n] = u
    else:
        findings = [(int(m.group(1)), int(m.group(2)), int(m.group(3)), urllib.parse.urljoin(f["url"], m.group(0))) for m in image_pattern(a).finditer(html_txt)]
        # as páginas usam o mesmo tamanho, comprido; capas de outros folhetos e a imagem de compartilhar usam outros
        account = {}
        for _, w, h, _ in findings:
            if h >= 2000:
                account[(w, h)] = account.get((w, h), 0) + 1
        if account:
            size = max(account, key=lambda k: (account[k], k[0]))
            for i, w, h, u in findings:
                if (w, h) == size:
                    pages.setdefault(i, u)
    f["paginas"] = [pages[k] for k in sorted(pages)]
    if not settings.TEST_FLYERS:
        f["paginas"] = [u for u in f["paginas"] if is_image_host(u, a)]
    if f["paginas"] and not aggreg_allows(f["paginas"][0]):  # o servidor de imagens também precisa deixar
        f["paginas"], f["mudo"] = [], answers.is_silence(_robots_agreg["_ultimo"])
    return f["paginas"]


def large_pages(a, thumbnails):
    """Troca a pasta de tamanho das miniaturas pela maior que o servidor de imagens tiver (o tamanho achado fica guardado). None: ele não respondeu."""
    if not thumbnails:
        return []
    g = data_files.read_json(CO_FILE_SIZE, {}) or {}
    month = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat(timespec="seconds")
    week = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat(timespec="seconds")
    swap = lambda u, t: re.sub(rf"({re.escape(a['pasta'])}\d+/)[A-Za-z0-9_]+/", r"\g<1>" + t + "/", u)  # noqa: E731
    if g.get("pasta") and g.get("em", "") >= month:
        return [swap(u, g["pasta"]) for u in thumbnails]
    if g.get("nenhum") and g.get("em", "") >= week:
        return []
    best, silent = None, False
    for t in a["tamanhos"]:  # a página do folheto só traz miniaturas de 260 px
        u = swap(thumbnails[0], t)
        if not aggreg_allows(u):
            continue
        try:
            datum, _ = web.download(u, 6_000_000, timeout=15)
        except Exception as e:  # noqa: BLE001
            silent = silent or answers.fell(e)
            continue
        wh = image_size(datum)
        if wh and wh[0] >= CO_WIDTH_MIN and (not best or wh[0] > best[1]):
            best = (t, wh[0])
            if wh[0] >= 1000:
                break
    if not best and silent:
        return None
    data_files.write_json(CO_FILE_SIZE, {"pasta": best[0], "largura": best[1], "em": dates.now()} if best else {"nenhum": True, "em": dates.now()})
    settings.log(f"{a['nome']}: " + (f"páginas em {best[0]} ({best[1]} px)" if best else "só miniaturas, pequenas demais para ler"))
    return [swap(u, best[0]) for u in thumbnails] if best else []
