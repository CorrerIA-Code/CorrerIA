"""Exportar, importar a planilha e começar do zero."""
import html as html_mod
import io
import os
import re
import shutil
import zipfile
import zlib
from datetime import datetime
from xml.sax.saxutils import escape as xml_esc

from ai import search_prompts
from data import backup, config, files as data_files, versions
from helpers import dates, money, text
from services import generics, offers, tastes
import settings
import state
from stores import names, region


def zerar():
    """Começar do zero: guarda uma versão e apaga a lista, o histórico, o perfil, as lojas, os cupons e as ofertas da busca.
    Com a lista do Home Assistant ligada, a sincronização seguinte tira de lá o que o app tinha posto (o `enviados` do
    sync_ha.json, que sai da Minha lista); restaurar a versão põe de volta."""
    with state._cfg_trava:
        versions.guardar_versao("zerar", forcar=True)
        atual = config.ler_config()
        novo = {k: atual[k] for k in backup.FICA_NO_ZERO if k in atual}
        novo["rev"] = config._rev_atual()
        novo = config.gravar_config(novo, troca=True, dados=dict.fromkeys(versions.DADOS_COPIA))
        with generics._CMED_TRAVA:  # A base dos remédios fecha antes de sair
            generics._cmed_fecha()
            for arq in versions.SAI_NO_ZERO:
                try:
                    os.remove(os.path.join(settings.DATA, arq))
                except OSError:
                    pass
    shutil.rmtree(backup.FOTOS_ITEM, ignore_errors=True)
    settings.log("começar do zero: a lista, o perfil e as ofertas saíram")
    return novo


def ler_planilha(dado):
    """A planilha do Exportar (Excel): os itens (a coluna Produto) e as datas de compra, para o Importar."""
    try:
        with zipfile.ZipFile(io.BytesIO(dado)) as z:
            folhas = [n for n in ("xl/worksheets/sheet1.xml", "xl/sharedStrings.xml") if n in z.namelist()]
            if sum(z.getinfo(n).file_size for n in folhas) > settings.MAX_ABERTO:  # visto antes de ler
                raise settings.ErroBusca(f"O arquivo passa de {settings.MAX_ABERTO // 1048576} MB depois de aberto, o máximo para importar.")
            xml = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
            comp = z.read("xl/sharedStrings.xml").decode("utf-8") if "xl/sharedStrings.xml" in folhas else ""
    except (zipfile.BadZipFile, zlib.error, EOFError, RuntimeError):  # o RuntimeError: com senha, ou de um jeito que o app não lê
        raise settings.ErroBusca(settings.DANIFICADO) from None
    except (KeyError, OSError):
        raise settings.ErroBusca(settings.NAO_E_EXPORTAR) from None
    textos = [html_mod.unescape(re.sub(r"<[^>]+>", "", t)) for t in re.findall(r"<si>(.*?)</si>", comp, re.S)]
    linhas = []
    for linha in re.findall(r"<row[^>]*>(.*?)</row>", xml, re.S):
        cel = {}
        for ref, attrs, corpo in re.findall(r'<c r="([A-Z]+)\d+"([^>]*)>(.*?)</c>', linha, re.S):
            if 't="inlineStr"' in attrs:
                v = html_mod.unescape(re.sub(r"<[^>]+>", "", corpo))
            elif 't="s"' in attrs:
                m = re.search(r"<v>(\d+)</v>", corpo)
                v = textos[int(m.group(1))] if m and int(m.group(1)) < len(textos) else ""
            else:
                m = re.search(r"<v>(.*?)</v>", corpo, re.S)
                v = m.group(1) if m else ""
            cel[ref] = v.strip()
        linhas.append(cel)
    if not linhas:
        raise settings.ErroBusca("A planilha está vazia. Escolha a planilha de um Exportar.")
    cab = {v.lower(): k for k, v in linhas[0].items()}
    col, datas, qtd = cab.get("produto"), cab.get("datas de compra"), cab.get("quantidade")
    if not col:
        raise settings.ErroBusca("A planilha não tem a coluna Produto. Use a planilha do Exportar como veio.")
    itens = []
    for cel in linhas[1:]:
        nome = cel.get(col, "")
        if len(nome) < 3:
            continue
        compras = []
        for d in re.findall(r"(\d{2})/(\d{2})/(\d{4})", cel.get(datas, "") if datas else ""):
            compras.append(f"{d[2]}-{d[1]}-{d[0]}")
        item = {"produto": nome[:120], "compras": compras}
        n = config.qtd_item({"qtd": cel.get(qtd)}) if qtd and cel.get(qtd) else 1
        if n > 1:
            item["qtd"] = n
        itens.append(item)
    return {"lista": itens}


