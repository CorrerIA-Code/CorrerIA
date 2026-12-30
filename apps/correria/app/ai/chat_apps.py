"""As telas que aparecem dentro da conversa do Claude (MCP Apps, a extensão io.modelcontextprotocol/ui): a lista de compras, o dia e as
contas, com o círculo de marcar ali mesmo.

Os dados vêm das ferramentas de leitura dos apps, e o toque chama a ferramenta de sempre (economia_comprei, cronologia_marcar_feito…)
pelo mesmo conector, com o mesmo Só ver e a mesma recusa. A página é a chat_app.html, uma só para as três: ela desenha o que vier em
structuredContent."""
import datetime
import os
import time

from integrations import house_assist
from integrations.house_assist import dobrar
from board import house
from board import lines
from board import apps

EXTENSAO = "io.modelcontextprotocol/ui"
TIPO = "text/html;profile=mcp-app"
ENDERECO = "ui://correria/casa.html"
PAGINA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chat_app.html")
DESLIGADAS = "As telas estão desligadas no CorrerIA, em Configurações › MCP. Responda por texto, com as ferramentas de leitura."
DIAS = 7       # as contas dos próximos dias, sem a pessoa dizer quantos
DIAS_MAX = 60
LINHAS = 80    # no texto para a IA; a tela mostra todos
SEMANA = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")
_NAO_REPITA = " A pessoa vê e marca ali: responda em uma frase e não repita os itens."

# nome: (título, descrição, as ferramentas de leitura: basta uma; o que mais aceita)
TELAS = {
    "correria_ver_compras": ("Lista de compras na tela", "Mostra a lista de compras numa tela dentro da conversa, com o preço mais barato de cada item. "
                             "Use quando a pessoa quiser ver a lista ou estiver comprando." + _NAO_REPITA, ("economia_lista",), {}),
    "correria_ver_dia": ("O dia na tela", "Mostra o dia de hoje numa tela dentro da conversa: os compromissos, os remédios, as rotinas e as tarefas "
                         "que vencem hoje ou estão atrasadas. Use quando a pessoa quiser ver o dia dela ou da casa." + _NAO_REPITA,
                         ("cronologia_resumo", "resolvia_resumo"), {}),
    "correria_ver_contas": ("Contas a pagar na tela", "Mostra numa tela dentro da conversa as contas atrasadas e as que vencem nos próximos dias. Use quando "
                            "a pessoa quiser ver o que tem para pagar." + _NAO_REPITA, ("gerencia_contas_a_pagar", "cronologia_resumo"),
                            {"dias": {"type": "integer", "minimum": 1, "maximum": DIAS_MAX, "description": f"Até quantos dias à frente. Sem ele, {DIAS}."}}),
}


def _junta(*partes):
    return " · ".join(str(p) for p in partes if p)


def _acao(pode, nome, **args):
    """O pedido que o toque faz, ou None quando esta conexão não pode (o Só ver, ou a ferramenta que o app não tem)."""
    return {"nome": nome, "args": args} if pode(nome) else None


def _item(nome, detalhe="", feito=False, tom="", valor=None, liga=None, desliga=None, info=False):
    """info: só para ver (um compromisso): fica fora da conta do que falta."""
    it = {"nome": str(nome or "Sem nome"), "detalhe": detalhe, "feito": bool(feito), **({"info": True} if info else {})}
    if tom:
        it["tom"] = tom
    if valor is not None:
        it.update(valor=round(valor, 2), valor_txt=lines._reais(valor))
    if (desliga if feito else liga) is not None:  # sem o pedido de agora, a linha não tem o círculo; sem o de voltar, marca e não desmarca
        it.update(liga=liga, desliga=desliga)
    return it


def _grupos(*pares):
    """[(título, itens, quantos à vista)] → os grupos com alguma coisa."""
    return [{"titulo": t, "itens": itens, "mostra": n} for t, itens, n in pares if itens]


