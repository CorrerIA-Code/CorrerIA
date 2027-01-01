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
from helpers import dates, money, text_economia as text
from matching import loose
from services import generics, offers, tastes
import settings
import state
from stores import names, region
import contextlib
from shared.text_sizes import NAME


def reset():
    """Começar do zero: guarda uma versão e apaga a lista, o histórico, o perfil, as lojas, os cupons e as ofertas da busca. Com a lista do
    Home Assistant ligada, a sincronização seguinte tira de lá o que o app tinha posto; restaurar a versão põe de volta."""
    with state.cfg_lock:
        versions.store_version("zerar", force=True)
        current = config.load_config()
        new_item = {k: current[k] for k in backup.STAYS_ON_RESET if k in current}
        new_item["rev"] = config._current_rev()
        new_item = config.write_config(new_item, swap=True, data=dict.fromkeys(versions.BACKUP_DATA))
        with generics._CMED_LOCK:  # A base dos remédios fecha antes de sair
            generics._cmed_close()
            for file in versions.OUT_AT_ZERO:
                with contextlib.suppress(OSError):
                    os.remove(os.path.join(settings.DATA, file))
    shutil.rmtree(backup.ITEM_PHOTOS, ignore_errors=True)
    settings.log("começar do zero: a lista, o perfil e as ofertas saíram")
    return new_item


def read_sheet_file(datum):
    """A planilha do Exportar (Excel): os itens (a coluna Produto) e as datas de compra, para o Importar."""
    try:
        with zipfile.ZipFile(io.BytesIO(datum)) as z:
            sheets = [n for n in ("xl/worksheets/sheet1.xml", "xl/sharedStrings.xml") if n in z.namelist()]
            if sum(z.getinfo(n).file_size for n in sheets) > settings.MAX_OPEN:  # visto antes de ler
                raise settings.SearchError(f"O arquivo passa de {settings.MAX_OPEN // 1048576} MB depois de aberto, o máximo para importar.")
            xml = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
            comp = z.read("xl/sharedStrings.xml").decode("utf-8") if "xl/sharedStrings.xml" in sheets else ""
    except (zipfile.BadZipFile, zlib.error, EOFError, RuntimeError):  # o RuntimeError: com senha, ou de um jeito que o app não lê
        raise settings.SearchError(settings.DAMAGED) from None
    except (KeyError, OSError):
        raise settings.SearchError(settings.NOT_AN_EXPORT) from None
    texts = [html_mod.unescape(re.sub(r"<[^>]+>", "", t)) for t in re.findall(r"<si>(.*?)</si>", comp, re.S)]
    rows = []
    for row in re.findall(r"<row[^>]*>(.*?)</row>", xml, re.S):
        cel = {}
        for ref, attrs, body in re.findall(r'<c r="([A-Z]+)\d+"([^>]*)>(.*?)</c>', row, re.S):
            if 't="inlineStr"' in attrs:
                v = html_mod.unescape(re.sub(r"<[^>]+>", "", body))
            elif 't="s"' in attrs:
                m = re.search(r"<v>(\d+)</v>", body)
                v = texts[int(m.group(1))] if m and int(m.group(1)) < len(texts) else ""
            else:
                m = re.search(r"<v>(.*?)</v>", body, re.S)
                v = m.group(1) if m else ""
            cel[ref] = v.strip()
        rows.append(cel)
    if not rows:
        raise settings.SearchError("A planilha está vazia. Escolha a planilha de um Exportar.")
    hdr = {v.lower(): k for k, v in rows[0].items()}
    col, date_list, qty_count = hdr.get("produto"), hdr.get("datas de compra"), hdr.get("quantidade")
    if not col:
        raise settings.SearchError("A planilha não tem a coluna Produto. Use a planilha do Exportar como veio.")
    items = []
    for cel in rows[1:]:
        name = cel.get(col, "")
        if len(name) < 3:
            continue
        purchases = []
        for d in re.findall(r"(\d{2})/(\d{2})/(\d{4})", cel.get(date_list, "") if date_list else ""):
            purchases.append(f"{d[2]}-{d[1]}-{d[0]}")
        item = {"produto": name[:NAME], "compras": purchases}
        n = config.item_qty({"qtd": cel.get(qty_count)}) if qty_count and cel.get(qty_count) else 1
        if n > 1:
            item["qtd"] = n
        items.append(item)
    return {"lista": items}