# ---------- exportar a lista ----------
def redes_acompanhadas(cfg, of):
    """Nome, tipo e categoria de cada rede das ofertas e quais o usuário acompanha (categoria ligada, perto ou mantida)."""
    lojas_cfg = cfg.get("lojas") or {}
    ignorar, manter = set(lojas_cfg.get("ignorar") or []), set(lojas_cfg.get("manter") or [])
    try:
        raio = float(cfg.get("raio_km") or 2)
    except (TypeError, ValueError):
        raio = 2.0
    cats = of.get("categorias") or []
    ativas = set(cfg.get("categorias") or [c.get("id") for c in cats if isinstance(c, dict)])
    info = {}
    for c in cats:
        if not isinstance(c, dict):
            continue
        dist = {l.get("rede"): l.get("distancia_km") for l in c.get("lojas") or [] if isinstance(l, dict)}
        reg = {l.get("rede") for l in c.get("lojas") or [] if isinstance(l, dict) and l.get("regional")}
        nao = {l.get("rede") for l in c.get("lojas") or [] if isinstance(l, dict) and l.get("regional") and (l.get("entrega") or {}).get("atende") is False}
        for r in c.get("redes") or []:
            if isinstance(r, dict) and r.get("id"):
                info[r["id"]] = {"nome": r.get("nome") or r["id"], "tipo": c.get("singular") or c.get("nome") or "",
                                 "cat": c.get("id"), "dist": dist.get(r["id"]), "loja": r["id"] in dist, "regional": r["id"] in reg,
                                 "nao_entrega": r["id"] in nao and not region.entrega_confirmada(cfg, r.get("nome") or "")}
    mkts = set(search_prompts.mkts_marcados(cfg))

    def acompanha(rid):
        i = info.get(rid)
        if not i or i["cat"] not in ativas or rid in ignorar:
            return False
        if i["cat"] == "online":  # desligados em Online: os mercados da região e o marketplace fora da busca
            mk = names.mkt_id(i["nome"])
            if (i["regional"] and not search_prompts.entrega_ligada(cfg)) or (mk and mk not in mkts) or i.get("nao_entrega"):
                return False
        if not i["loja"] and i["cat"] != "online" and rid not in manter:
            return False  # rede que ficou sem loja (o mapa tirou: de outra categoria ou duplicada)
        # O mercado da região que entrega vale até a distância de entrega, não a da casa
        return rid in manter or i["dist"] is None or i["dist"] <= (region.entrega_km(cfg) or raio if i["cat"] == "online" else raio)
    return info, acompanha


def dados_lista(cfg=None, of=None):
    cfg = config.config_cru() if cfg is None else cfg
    of = tastes.sem_odiados((data_files.ler_json(settings.OFERTAS, {}) or {}) if of is None else of, cfg)
    info, acompanha = redes_acompanhadas(cfg, of)
    precos = offers.precos_da_lista(cfg, of)
    socios = set(cfg.get("clubes") or [])
    amados = tastes.amados_da_lista(cfg, of)  # O amado de cada item (o nome, o porquê e o preço dele)
    velhos = {text.norm(i.get("produto")): offers.vistos_antes(i, of.get("gerado_em")) for i in (of or {}).get("lista") or [] if isinstance(i, dict)}
    # 1.110.2 (a simulação): o preço que a tela põe à parte (sem tamanho, o kit) não entra no mais barato nem na economia
    aparte = {text.norm(i.get("produto")): i["a_parte"] for i in (of or {}).get("lista") or [] if isinstance(i, dict) and isinstance(i.get("a_parte"), dict)}
    sites = {text.norm(i.get("produto")): i["sites_novos"] for i in (of or {}).get("lista") or [] if isinstance(i, dict) and i.get("sites_novos")}
    itens = []
    for it in cfg.get("lista") or []:
        prod = it.get("produto") if isinstance(it, dict) else str(it)
        if not prod:
            continue
        compras = sorted(d for d in ((it.get("compras") or []) if isinstance(it, dict) else []) if dates.data_ok(d))
        ap, antes, novos = aparte.get(text.norm(prod)) or {}, velhos.get(text.norm(prod)) or {}, sites.get(text.norm(prod)) or {}
        ps = sorted(({"loja": info[r]["nome"], "tipo": info[r]["tipo"], "preco": money.valor_loja(cfg, r, v, r in socios, info[r]["nome"]),
                      **({"desconto": money.desconto_pct(cfg, r, info[r]["nome"])} if money.desconto_pct(cfg, r, info[r]["nome"]) else {}),
                      **({"a_parte": ap[r]} if ap.get(r) else {}), **({"visto": antes[r]} if antes.get(r) else {}),
                      **({"site_novo": novos[r]} if novos.get(r) else {})}
                     for r, v in precos.get(text.norm(prod), {}).items() if acompanha(r) and money.valor_loja(cfg, r, v, r in socios, info[r]["nome"])),
                    key=lambda x: x["preco"])
        ritmo = None
        if len(compras) >= 2:
            ds = [datetime.strptime(d, "%Y-%m-%d") for d in compras]
            ritmo = max(1, round(sum((ds[k] - ds[k - 1]).days for k in range(1, len(ds))) / (len(ds) - 1)))
        cmp_ = [p for p in ps if not p.get("a_parte")]
        item = {"produto": prod, "quantidade": config.qtd_item(it), "mais_barato": cmp_[0] if cmp_ else None, "precos": ps,
                "economia": (round(cmp_[-1]["preco"] - cmp_[0]["preco"], 2) or None) if len(cmp_) > 1 else None,
                "compras": compras, "compra_a_cada_dias": ritmo}
        am = amados.get(prod)
        if am:
            lojas = {info[r]["nome"] for r in am["redes"] if r in info}
            ond = next((p for p in ps if p["loja"] in lojas), None)
            item["amado"] = {"nome": am["nome"], **({"porque": am["porque"]} if am.get("porque") else {}),
                             **({"loja": ond["loja"], "preco": ond["preco"]} if ond else {})}
        itens.append(item)
    return itens, of.get("gerado_em")


