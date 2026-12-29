"""O encarte no site da própria loja."""
import html as html_mod
import re
import urllib.request
from datetime import datetime

from ai import requests_economia as requests, search_prompts, usage
from flyers import aggregators
from helpers import dates
from integrations import page_browser, web
from search import results
import settings

# ---------- encarte do site da loja ----------
URL_ATTR_RE = re.compile(r"""(?:src|data-src|data-original|href|content|srcset)\s*=\s*["']([^"']+)["']""", re.I)
RUIDO_IMG = ("logo", "icon", "favicon", "sprite", "avatar", "whatsapp", "facebook", "instagram", "pixel", "loading")


def candidatos_encarte(pagina_html, base):
    """Imagens e PDFs da página, na ordem em que aparecem (Wix: pede uma versão de até 1600 px)."""
    vistos, out = set(), []
    for valor in URL_ATTR_RE.findall(pagina_html):
        # srcset: "a.jpg 1x, b.jpg 2x"; a vírgula sem espaço depois fica no endereço (o Wix usa: /v1/fill/w_400,h_600/)
        for parte in re.split(r",\s+|(?<=\d[wx]),", valor):
            u = parte.strip().split(" ")[0].replace("&amp;", "&")
            if not u or u.startswith("data:"):
                continue
            u = urllib.parse.urljoin(base, u)
            if urllib.parse.urlsplit(u).scheme not in ("http", "https"):  # nada de file: e afins
                continue
            low = u.lower()
            wix = re.match(r"(https?://static\.wixstatic\.com/media/[^/?#]+?\.(?:jpe?g|png|webp))", u, re.I)
            if wix:
                chave, u = wix.group(1).lower(), wix.group(1) + "/v1/fit/w_1600,h_3200,q_85/encarte.jpg"
            elif re.search(r"\.(jpe?g|png|webp|pdf)([?#].*)?$", low):
                chave = low.split("?")[0].split("#")[0]
            else:
                continue
            if chave in vistos or any(r in low.rsplit("/", 1)[-1] for r in RUIDO_IMG):
                continue
            vistos.add(chave)
            out.append(u)
    return out


def texto_da_pagina(pagina_html):
    t = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", pagina_html)
    t = re.sub(r"(?s)<[^>]+>", " ", t)
    return " ".join(html_mod.unescape(t).split())[:5000]


def instrucoes_encarte(loja, texto_pag, n, cfg):
    aspas = chr(34) * 3
    fonte = f"{n} imagem(ns) ou PDF do encarte de ofertas" if n else "o texto da página de ofertas"
    de_onde = f'do site da loja "{loja["nome"]}" ({loja["site"]})' if loja.get("site") else \
        f'da loja "{loja["nome"]}": fotos ou prints do encarte, do app ou da gôndola, mandados pelo morador'
    return f"""Você recebe {fonte} {de_onde}. Hoje é {dates.hoje_br()}.
{('Texto da página: ' + aspas + texto_pag[:4000] + aspas) if texto_pag else ''}

Extraia as ofertas legíveis: "produto" com marca e tamanho (por exemplo "Café Pilão 500 g"), "preco" (o preço da oferta), "preco_normal" só se o encarte mostrar o preço "de", "unidade" ("kg" quando o preço for por quilo), "condicao" (por exemplo "leve 3 pague 2", "no cartão da loja", "clube"), "tipo" ("clube" quando for preço de clube, senão "promo") e "tamanho". Não invente nada que não esteja legível.
Lista de compras do morador: {'; '.join(search_prompts.itens_prompt(cfg)) or 'vazia'}. Para cada item da lista que aparecer no encarte, informe o preço em "lista".
{search_prompts.TAMANHOS_TXT}

Responda somente com um objeto JSON, sem texto antes ou depois:
{{"validade": "AAAA-MM-DD ou null", "ofertas": [{{"produto": "Café Pilão 500 g", "preco": 15.98, "preco_normal": null, "unidade": null, "condicao": null, "tipo": "promo", "tamanho": {{"quantidade": 500, "unidade": "g"}}, "tags": ["alimentos", "cafe"]}}], "lista": [{{"item": 1, "produto": "texto exato do item da lista", "base": {{"quantidade": 1, "unidade": "L", "rotulo": null}}, "precos": [{{"preco": 9.9}}], "tamanhos": []}}]}}
Etiquetas permitidas em "tags": {', '.join(sorted(settings.TAGS))}. Até 40 ofertas, priorizando os itens da lista e os interesses."""