def compras(texto, hoje, pode):
    """O economia_lista, em texto («- 2 × Arroz: …; mais barato no Loja, R$ 5,49; já comprado»). O EconomIA de antes não diz
     o que já foi comprado nem desfaz a compra: vale a data da última, e o que foi marcado não volta."""
    novo = pode("economia_comprei", "desfazer")
    falta, ja = [], []
    for linha in str(texto or "").splitlines():
        m = apps.LISTA_RE.match(linha.strip())
        if not m:
            continue
        nome, resto = (m.group(2) or m.group(3)).strip(), m.group(4)
        b = apps.BARATO_RE.search(resto)
        feito = "já comprado" in [p.strip() for p in resto.split(";")] if novo else f"a última em {hoje:%d/%m/%Y}" in resto
        it = _item((f"{m.group(1)} × " if m.group(1) else "") + nome, _junta(b.group(2), b.group(1).strip()) if b else "", feito,
                   liga=_acao(pode, "economia_comprei", produto=nome), desliga=_acao(pode, "economia_comprei", produto=nome, desfazer=True) if novo else None)
        (ja if feito else falta).append(it)
    return {"titulo": "Lista de compras", "vazio": "A lista está vazia.", "conta": {"falta": "Falta comprar", "tudo": "Tudo comprado"},
            "grupos": _grupos(("Para comprar", falta, 15), ("Já comprado", ja, 3))}


def _do_cronologia(cid, pode):
    return {"liga": _acao(pode, "cronologia_marcar_feito", id=cid), "desliga": _acao(pode, "cronologia_marcar_feito", id=cid, feito=False)}


def _rotina(x, nome, quando, pode):
    """Um remédio ou uma rotina do cronologia_resumo. O pulado só se vê: nem falta, nem foi tomado."""
    s = str(x.get("situacao") or "")
    pulou, feito = s.startswith("pulad"), s.startswith(("tomado", "feita"))
    atrasado = not feito and s.startswith(("atrasad", "de ontem"))
    diz = s if atrasado or pulou or s.startswith("feita em parte") else ""
    return _item(nome, _junta("" if quando == "dia todo" else quando, x.get("dose"), x.get("quem") or x.get("vez_de"), diz), feito,
                 "atrasado" if atrasado else "", **({"info": True} if pulou else _do_cronologia(x.get("id"), pode)))


def dia(cron, reso, hoje, pode):
    """O cronologia_resumo e o resolvia_resumo, em JSON; None no que não veio."""
    c, r = cron or {}, reso or {}
    hoje_c = (c.get("compromissos") or {}).get("hoje") or []
    comp = [_item(e.get("titulo") or "Compromisso", _junta("dia todo" if e.get("dia_todo") else e.get("inicio"), "" if e.get("de") == "casa" else e.get("de"), e.get("local")), info=True)
            for e in hoje_c]
    rem = [_rotina(x, x.get("nome"), x.get("hora"), pode) for x in c.get("remedios_hoje") or []]
    rot = [_rotina(x, x.get("nome"), x.get("quando"), pode) for x in c.get("rotinas_hoje") or []]
    tar = []
    for x in (r.get("atrasadas") or []) + (r.get("vencem_hoje") or []):
        if cron and str(x.get("cronologia") or "").startswith("rotina"):  # a rotina espelhada já está nas Rotinas
            continue
        prazo = str(x.get("prazo") or "")
        tar.append(_item(x.get("texto"), _junta(f"venceu {lines._dia_curto(prazo, hoje)}" if x.get("atrasada") else prazo[11:16], x.get("lista")), False, "atrasado" if x.get("atrasada") else "",
                         liga=_acao(pode, "resolvia_concluir_tarefa", id=x.get("id")), desliga=_acao(pode, "resolvia_concluir_tarefa", id=x.get("id"), concluida=False)))
    return {"titulo": f"Hoje, {SEMANA[hoje.weekday()]} {hoje:%d/%m}", "vazio": "Nada para hoje.", "conta": {"falta": "Falta fazer", "tudo": "Tudo feito"},
            "grupos": _grupos(("Compromissos", comp, 10), ("Remédios", rem, 10), ("Rotinas", rot, 10), ("Tarefas", tar, 10))}


