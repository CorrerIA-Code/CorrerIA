"""O que a IA manda, conferido: números, quantidades, cômodos, categorias e itens, e como escrever cada um."""

import json
from ai import conversation
from ai import requests
from data import clean
from data import store
from helpers import dates
from helpers import text
from integrations import gerencia
from integrations import web_pages
from services import enabled
from services import news as news_mod
from services import warranty
import settings
from services import cartao as cartao_m
from services import juntar as juntar_m
from assistant import definitions
from assistant import items as assistant_items


class ErroFerramenta(ValueError):
    pass


def _v(it, taxas) -> float:
    """O valor do item como a tela mostra: o de hoje, com o Valor de hoje ligado; senão, o gravado."""
    return round(_bruto(it, taxas), 2)


def _bruto(it, taxas) -> float:
    """O mesmo, sem arredondar: as somas (do cômodo, da categoria, da busca) somam assim, como a tela (que soma os valores
    e arredonda só o total; antes, somar os já arredondados dava alguns centavos de diferença)."""
    if taxas:
        return enabled.item_hoje(it, taxas)
    try:
        return float(it.get("value") or 0)
    except (TypeError, ValueError):
        return 0.0


def _json(v) -> str:
    return json.dumps(v, ensure_ascii=False, separators=(",", ":"))


def _num(v) -> float:
    try:
        return round(float(v or 0), 2)
    except (TypeError, ValueError):
        return 0.0


def _texto(v, limite, campo, obrig=False, linhas=False) -> str:
    """Um texto pelas regras da tela (clean.text: obrigatório e tamanho); só os detalhes guardam as quebras de linha."""
    if isinstance(v, bool) or (v is not None and not isinstance(v, (str, int, float))):
        raise ErroFerramenta(f"{campo.capitalize()} precisa ser um texto.")
    t = clean.text(v, limite, campo, required=obrig)
    return t if linhas else " ".join(t.split())


def _valor(v):
    if isinstance(v, bool):
        raise ErroFerramenta("Valor inválido: use um número, como 1200 ou 1200.50.")
    return text.parse_value(v)


def _qtd(v) -> str:
    if isinstance(v, bool):
        raise ErroFerramenta("Quantidade inválida: use um número ou um texto curto, como 2 ou 3 pares.")
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return _texto(v, 30, "quantidade") or "1"


def _nomes_comodos(rooms) -> str:
    nomes = [f"{r.get('name') or r['id']} ({r.get('code') or r['id']})" for r in sorted(rooms, key=lambda r: r.get("order", 0))]
    if enabled.bens_enabled() and not any(r.get("kind") == "bens" for r in rooms):
        nomes.append("Bens (casa, terreno, carro)")
    if enabled.consumiveis_enabled() and not any(r.get("kind") == "consumiveis" for r in rooms):
        nomes.append("Consumíveis (o que se gasta)")
    return ", ".join(nomes) or "nenhum (crie um com inventario_novo_comodo)"


def _achar_comodo(v, criar_bens=False):
    """Pelo id, pelo código ou pelo nome (inteiro ou só um pedaço, se for um só). "Bens" é a área do que fica fora de casa:
    com criar_bens, é criada como na tela (o primeiro bem cria a área)."""
    rooms, _ = enabled.visible_data()
    s = str(v if v is not None and not isinstance(v, (dict, list)) else "").strip()
    if not s:
        raise ErroFerramenta(f"Falta o cômodo. Os cômodos: {_nomes_comodos(rooms)}.")
    f = text.fold(s)
    r = (next((r for r in rooms if r["id"] == s), None) or next((r for r in rooms if text.fold(r.get("code") or "") == f), None)
         or next((r for r in rooms if text.fold(r.get("name") or "") == f), None))
    if not r:
        parte = [r for r in rooms if f and f in text.fold(r.get("name") or "")]
        r = parte[0] if len(parte) == 1 else None
    if not r and f in ("bens", "bem", "fora de casa"):
        if not enabled.bens_enabled():
            raise ErroFerramenta("Os bens estão desligados no InventarIA (Mais › Configurações › Opções › Usar bens).")
        r = store.STORE.bens_room()
        if not r and criar_bens:
            return "@bens"  # quem grava cria a área depois de conferir o resto
    if not r and f in ("consumiveis", "consumivel", "consumo"):  # A área do que se gasta
        if not enabled.consumiveis_enabled():
            raise ErroFerramenta("Os consumíveis estão desligados no InventarIA (Mais › Configurações › Opções › Usar consumíveis).")
        r = store.STORE.consumiveis_room()
        if not r and criar_bens:
            return "@consumiveis"
    if not r:
        raise ErroFerramenta(f"Cômodo não encontrado: {s}. Os cômodos: {_nomes_comodos(rooms)}.")
    return r