def ler_encarte(loja, cfg):
    """Abre o site de ofertas, baixa o encarte e pede para a IA de fotos ler. Devolve (categoria, lista)."""
    # a página e o encarte vão para a IA
    if not aggregators.agreg_permite(loja["site"]):
        raise settings.ErroBusca(aggregators._robots_agreg.get("_ultimo") or "o robots.txt do site não deixa")
    try:
        pagina, tipo = web.baixar(loja["site"], 3 * 1024 * 1024)
    except Exception as e:  # noqa: BLE001
        raise settings.ErroBusca(settings.com_motivo("não consegui abrir o site", f"{loja['site']}: {e}")) from e
    dados, texto_pag, conselho = [], "", ""
    if tipo == "application/pdf" or pagina[:4] == b"%PDF":
        dados.append((pagina, "application/pdf"))
    elif tipo.startswith("image/"):
        dados.append((pagina, tipo))
    else:
        html_txt = pagina.decode("utf-8", "ignore")
        texto_pag, candidatos = texto_da_pagina(html_txt), candidatos_encarte(html_txt, loja["site"])
        if not candidatos and len(texto_pag) < 200:  # a página pode só se montar num navegador
            conselho = page_browser.advice() if page_browser.needs_browser(html_txt) else ""
            pronta = page_browser.read(loja["site"], html_txt)[0]
            texto_pag, candidatos = (texto_da_pagina(pronta), candidatos_encarte(pronta, loja["site"])) if pronta else (texto_pag, [])
        for u in candidatos[:16]:
            if len(dados) >= 6:
                break
            if not aggregators.agreg_permite(u):  # a imagem pode estar em outro servidor, com o robots.txt dele
                continue
            try:
                dado, t = web.baixar(u, 9 * 1024 * 1024 if u.lower().endswith(".pdf") else 4_500_000)
            except Exception:  # noqa: BLE001
                continue
            if t == "application/pdf" or dado[:4] == b"%PDF":
                if sum(1 for _, x in dados if x == "application/pdf") < 2:
                    dados.append((dado, "application/pdf"))
            elif t in ("image/jpeg", "image/png", "image/webp") and len(dado) >= 45_000:  # logos e ícones são pequenos
                dados.append((dado, t))
    if not dados and len(texto_pag) < 200:
        raise settings.ErroBusca("não achei encarte nem ofertas no site" + (f" (ele só abre num navegador).{conselho}" if conselho else ""))
    r = requests.chamar_ai_task(usage.tarefa_ia("encarte"), instrucoes_encarte(loja, texto_pag, len(dados), cfg), uso="fotos",
                       arquivos=dados, prefixo="encarte")
    settings.log(f"encarte de {loja['nome']}: {len(dados)} arquivo(s)")
    val = dates.data_ok((r or {}).get("validade")) if isinstance(r, dict) else None
    if val and val < dates.hoje_br():
        raise settings.ErroBusca(f"o encarte do site é antigo: venceu em {datetime.fromisoformat(val).strftime('%d/%m/%Y')}")
    return results.normalizar(loja["categoria"], bruto_encarte(loja, r), cfg)


def bruto_encarte(loja, r):
    """A resposta da IA sobre um encarte no formato da busca (lojas, ofertas e preços da lista)."""
    r = r if isinstance(r, dict) else {}
    nome, url, val = loja["nome"], loja.get("site"), dates.data_ok(r.get("validade"))
    marca_rede = lambda x: dict(x, rede=nome, fonte=url)  # noqa: E731
    bruto = {
        "_via": "encarte",
        "lojas": [{"rede": nome, "endereco": None, "distancia_km": None, "fontes": ["Site", "Encarte"] if url else ["Encarte"]}],
        "cupons": [],
        "ofertas": [dict(o, rede=nome, preco_oferta=o.get("preco"), fonte=url, encarte=True, valido_ate=val)
                    for o in r.get("ofertas") or [] if isinstance(o, dict)],
        "lista": [dict(it, precos=[marca_rede(x) for x in it.get("precos") or [] if isinstance(x, dict)],
                       tamanhos=[marca_rede(x) for x in it.get("tamanhos") or [] if isinstance(x, dict)])
                  for it in r.get("lista") or [] if isinstance(it, dict)],
    }
    return bruto


def juntar_categoria(dest, cat):
    """Junta o resultado de um encarte à categoria que veio da busca."""
    ids_redes = {r["id"] for r in dest.get("redes") or []}
    dest.setdefault("redes", []).extend(r for r in cat["redes"] if r["id"] not in ids_redes)
    lojas = {l["rede"]: l for l in dest.get("lojas") or []}
    for l in cat["lojas"]:
        if l["rede"] in lojas:
            alvo = lojas[l["rede"]]
            alvo["fontes"] = sorted(set(alvo.get("fontes") or []) | set(l["fontes"]))
            for k in ("folheto", "folheto_ate", "instagram", "instagram_ate"):
                if l.get(k):
                    alvo[k] = l[k]
        else:
            dest.setdefault("lojas", []).append(l)
    ids = {o["id"] for o in dest.get("ofertas") or []}
    dest.setdefault("ofertas", []).extend(o for o in cat["ofertas"] if o["id"] not in ids)