# ---------- exportar a lista ----------
def followed_networks(cfg, of):
    """Nome, tipo e categoria de cada rede das ofertas e quais o usuário acompanha (categoria ligada, perto ou mantida)."""
    stores_cfg = cfg.get("lojas") or {}
    ignore, keep = set(stores_cfg.get("ignorar") or []), set(stores_cfg.get("manter") or [])
    try:
        radius = float(cfg.get("raio_km") or 2)
    except (TypeError, ValueError):
        radius = 2.0
    cats = of.get("categorias") or []
    active = set(cfg.get("categorias") or [c.get("id") for c in cats if isinstance(c, dict)])
    info = {}
    for c in cats:
        if not isinstance(c, dict):
            continue
        dist = {l.get("rede"): l.get("distancia_km") for l in c.get("lojas") or [] if isinstance(l, dict)}
        reg = {l.get("rede") for l in c.get("lojas") or [] if isinstance(l, dict) and l.get("regional")}
        no = {l.get("rede") for l in c.get("lojas") or [] if isinstance(l, dict) and l.get("regional") and (l.get("entrega") or {}).get("atende") is False}
        for r in c.get("redes") or []:
            if isinstance(r, dict) and r.get("id"):
                info[r["id"]] = {"nome": r.get("nome") or r["id"], "tipo": c.get("singular") or c.get("nome") or "",
                                 "cat": c.get("id"), "dist": dist.get(r["id"]), "loja": r["id"] in dist, "regional": r["id"] in reg,
                                 "nao_entrega": r["id"] in no and not region.delivery_confirmed(cfg, r.get("nome") or "")}
    mkts = set(search_prompts.marked_mkts(cfg))

    def is_tracking(rid):
        i = info.get(rid)
        if not i or i["cat"] not in active or rid in ignore:
            return False
        if i["cat"] == "online":  # desligados em Online: os mercados da região e o marketplace fora da busca
            mk = names.mkt_id(i["nome"])
            if (i["regional"] and not search_prompts.delivery_enabled(cfg)) or (mk and mk not in mkts) or i.get("nao_entrega"):
                return False
        if not i["loja"] and i["cat"] != "online" and rid not in keep:
            return False  # rede que ficou sem loja (o mapa tirou: de outra categoria ou duplicada)
        # O mercado da região que entrega vale até a distância de entrega, não a da casa
        return rid in keep or i["dist"] is None or i["dist"] <= (region.delivery_km(cfg) or radius if i["cat"] == "online" else radius)
    return info, is_tracking


def list_data(cfg=None, of=None):
    cfg = config.raw_config() if cfg is None else cfg
    of = tastes.without_disliked((data_files.read_json(settings.OFFERS, {}) or {}) if of is None else of, cfg)
    info, is_tracking = followed_networks(cfg, of)
    price_values = offers.prices_of_list(cfg, of)
    partners = set(cfg.get("clubes") or [])
    loved = tastes.list_loved(cfg, of)  # O amado de cada item (o nome, o porquê e o preço dele)
    stale_list = {text.norm(i.get("produto")): offers.watched_before(i, of.get("gerado_em")) for i in (of or {}).get("lista") or [] if isinstance(i, dict)}
    # o preço que a tela põe à parte (sem tamanho, o kit) não entra no mais barato nem na economia
    aside = {text.norm(i.get("produto")): i["a_parte"] for i in (of or {}).get("lista") or [] if isinstance(i, dict) and isinstance(i.get("a_parte"), dict)}
    hated = {text.norm(i.get("produto")): i["so_odiado"] for i in (of or {}).get("lista") or [] if isinstance(i, dict) and i.get("so_odiado")}
    similar = data_files.read_json(loose.SIMILAR, {}) or {}  # As lojas em que só veio um parecido: nunca ganham do produto certo, como na tela
    sites = {text.norm(i.get("produto")): i["sites_novos"] for i in (of or {}).get("lista") or [] if isinstance(i, dict) and i.get("sites_novos")}
    items = []
    for it in cfg.get("lista") or []:
        prod = it.get("produto") if isinstance(it, dict) else str(it)
        if not prod:
            continue
        purchases = sorted(d for d in ((it.get("compras") or []) if isinstance(it, dict) else []) if dates.data_ok(d))
        ap, before, new_ones = aside.get(text.norm(prod)) or {}, stale_list.get(text.norm(prod)) or {}, sites.get(text.norm(prod)) or {}
        prices, n = price_values.get(text.norm(prod), {}), config.item_qty(it)
        # Com várias unidades e um frete, cada loja leva o total delas
        joins = n > 1 and any(isinstance(v, dict) and money.shipping_ok(v.get("frete")) for r, v in prices.items() if is_tracking(r))
        ps = sorted(({"loja": info[r]["nome"], "tipo": info[r]["tipo"], "preco": money.store_value(cfg, r, v, r in partners, info[r]["nome"]),
                      **({"total": money.cost_of(money.store_value(cfg, r, v, r in partners, info[r]["nome"]), v, n)} if joins else {}),
                      **({"desconto": money.discount_pct(cfg, r, info[r]["nome"])} if money.discount_pct(cfg, r, info[r]["nome"]) else {}),
                      **({"a_parte": ap[r]} if ap.get(r) else {}), **({"visto": before[r]} if before.get(r) else {}),
                      **({"site_novo": new_ones[r]} if new_ones.get(r) else {})}
                     for r, v in prices.items() if is_tracking(r) and money.store_value(cfg, r, v, r in partners, info[r]["nome"])),
                    key=lambda x: x["preco"])
        pace = None
        if len(purchases) >= 2:
            ds = [datetime.strptime(d, "%Y-%m-%d") for d in purchases]
            pace = max(1, round(sum((ds[k] - ds[k - 1]).days for k in range(1, len(ds))) / (len(ds) - 1)))
        cmp_ = [p for p in ps if not p.get("a_parte")]
        cmp_ = sorted([p for p in cmp_ if p["loja"] not in (similar.get(text.norm(prod)) or [])] or cmp_, key=lambda p: p.get("total") or p["preco"] * n)
        item = {"produto": prod, "quantidade": n, "mais_barato": cmp_[0] if cmp_ else None, "precos": ps,
                "economia": (round(money.unit_price(cmp_[-1], n) - money.unit_price(cmp_[0], n), 2) or None) if len(cmp_) > 1 else None,
                "compras": purchases, "compra_a_cada_dias": pace}
        if hated.get(text.norm(prod)) and not ps:
            item["so_odiado"] = hated[text.norm(prod)]
        am = loved.get(prod)
        if am:
            stores = {info[r]["nome"] for r in am["redes"] if r in info}
            ond = next((p for p in ps if p["loja"] in stores), None)
            item["amado"] = {"nome": am["nome"], **({"porque": am["porque"]} if am.get("porque") else {}),
                             **({"loja": ond["loja"], "preco": ond["preco"]} if ond else {})}
        items.append(item)
    return items, of.get("gerado_em")