def _eh_cons(it) -> bool:
    return (store.STORE.room(it.get("room")) or {}).get("kind") == "consumiveis"


def _duracao(v) -> int:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0 or v > 3650 or int(v) != v:
        raise ErroFerramenta("duracao_dias: um número inteiro de dias, de 0 a 3650 (7, 15, 30, 90, 180 ou 365 são os atalhos da tela; qualquer outro número vale).")
    return int(v)


def _embalagem(a) -> dict:
    """IN-R46: a validade e o lote que vieram, como o Store guarda; vazio tira."""
    try:
        return {k: limpa(a[k]) for k, limpa in (("validade", clean.clean_validade), ("lote", clean.clean_lote)) if k in a}
    except settings.ApiError as e:
        raise ErroFerramenta(e.msg) from None


def _sem_valor(x, n=""):
    """Um consumível não tem valor nem quantidade (a IA lê o porquê e manda de novo, com a duração)."""
    v, q = x.get("valor"), str(x.get("quantidade") or "").strip()
    if (isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0) or q not in ("", "1"):
        raise ErroFerramenta(f"{n}Um consumível não tem valor nem quantidade: mande duracao_dias (quanto costuma durar), sem valor e sem quantidade.")


def _achar_categoria(v, cons: bool = False, soltas: list | None = None) -> str:
    cats = store.STORE.cons_cats() if cons else store.STORE.cats()
    s = str(v if v is not None and not isinstance(v, (dict, list, bool)) else "").strip()
    if not s:
        return settings.CONS_OUTROS if cons else "outros"
    f = text.fold(s)
    c = next((c for c in cats if c["id"] == s), None) or next((c for c in cats if text.fold(c["name"]) == f), None)
    if not c:
        parte = [c for c in cats if f and (f in text.fold(c["name"]) or f in c["id"])]
        c = parte[0] if len(parte) == 1 else None
    if not c and soltas is not None:
        # Uma categoria que não existe não trava o cadastro: o item fica em Outros, como na tela quando ninguém escolhe. E a resposta diz qual (entra
        # em soltas)
        soltas.append(" ".join(s.split())[:40])
        return settings.CONS_OUTROS if cons else "outros"
    if not c:
        todas = ", ".join(f"{c['name']} ({c['id']})" for c in cats)
        raise ErroFerramenta(f"Categoria não encontrada: {s}. As categorias{' dos consumíveis' if cons else ''}: {todas}.")
    return c["id"]


def _achar_item(v, arquivados=False):
    s = str(v if v is not None and not isinstance(v, (dict, list, bool)) else "").strip()
    if not s:
        raise ErroFerramenta("Falta o id do item.")
    _, items = enabled.visible_data(arquivados=arquivados)
    low = s.lower()
    it = (next((i for i in items if i.get("id") == s), None) or next((i for i in items if str(i.get("id") or "").lower() == low), None)
          or next((i for i in items if store.STORE.tag(i).lower() == low), None)
          or next((i for i in items if any(j["id"].lower() == low for j in juntar_m.clean_joined(i.get("joined")))), None))  # O id de um que entrou nele
    if not it:
        raise ErroFerramenta(f"Item não encontrado: {s}. Busque o id com inventario_buscar_itens.")
    return it


def _de_antes(it) -> list:
    """Os nomes dos que o Juntar pôs neste item, sem o dele."""
    return [n for n in dict.fromkeys(j["name"] for j in juntar_m.clean_joined(it.get("joined"))) if n and text.fold(n) != text.fold(it.get("name") or "")]


def _nome_comodo(rid) -> str:
    return (store.STORE.room(rid) or {}).get("name") or rid or ""


def _area(room) -> str:
    """"bens" ou "consumiveis" se o cômodo é uma área do sistema (ou o pedido de criar uma: "@bens"); senão ""."""
    if isinstance(room, str):
        return room[1:] if room.startswith("@") else ""
    return (room or {}).get("kind") or ""


def _criar_area(room):
    return store.STORE.create_room({"kind": room[1:]}) if isinstance(room, str) else room


def _zona_ok(room, zona_dada: bool):
    if not zona_dada:
        return
    if not enabled.zones_enabled():
        raise ErroFerramenta("As zonas estão desligadas no InventarIA (Mais › Configurações › Opções › Usar zonas). Mande sem a zona.")
    if _area(room):
        raise ErroFerramenta(("Um bem" if _area(room) == "bens" else "Um consumível") + " não tem zona. Mande sem a zona.")