def xlsx(linhas, larguras, moeda):
    """Planilha .xlsx mínima: uma aba, cabeçalho em negrito e congelado, colunas de dinheiro em R$."""
    def ref(c, r):
        letras = ""
        c += 1
        while c:
            c, resto = divmod(c - 1, 26)
            letras = chr(65 + resto) + letras
        return f"{letras}{r}"
    linhas_xml = []
    for r, linha in enumerate(linhas, 1):
        celulas = []
        for c, v in enumerate(linha):
            if v is None or v == "":
                continue
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                estilo = ' s="2"' if c in moeda else ""
                celulas.append(f'<c r="{ref(c, r)}"{estilo}><v>{v}</v></c>')
            else:
                estilo = ' s="1"' if r == 1 else ""
                celulas.append(f'<c r="{ref(c, r)}" t="inlineStr"{estilo}><is><t xml:space="preserve">{xml_esc(str(v))}</t></is></c>')
        linhas_xml.append(f'<row r="{r}">{"".join(celulas)}</row>')
    cols = "".join(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>' for i, w in enumerate(larguras, 1))
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    partes = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>',
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook {ns} xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Minha lista" sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>',
        "xl/styles.xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet {ns}><numFmts count="1"><numFmt numFmtId="164" formatCode="&quot;R$&quot; #,##0.00"/></numFmts><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts><fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/><xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>',
        "xl/worksheets/sheet1.xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet {ns}><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>{cols}</cols><sheetData>{"".join(linhas_xml)}</sheetData></worksheet>',
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, conteudo in partes.items():
            z.writestr(nome, conteudo)
    return buf.getvalue()


def exportar(formato):
    itens, ultima = dados_lista()
    if formato == "json":
        # Cada item vai com o setor, as listas e o código de barras, e o arquivo, com o que o Importar traz de volta (os nomes são os do config.json)
        cfg = config.config_cru()
        com_listas = (cfg.get("opcoes") or {}).get("listas") is True
        crus = {text.norm(config.nome_item(i)): i for i in cfg.get("lista") or [] if isinstance(i, dict)}
        for i in itens:
            cru = crus.get(text.norm(i["produto"])) or {}
            i.update({k: cru[k] for k in ("setor", "ean", "similares") if cru.get(k)})
            if com_listas and cru.get("listas"):
                i["listas"] = cru["listas"]
        dado = {"app": "EconomIA", "exportado_em": dates.agora(), "ultima_busca": ultima, "lista": itens,
                **({"listas": cfg["listas"]} if com_listas and cfg.get("listas") else {}),
                **{k: cfg[k] for k in ("historico", "reposicao", "cupons_meus", "perfil", "cotidiano") if cfg.get(k)}}
        return data_files.json_bytes(dado, 2), "application/json; charset=utf-8"
    cab = ["Produto", "Quantidade", "Mais barato em", "Tipo de loja", "Preço", "Economia", "Outras lojas",
           "Compra a cada (dias)", "Última compra", "Datas de compra"]
    linhas = [cab]
    for i in itens:
        mb = i["mais_barato"] or {}
        linhas.append([
            i["produto"], i["quantidade"], mb.get("loja"), mb.get("tipo"), mb.get("preco"), i["economia"],
            "; ".join(f'{p["loja"]} {money.br_preco(p["preco"])}' for p in i["precos"][1:]),
            i["compra_a_cada_dias"], dates.br_data(i["compras"][-1]) if i["compras"] else None,
            ", ".join(dates.br_data(d) for d in i["compras"]),
        ])
    return xlsx(linhas, [42, 11, 22, 14, 12, 12, 48, 12, 14, 36], {4, 5}), \
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