def xlsx(rows, widths, currency):
    """Planilha .xlsx mínima: uma aba, cabeçalho em negrito e congelado, colunas de dinheiro em R$."""
    def ref(c, r):
        letters = ""
        c += 1
        while c:
            c, rest = divmod(c - 1, 26)
            letters = chr(65 + rest) + letters
        return f"{letters}{r}"
    xml_rows = []
    for r, row in enumerate(rows, 1):
        cells = []
        for c, v in enumerate(row):
            if v is None or v == "":
                continue
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                style = ' s="2"' if c in currency else ""
                cells.append(f'<c r="{ref(c, r)}"{style}><v>{v}</v></c>')
            else:
                style = ' s="1"' if r == 1 else ""
                cells.append(f'<c r="{ref(c, r)}" t="inlineStr"{style}><is><t xml:space="preserve">{xml_esc(str(v))}</t></is></c>')
        xml_rows.append(f'<row r="{r}">{"".join(cells)}</row>')
    cols = "".join(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>' for i, w in enumerate(widths, 1))
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    parts = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>',
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook {ns} xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Minha lista" sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>',
        "xl/styles.xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet {ns}><numFmts count="1"><numFmt numFmtId="164" formatCode="&quot;R$&quot; #,##0.00"/></numFmts><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts><fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/><xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>',
        "xl/worksheets/sheet1.xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet {ns}><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>{cols}</cols><sheetData>{"".join(xml_rows)}</sheetData></worksheet>',
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, content in parts.items():
            z.writestr(name, content)
    return buf.getvalue()


def export_data(fmt_kind):
    items, last = list_data()
    if fmt_kind == "json":
        # Cada item vai com o setor, as listas e o código de barras, e o arquivo, com o que o Importar traz de volta (os nomes são os do config.json)
        cfg = config.raw_config()
        with_lists = (cfg.get("opcoes") or {}).get("listas") is True
        raws = {text.norm(config.name_of_item(i)): i for i in cfg.get("lista") or [] if isinstance(i, dict)}
        for i in items:
            uncooked = raws.get(text.norm(i["produto"])) or {}
            i.update({k: uncooked[k] for k in ("setor", "ean", "similares") if uncooked.get(k)})
            if with_lists and uncooked.get("listas"):
                i["listas"] = uncooked["listas"]
        datum = {"app": "EconomIA", "exportado_em": dates.now(), "ultima_busca": last, "lista": items,
                **({"listas": cfg["listas"]} if with_lists and cfg.get("listas") else {}),
                **{k: cfg[k] for k in ("historico", "reposicao", "cupons_meus", "perfil", "cotidiano") if cfg.get(k)}}
        return data_files.json_bytes(datum, 2), "application/json; charset=utf-8"
    hdr = ["Produto", "Quantidade", "Mais barato em", "Tipo de loja", "Preço", "Economia", "Outras lojas",
           "Compra a cada (dias)", "Última compra", "Datas de compra"]
    rows = [hdr]
    for i in items:
        mb = i["mais_barato"] or {}
        rows.append([
            i["produto"], i["quantidade"], mb.get("loja"), mb.get("tipo"), money.unit_price(mb, i["quantidade"]) if mb else None, i["economia"],
            "; ".join(f'{p["loja"]} {money.br_price(money.unit_price(p, i["quantidade"]))}' for p in i["precos"] if p is not i["mais_barato"]),
            i["compra_a_cada_dias"], dates.br_date(i["compras"][-1]) if i["compras"] else None,
            ", ".join(dates.br_date(d) for d in i["compras"]),
        ])
    return xlsx(rows, [42, 11, 22, 14, 12, 12, 48, 12, 14, 36], {4, 5}), \
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
