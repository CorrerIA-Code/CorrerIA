"""O que as ferramentas do CorrerIA usam em comum."""

from data import export
from helpers import text
from services import shopping_list
from assistant import schema


class ErroAmbiguo(schema.ErroFerramenta):
    """O nome bate com mais de um item da lista; `candidatos`: os índices deles."""

    def __init__(self, msg, candidatos):
        super().__init__(msg)
        self.candidatos = candidatos


def _texto_arg(a, campo, obrig=True, n=120):
    v = " ".join(str(a.get(campo) or "").split())[:n]
    if obrig and len(text.norm(v)) < 2:
        raise schema.ErroFerramenta(f'Falta "{campo}": o nome do produto, como "Café Pilão 500 g".')
    return v


def _prazo(item):
    dias, _ = shopping_list.ritmo_info(item) if isinstance(item, dict) else (None, None)
    if dias is None:
        return ""
    return "; já deve ter acabado" if dias < 0 else "; deve acabar hoje" if dias == 0 else f"; deve acabar em {dias} dia(s)"


SETOR_DE = {"mercado": "mercados", "farmacia": "farmacias", "farmácia": "farmacias", "petshop": "petshops", "pet shop": "petshops"}
NOME_SETOR = {"mercados": "mercado", "farmacias": "farmácia", "petshops": "pet shop"}


def _aplicar_campos(item, campos):
    for k, v in campos.items():
        if (k == "qtd" and v <= 1) or v is None:  # None: o setor Automático
            item.pop(k, None)
        else:
            item[k] = v


def _link_da_loja(nome, cfg, of):
    """Um endereço da loja, pelo nome: o site dela no app ou o link de um preço dela. None sem nenhum."""
    k = text.norm(nome)
    cats = [c for c in of.get("categorias") or [] if isinstance(c, dict)]
    ids = {r["id"] for c in cats for r in c.get("redes") or [] if isinstance(r, dict) and r.get("id") and text.norm(r.get("nome") or "") == k}
    us = [l.get("site") for c in cats for l in c.get("lojas") or [] if isinstance(l, dict) and l.get("rede") in ids]
    us += [l.get("site") for l in (cfg.get("lojas") or {}).get("adicionar") or [] if isinstance(l, dict) and text.norm(l.get("nome") or "") == k]
    us += [(i.get("links") or {}).get(rid) for i in of.get("lista") or [] if isinstance(i, dict) for rid in sorted(ids)]
    return next((u for u in us if text.url_ok(u)), None)


# ---------- O que só a tela fazia (a auditoria da tela contra as ferramentas) ----------
# Cada uma devolve (texto, mudança); a mudança é {"tipo": "refaz", nome, args}: a página que gravar com a revisão velha roda a
# mesma ferramenta de novo, com os argumentos já resolvidos (os ids), no aplicar_diario.

def _refaz(nome, a, produto):
    return {"tipo": "refaz", "nome": nome, "args": a, "produto": produto}


def _rede_por_nome(cfg, of, loja, so_acompanhadas=True):
    info, acompanha = export.redes_acompanhadas(cfg, of)
    redes = [r for r in info if acompanha(r)] if so_acompanhadas else list(info)
    k = text.norm(loja or "")
    if k in info:
        return k, info[k]["nome"]
    r = next((r for r in redes if text.norm(info[r]["nome"]) == k), None) or next((r for r in redes if k and k in text.norm(info[r]["nome"])), None)
    if not r:
        raise schema.ErroFerramenta((f"Loja não encontrada: {loja}." if str(loja or "").strip() else "Falta a loja.") + " As lojas: " + (", ".join(sorted(info[x]["nome"] for x in redes)[:30]) or "nenhuma") + ".")
    return r, info[r]["nome"]