def contas(ger, cron, hoje, dias, pode):
    """O gerencia_contas_a_pagar e as contas do cronologia_resumo, em JSON. As do calendário entram quando o GerencIA não tem a mesma."""
    fim, todas, vistas = hoje + datetime.timedelta(days=dias), [], set()

    def poe(nome, valor, vence, situacao, conta, acoes):
        try:
            v = datetime.date.fromisoformat(str(vence)[:10])
        except ValueError:
            return
        if (dobrar(nome), v) in vistas:
            return
        vistas.add((dobrar(nome), v))
        paga, atrasada = situacao == "paga", situacao == "atrasada"
        if atrasada or hoje <= v <= fim or (paga and v <= fim):
            q = lines._dia_curto(v.isoformat(), hoje)
            todas.append((v, paga, atrasada, _item(nome or "Conta", _junta(f"venceu {q}" if atrasada else f"vence {q}" if not paga else q, conta), paga,
                                                   "atrasado" if atrasada else "hoje" if v == hoje and not paga else "", house_assist._num(valor), **acoes)))

    for x in (ger or {}).get("contas") or []:
        poe(x.get("descricao"), x.get("valor"), x.get("vencimento"), x.get("situacao"), x.get("conta"),
            {"liga": _acao(pode, "gerencia_marcar_pago", id=x.get("id")), "desliga": _acao(pode, "gerencia_marcar_pago", id=x.get("id"), pago=False)})
    for x in (cron or {}).get("contas") or []:
        if not (ger and x.get("origem") == "GerencIA"):
            poe(x.get("nome"), x.get("valor"), x.get("vence"), x.get("situacao"), "", _do_cronologia(x.get("id"), pode))
    todas.sort(key=lambda t: t[0])
    return {"titulo": "Contas a pagar", "vazio": "Nenhuma conta para pagar.", "conta": {"falta": "Falta pagar", "tudo": "Tudo pago", "valor": True},
            "grupos": _grupos(("Atrasadas", [i for _, p, a, i in todas if a], 15), (f"Até {fim:%d/%m}", [i for _, p, a, i in todas if not p and not a], 15),
                              ("Pagas", [i for _, p, a, i in todas if p], 3))}


def em_texto(t):
    """O que vai para a IA: ela responde às perguntas seguintes, e quem usa sem a tela também lê."""
    linhas = [f"{t['titulo']} (na tela da pessoa; não repita)."]
    itens = [(g["titulo"], i) for g in t["grupos"] for i in g["itens"]]
    for g, i in itens[:LINHAS]:
        linhas.append(f"- {g}: {_junta(i['nome'], i.get('valor_txt'), i['detalhe'])}" + (" (feito)" if i["feito"] else ""))
    if len(itens) > LINHAS:
        linhas.append(f"E mais {len(itens) - LINHAS} na tela.")
    return "\n".join(linhas + ([] if itens else [t["vazio"]]) + t["avisos"])