def _linha(it, cats=None, taxas=None) -> dict:
    """Um item numa lista: o que a IA precisa para falar dele e achá-lo de novo."""
    cats = cats if cats is not None else store.STORE.cat_map()
    out = {"id": it["id"], "codigo": store.STORE.tag(it), "nome": it.get("name") or "", "comodo": _nome_comodo(it.get("room"))}
    if enabled.zones_enabled() and it.get("zone"):
        out["zona"] = it["zone"]
    if _eh_cons(it):  # O que é e para que serve, para achar pelo uso; A duração, sem quantidade e sem valor
        out["categoria"] = store.STORE.cat_of(it)
        out["tipo"] = "consumível"
        if enabled.used_in(it):  # Consumíveis por cômodo
            out["usado_em"] = enabled.used_in_text(it)
        if clean.clean_dur(it.get("dur")):
            out["duracao"], out["duracao_dias"] = dates.dur_text(it.get("dur")), clean.clean_dur(it.get("dur"))
            if dates.dur_until(it):  # Até quando dura
                out["dura_ate"] = dates.dur_until(it)
        if dates.validade_de(it):
            out["validade"] = dates.validade_de(it)
        out["vencimento"] = dict(definitions.VENCE)[definitions.vence_grupo(dates.fim_de(it), news_mod.news_today())]  # o grupo do Vencimento da tela
        d = " ".join(str(it.get("details") or "").split())
        if d:
            out["para_que_serve"] = d[:240]
        if it.get("archived"):
            out["arquivado_em"] = str(it["archived"])[:10]
        g = clean.clean_gosto(it.get("gosto"))
        if g:  # O Amei ou o Odiei, com o porquê
            out["gosto"] = g["v"]
            if g.get("por"):
                out["por_que"] = g["por"]
        return out
    out["categoria"] = cats.get(it.get("cat"), cats.get("outros", "Outros"))
    if str(it.get("qty") or "1") != "1":
        out["quantidade"] = it.get("qty")
    if warranty.warranty_days(it) is not None:  # A Garantia até
        out["garantia_ate"], out["garantia_dias"] = warranty.garantia_ate(it), warranty.warranty_days(it)
    out.update(_prazo(it))
    if it.get("sale"):
        out["a_venda"] = True
        if it["sale"].get("price"):
            out["preco_pedido"] = _num(it["sale"]["price"])
        if it["sale"].get("note"):
            out["observacao_da_venda"] = it["sale"]["note"]
    if it.get("lentTo"):  # Com quem está
        out["emprestado_para"], out["emprestado_desde"] = it["lentTo"], it.get("lentAt") or ""
    out["valor"] = _v(it, taxas)
    if taxas:
        out["valor_gravado"] = _num(it.get("value"))
    return out


def _frase(it) -> str:
    """Uma linha para a resposta de uma gravação: Abajur (SAL-013, Sala de estar, R$ 120, id sal-013)."""
    bits = [store.STORE.tag(it), _nome_comodo(it.get("room"))]
    if enabled.zones_enabled() and it.get("zone"):
        bits.append(f"zona {it['zone']}")
    if _eh_cons(it):  # A duração, sem quantidade e sem valor
        if clean.clean_dur(it.get("dur")):
            bits.append(f"dura {dates.dur_text(it.get('dur'))}" + (f", até {dates.dia_br(dates.dur_until(it))}" if dates.dur_until(it) else ""))
        if dates.validade_de(it):
            bits.append(f"validade {dates.dia_br(dates.validade_de(it))}")
        bits.append(f"id {it['id']}")
        return f"{it.get('name') or ''} ({', '.join(bits)})"
    if str(it.get("qty") or "1") != "1":
        bits.append(f"quantidade {it['qty']}")
    bits += [conversation._money(it.get("value")), f"id {it['id']}"]
    return f"{it.get('name') or ''} ({', '.join(bits)})"


def _quem(pessoa, cliente) -> str | None:
    """Quem fez, como a tela guarda (Cadastrado por, Alterado por): a pessoa que conectou o Claude, ou o cliente."""
    nome = pessoa.get("nome") if isinstance(pessoa, dict) else None
    nome = " ".join(str(nome or "").split()) or " ".join(str(cliente or "").split())
    return nome[:60] or None


def _chegou(v, cons=False) -> str:
    """IN-S01: o dia em que chegou o que foi comprado pela internet; vazio tira."""
    if not warranty.garantia_enabled():
        raise ErroFerramenta(assistant_items.GARANTIA_OFF)
    if cons:
        raise ErroFerramenta("chegou_em vale num item da casa ou num bem.")
    try:
        return clean.clean_arrived(v)
    except settings.ApiError as e:
        raise ErroFerramenta("chegou_em: uma data, AAAA-MM-DD (" + e.msg + ")") from None