class Telas:
    """O que o mcp.Servidor usa. ferr: as ferramentas dos apps; ligado a chave das Configurações; muda(f), o mcp.muda."""

    nomes, endereco = frozenset(TELAS), ENDERECO

    def __init__(self, ferr, ligado, muda, ao_ler=None, hoje=datetime.date.today):
        self.ferr, self.ligado, self.muda, self.ao_ler, self.hoje = ferr, ligado, muda, ao_ler, hoje
        self.mostra = set()  # as conexões que disseram que mostram telas, no initialize; o app que reabriu esquece, e o Claude continua valendo

    @staticmethod
    def shows(abilities):
        """Quem sabe fazer isto (as capabilities do MCP) mostra as telas?"""
        extensions = abilities.get("extensions") if isinstance(abilities, dict) else None
        ext = extensions.get(EXTENSAO) if isinstance(extensions, dict) else None
        kinds = ext.get("mimeTypes") if isinstance(ext, dict) else None
        return isinstance(ext, dict) and (not kinds or isinstance(kinds, (list, str)) and TIPO in kinds)

    def anunciou(self, params, quem):
        if self.shows(params.get("capabilities")):
            self.mostra.add(quem.get("id"))

    def vale(self, quem):
        """Esta conexão recebe as telas? As que não mostram (o Claude Code, por exemplo) ficam só com as ferramentas. shows: na era sem sessão, o
        que este pedido disse; na outra, o que ela disse no initialize."""
        return bool(self.ligado()) and (quem.get("claude") is True or (quem["shows"] if "shows" in quem else quem.get("id") in self.mostra))

    def lista(self):
        tem = {f["id"] for f in self.ferr.todas()}
        return [{"name": n, "title": f"{titulo} (CorrerIA)", "description": f"CorrerIA: {diz}",
                 "inputSchema": {"type": "object", "properties": campos, "additionalProperties": False},
                 "annotations": {"title": f"{titulo} (CorrerIA)", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
                 "_meta": {"ui": {"resourceUri": ENDERECO}, "ui/resourceUri": ENDERECO}}  # o segundo, para quem lê o jeito de antes
                for n, (titulo, diz, le, campos) in TELAS.items() if tem & set(le)]

    def recursos(self):
        return [{"uri": ENDERECO, "name": "Telas do CorrerIA", "mimeType": TIPO}]

    def recurso(self):
        with open(PAGINA, encoding="utf-8") as f:
            return {"uri": ENDERECO, "mimeType": TIPO, "text": f.read(), "_meta": {"ui": {"prefersBorder": True}}}

    def abrir(self, nome, args, quem):
        """A chamada de uma das telas → o resultado do tools/call."""
        if not self.ligado():
            return {"content": [{"type": "text", "text": DESLIGADAS}], "isError": True}
        todas, avisos, hoje = self.ferr.todas(), [], self.hoje()
        so_ver = quem.get("so_ver") is True

        def pode(fid, campo=None):
            f = self.ferr.achar(fid, todas)
            return bool(f) and not (so_ver and self.muda(f)) and (not campo or campo in (f["entrada"].get("properties") or {}))

        def ler(fid, **a):
            f = self.ferr.achar(fid, todas)
            if not f:
                mudo = self.ferr.mudo(fid)
                if mudo:
                    avisos.append(mudo)
                return None
            texto, erro = self.ferr.usar(f, a, quem.get("pessoa"), quem.get("cliente") or "MCP")
            if erro:
                avisos.append(str(texto))
                return None
            if self.ao_ler:
                self.ao_ler(quem, f)
            return texto

        args = args if isinstance(args, dict) else {}
        pediu = {}
        if nome == "correria_ver_compras":
            texto = ler("economia_lista")
            t = compras(texto, hoje, pode)
        elif nome == "correria_ver_dia":
            c, r = house._json_de(ler("cronologia_resumo")), house._json_de(ler("resolvia_resumo"))
            t = dia(c, r, hoje, pode)
        else:
            dias = args.get("dias")
            dias = min(max(dias, 1), DIAS_MAX) if isinstance(dias, int) and not isinstance(dias, bool) else DIAS
            pediu = {"dias": dias} if dias != DIAS else {}
            g = house._json_de(ler("gerencia_contas_a_pagar", ate=(hoje + datetime.timedelta(days=dias)).isoformat()))
            t = contas(g, house._json_de(ler("cronologia_resumo")), hoje, dias, pode)
        t.update(avisos=list(dict.fromkeys(avisos)), em=int(time.time() * 1000), refaz={"nome": nome, "args": pediu})
        if avisos and not t["grupos"]:  # nada veio: a tela diz o porquê, não que está vazio
            t["vazio"] = ""
        return {"content": [{"type": "text", "text": em_texto(t)}], "structuredContent": t, "isError": False}