def _prazo(it) -> dict:
    """O dia em que chegou e o prazo que vale agora (devolver_ate ou reclamar_defeito_ate)."""
    if not warranty.garantia_enabled() or not it.get("arrived"):
        return {}
    p = warranty.prazo_devolver(it)
    return {"chegou_em": it["arrived"], **({{"devolver": "devolver_ate", "defeito": "reclamar_defeito_ate"}[p[0]]: p[1]} if p else {})}


CARTAO_OFF = ("A Garantia do cartão está desligada. Para usar, ligue em Mais › Configurações › Integrações › GerencIA (ou mudar_opcoes com "
              "garantia_do_cartao).")


def _do_cartao(it) -> dict:
    """IN-P01: a garantia com a do cartão, como a ficha diz: garantia_do_cartao, {cartao, ate, bilhete_emitido, fabricante_ate, aviso?}."""
    c = warranty.cartao_de(it)
    if not c:
        return {}
    falta = warranty.bilhete_falta(it)
    return {"garantia_do_cartao": {
        "cartao": c["nome"], "ate": c["ate"], "bilhete_emitido": bool(c.get("bilhete")), "fabricante_ate": it["warranty"],
        **({"comprado_em": c["em"]} if c.get("em") else {}),
        **({} if c.get("bilhete") else {"aviso": "Só vale com o bilhete: a pessoa emite no site do cartão, antes que dê defeito." if falta
                                        else "A garantia do fabricante acabou: só vale se o bilhete foi emitido antes."}),
        "quem_confirma": "o banco"}}


def _card(a, antes=None, cons=False) -> dict:
    """O card do item com o cartao, o comprado_em e o bilhete_emitido do pedido; {} tira."""
    if not warranty.cartao_on():
        raise ErroFerramenta(CARTAO_OFF)
    if cons:
        raise ErroFerramenta("cartao vale num item da casa ou num bem.")
    tem, antes, cid = gerencia.gerencia_cartoes() or [], antes or {}, (antes or {}).get("id") or ""
    if "cartao" in a:
        n = text.fold(str(a["cartao"] or "").strip())
        if not n:
            return {}
        cabe = [c for c in tem if n in (text.fold(c["nome"]), c["id"].lower())] or [c for c in tem if n in text.fold(c["nome"])]
        if len(cabe) != 1 and not (antes and n in text.fold(antes["nome"])):
            raise ErroFerramenta(("Mais de um cartão com esse nome" if cabe else "Não achei esse cartão com garantia estendida no GerencIA")
                                 + f". Os de agora: {', '.join(c['nome'] for c in cabe or tem) or 'nenhum'}.")
        cid = cabe[0]["id"] if len(cabe) == 1 else cid
    if not cid:
        raise ErroFerramenta("Diga em qual cartão foi a compra (cartao).")
    if "bilhete_emitido" in a and not isinstance(a["bilhete_emitido"], bool):
        raise ErroFerramenta("bilhete_emitido: true ou false.")
    try:
        return cartao_m.limpa({"id": cid, **({"em": a["comprado_em"] and _dia(a["comprado_em"], "comprado_em")} if "comprado_em" in a else {}),
                                 **({"bilhete": a["bilhete_emitido"] and ((antes.get("bilhete") if antes.get("id") == cid else "") or True)}
                                    if "bilhete_emitido" in a else {})}, tem, antes, news_mod.news_today())
    except ValueError as e:
        raise ErroFerramenta(str(e)) from None


def _dia(v, campo: str) -> str:
    """Um dia (AAAA-MM-DD ou DD/MM/AAAA) de um período; "" sem ele."""
    try:
        return clean.clean_warranty(v)
    except settings.ApiError:
        raise ErroFerramenta(f"{campo}: uma data, AAAA-MM-DD.") from None


def _ia_ligada():
    if not requests.ai_enabled():
        raise ErroFerramenta("A IA do InventarIA está desligada (Mais › Configurações › Integrações › Usar IA). Diga isso à pessoa.")


def _ids_itens(v) -> list | None:
    """Os ids (ou códigos) de uma lista, cada um conferido; sem a lista, None."""
    if v is None:
        return None
    if not isinstance(v, list) or not v:
        raise ErroFerramenta("ids: uma lista com os ids ou os códigos dos itens.")
    with store.STORE.lock:
        return list(dict.fromkeys(_achar_item(x)["id"] for x in v))


def _lote_andando(kind) -> dict | None:
    return next((v for v in list(web_pages.WEB_JOBS.values()) if v.get("kind") == kind and v.get("stage") == "busy" and not v.get("cancelled")), None)
