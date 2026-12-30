"""Os e-mails do governo no Gmail da casa, com a conta do Google (google_account.py); as contas puras são do gov_rules.py.

De tempos em tempos, lê os e-mails novos dos remetentes escolhidos que chegaram depois de ligar. Só leitura: lá nada muda, nem o «não
lido». Cada um vira uma mensagem na Conversa e um aviso no celular, com o resumo da IA (que lê sem ferramenta nenhuma) ou, sem ela, com o
assunto. O corpo nunca é guardado nem vai para o registro, e nada é lançado sozinho.

Mais duas listas de remetentes: a dos compromissos (agenda), de que a IA tira o dia, a hora e o local para a pessoa pôr na agenda (sem o
dia certo, nada); e a das encomendas (entregas), que junta os vários e-mails da mesma compra numa encomenda só (parcel_rules.py).

As escolhas ficam em /data/emails_gov.json, que entra no backup. O que chegou nos últimos 30 dias, desde quando e o erro ficam em
/data/emails_gov_estado.json, fora dele: num computador novo ou com outra conta do Google, começa dos e-mails que chegarem dali em
diante."""
import base64
import json
import os
import re
import threading
import time
import urllib.parse
from datetime import datetime

from services import email_events
from services import parcel_phrases
from services import parcel_rules
from services import gov_rules
from services import missing_receipt
from integrations import notebook
from integrations.google_account import ErroGoogle
import contextlib
from shared import api_versions

GMAIL = "https://gmail.googleapis.com/gmail/{v}/users/me/messages"
LER = "https://www.googleapis.com/auth/gmail.readonly"
PERMITIR = "Falta permitir o Gmail. Entre com o Google de novo e marque a caixa do Gmail."
DIA = 86400
DIAS = 30  # quanto tempo o que chegou fica guardado
POR_VEZ = 20  # lidos em cada volta; o resto, na do minuto seguinte
PAGINAS = 5  # de 100 e-mails, no máximo, em cada procura
MINUTOS = (15, 10080)  # entre uma procura e outra: de 15 minutos a 7 dias
ESPERAS = (5, 15, 60, 180)  # os minutos até tentar de novo com a rede, o limite ou o Google fora do ar
DE_NOVO, DE_NOVO_ATE = 600, 7200  # o aviso que não saiu: de 10 em 10 minutos, por 2 horas; depois, junto com cada procura
MAX_REMETENTES = 12
DELA = {"SENT", "DRAFT", "CHAT"}  # o que a própria pessoa escreveu
LOJAS_DIAS, LOJAS_LE, MAX_LOJAS = 90, 60, 12  # o Procurar lojas: os e-mails dos últimos dias, quantos lê (só o cabeçalho) e quantas mostra
HORA_RE = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
SEM_IA_DEPOIS = 3  # a IA que não responde: tenta de novo antes de mandar o e-mail só com o assunto


class SemIa(Exception):
    """A IA não respondeu na hora de ler: esse e-mail fica para a volta seguinte."""


class Depois(Exception):
    """A IA segue sem responder. Sem ela não há compromisso: o e-mail fica para a próxima procura, sem segurar os do governo."""


def _numero(v, padrao=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return padrao


def _puro(t):
    """Texto de fora numa mensagem da Conversa: sem os sinais que lá viram link, imagem, título ou negrito."""
    return " ".join(re.sub(r"[*_`#|~\\]", " ", str(t or "")).translate(str.maketrans("[]<>", "()‹›")).split())


def _gmail():
    return api_versions.address("gmail", GMAIL)


def loja_do_dominio(dominio):
    """O domínio da loja, sem o que vem na frente: envios.loja.com.br vira loja.com.br. Assim um remetente só vale para todos os dela."""
    p = dominio.split(".")
    return ".".join(p[-3:] if len(p) > 2 and len(p[-1]) == 2 and len(p[-2]) <= 3 else p[-2:])


def reais(v):
    return "R$ " + f"{v:,.2f}".replace(",", "x").replace(".", ",").replace("x", ".")


def dia_br(iso):
    a, m, d = str(iso)[:10].split("-")
    return f"{d}/{m}/{a}"


def detalhe(it):
    """O valor e a data numa linha: «R$ 830,00, vence em 15/01/2027»; no prazo, «até 15/01/2027»."""
    vence = it.get("vencimento") and dia_br(it["vencimento"])
    if it.get("valor"):
        return reais(it["valor"]) + (f", vence em {vence}" if vence else "")
    return f"até {vence}" if vence else ""


def de_quem(nome, endereco):
    """«Detran (detran.sc.gov.br)»: o nome, cada um escreve o que quer; o domínio é o que o Gmail conferiu."""
    return f"{nome} ({endereco.rpartition('@')[2]})" if nome else endereco


def frase_do_falso(remetente):
    """Quem se diz do remetente e não passou. Sem o assunto e sem o link: o golpe da multa falsa é comum."""
    quem = "se diz do governo" if remetente == gov_rules.GOV or remetente.endswith("." + gov_rules.GOV) else f"diz ser de {remetente}"
    return f"Um e-mail que {quem} não passou na conferência do Gmail. Não abra os links desse e-mail."


def mensagem(it):
    """O que chega na Conversa."""
    if it["tipo"] == "falso":
        return frase_do_falso(it["de"])
    if it["tipo"] == "compromisso":
        return email_events.mensagem(it)
    mais = detalhe(it)
    return "\n".join(x for x in (f"**{it['titulo']}**", f"{it['de']}, {dia_br(it['dia'])}", it["resumo"], mais[:1].upper() + mais[1:], it["onde"]) if x)


def aviso(it):
    """(o título, o texto) do aviso no celular; None no que não passou: o golpe não ganha um aviso. O do compromisso é do email_events.py."""
    if it["tipo"] == "falso":
        return None
    mais = detalhe(it)
    return it["titulo"], f"De {it['de']}." + (f" {mais[:1].upper() + mais[1:]}." if mais else f" {it['resumo']}" if it["resumo"] else "")


class Emails:
    """conta: a google_conta.Conta. ler e gravar: as escolhas. ia, ia_agenda e ia_entrega (pedido): os campos da ESTRUTURA do gov_rules.py, do
    email_events.py e do parcel_rules.py, ou None com a IA desligada. agenda_falta: "" ou o que falta («ia», «cronologia»). has_ai: a IA está ligada? Sem ela, as encomendas saem das
    frases da tabela (parcel_phrases.py).
    chegou(item): põe na Conversa e avisa no celular; se levantar, vai de novo em 10 minutos, só para quem não está em item["foram"]."""

    def __init__(self, conta, estado_arq, ler, gravar, ia, chegou, log=print, agora=time.time, ia_agenda=None, agenda_falta=lambda: "",
                 ia_entrega=None, has_ai=lambda: True):
        self.conta, self.estado_arq, self._ler, self._gravar, self.ia, self.chegou = conta, estado_arq, ler, gravar, ia, chegou
        self.ia_agenda, self.agenda_falta, self.ia_entrega, self.has_ai = ia_agenda, agenda_falta, ia_entrega, has_ai
        self.log, self.agora = log, agora
        self.trava, self.lendo = threading.RLock(), threading.Lock()
        self.achou_nota = {}  # {quem: os ids que o procurar_nota mostrou}; só na memória

    # ---- as escolhas
    def escolhas(self):
        d = self._ler()
        d = d if isinstance(d, dict) else {}
        rem, agenda, entregas = [], [], []
        da_lista = lambda k, sem: d[k] if isinstance(d.get(k), list) else sem  # noqa: E731
        for lista, vem in ((rem, da_lista("remetentes", [gov_rules.GOV])), (agenda, da_lista("agenda", [])), (entregas, da_lista("entregas", []))):
            for r in vem:
                try:
                    r = gov_rules.remetente_valido(r)
                except ValueError:  # um backup mexido à mão
                    continue
                if r not in rem + agenda + entregas:
                    lista.append(r)
        minutos = int(_numero(d.get("minutos"), 60))
        recebe = d.get("recebe") if isinstance(d.get("recebe"), list) else []
        return {"on": d.get("on") is True, "remetentes": rem[:MAX_REMETENTES], "minutos": min(max(minutos, MINUTOS[0]), MINUTOS[1]),
                "recebe": [r for r in recebe if isinstance(r, str) and r][:20], "agenda_on": d.get("agenda_on") is True, "agenda": agenda[:MAX_REMETENTES],
                "entregas_on": d.get("entregas_on") is True, "entregas": entregas[:MAX_REMETENTES],
                "entregas_hora": d["entregas_hora"] if d.get("entregas_hora") == "" or HORA_RE.fullmatch(str(d.get("entregas_hora") or "")) else "08:00"}

    def de_quem(self, e=None):
        """De quem ler agora: os do governo e, com a chave ligada e sem nada faltando, os dos compromissos e os das encomendas."""
        e = e or self.escolhas()
        return (e["remetentes"] + (e["agenda"] if e["agenda_on"] and e["agenda"] and not self.agenda_falta() else [])
                + (e["entregas"] if e["entregas_on"] and e["entregas"] else []))

    def mudar(self, c):
        """Uma escolha da tela: on, remetente, minutos ou recebe; agenda_on e agenda; entregas_on, entregas e entregas_hora ("" não avisa).
        Só valem os e-mails que chegarem depois; das lojas, também os dos últimos dias, para achar o que já está a caminho. Um remetente
        fica numa lista só: a última escolhida."""
        with self.trava:
            e, st, agora = self.escolhas(), self.estado(), self.agora()
            de_antes = agora - parcel_rules.ATRAS * DIA

            def das_lojas(quais):  # a procura seguinte volta ao começo delas; o que já foi lido não se lê de novo
                st["desde"].update({r: de_antes for r in quais})
                st.update(**({"ate": min(st["ate"], de_antes), "ultima": 0} if quais else {}))
            if "on" in c:
                if c["on"] is True and not e["on"]:
                    st.update(desde={r: agora for r in e["remetentes"] + e["agenda"]}, ate=0, ultima=0, novos=0, erro=None, falhas=0, espera=0, mais=False)
                    das_lojas(e["entregas"])
                elif c["on"] is not True:
                    st["desde"] = {}  # um backup de quando estava ligado também recomeça dali em diante
                e["on"] = c["on"] is True
            if "agenda_on" in c:
                e["agenda_on"] = c["agenda_on"] is True
                st["desde"].update({r: agora for r in e["agenda"]})
            if "entregas_on" in c:
                e["entregas_on"] = c["entregas_on"] is True
                das_lojas(e["entregas"] if e["entregas_on"] else [])
            if "entregas_hora" in c:
                if c["entregas_hora"] != "" and not HORA_RE.fullmatch(str(c["entregas_hora"] or "")):
                    raise ValueError("Escolha a hora do aviso.")
                e["entregas_hora"] = c["entregas_hora"]
            for campo, lista in (("remetente", "remetentes"), ("agenda", "agenda"), ("entregas", "entregas")):
                if campo not in c:
                    continue
                r = gov_rules.remetente_valido(c[campo])
                if c.get("marca") is False:
                    e[lista] = [x for x in e[lista] if x != r]
                    st["desde"].pop(r, None)
                elif r not in e[lista]:
                    if len(e[lista]) >= MAX_REMETENTES:
                        raise ValueError(f"São até {MAX_REMETENTES} remetentes. Tire um para pôr outro.")
                    if lista != "remetentes" and r == gov_rules.GOV:  # levaria todos os avisos do governo
                        raise ValueError("Escreva o endereço inteiro do órgão.")
                    for outra in ("remetentes", "agenda", "entregas"):
                        e[outra] = [x for x in e[outra] if x != r]
                    e[lista].append(r)
                    st["desde"][r] = agora
                    das_lojas([r] if lista == "entregas" else [])
            if "minutos" in c:
                n = c["minutos"]
                if not isinstance(n, int) or isinstance(n, bool) or not MINUTOS[0] <= n <= MINUTOS[1]:
                    raise ValueError("Escolha de 15 minutos a 7 dias.")
                e["minutos"] = n
            if "recebe" in c:
                e["recebe"] = [r for r in c["recebe"] if isinstance(r, str) and r][:20] if isinstance(c["recebe"], list) else []
            self._gravar(e)
            self._gravar_estado(st)
            return e

    # ---- o que chegou
    def estado(self):
        """O de agora. O de outra conta do Google não vale: recomeça, sem o que era dela."""
        try:
            with self.trava, open(self.estado_arq, encoding="utf-8") as f:  # a tela lê enquanto o app grava, e o Windows negaria a troca
                d = json.load(f)
        except (OSError, ValueError):
            d = {}
        conta = self.conta.quem()
        if not isinstance(d, dict) or d.get("conta") not in ("", conta):  # "": ligou antes de entrar com o Google
            d = {}
        do_tipo = lambda k, t: d[k] if isinstance(d.get(k), t) else t()  # noqa: E731
        return {"conta": conta, "desde": {k: _numero(v) for k, v in do_tipo("desde", dict).items()}, "vistos": do_tipo("vistos", dict),
                "itens": [i for i in do_tipo("itens", list) if isinstance(i, dict) and i.get("id") and i.get("tipo")], "falsos": do_tipo("falsos", dict),
                "encomendas": [x for x in do_tipo("encomendas", list) if isinstance(x, dict) and x.get("id") and x.get("situacao") in parcel_rules.ORDEM],
                "ate": _numero(d.get("ate")), "ultima": _numero(d.get("ultima")), "erro": d.get("erro") if isinstance(d.get("erro"), dict) else None,
                "falhas": int(_numero(d.get("falhas"))), "novos": int(_numero(d.get("novos"))), "espera": _numero(d.get("espera")), "mais": d.get("mais") is True,
                "sem_frase": {"dia": "", "lojas": {}, **do_tipo("sem_frase", dict)}, "sem_encomenda": {k: int(_numero(v)) for k, v in do_tipo("sem_encomenda", dict).items()}}

    def _gravar_estado(self, st):
        notebook.gravar_so_dono(self.estado_arq, json.dumps(st, ensure_ascii=False))

    def esquecer(self):
        """O Começar do zero: o que chegou e desde quando."""
        with self.trava:
            with contextlib.suppress(OSError):
                os.remove(self.estado_arq)

    def itens(self, falsos=False):
        """Os dos últimos 30 dias, do mais novo para o mais velho; sem os dispensados e, sem o falsos, sem o que não passou."""
        corte = self.agora() - DIAS * DIA
        return sorted((i for i in self.estado()["itens"] if (falsos or i["tipo"] != "falso") and not i.get("dispensado") and _numero(i.get("quando")) >= corte),
                      key=lambda i: -_numero(i.get("quando")))

    def item(self, mid, falso=False):
        it = next((i for i in self.estado()["itens"] if i["id"] == mid and (falso or i["tipo"] != "falso")), None)
        if not it:
            raise ValueError("Esse e-mail não está mais guardado aqui. Ele continua no Gmail.")
        return it

    def _mudar_item(self, mid, **k):
        with self.trava:
            st = self.estado()
            for i in st["itens"]:
                if i["id"] == mid:
                    i.update(k)
            self._gravar_estado(st)

    def dispensar(self, mid, on=True):
        """Sai da lista; o Desfazer (on=False) traz de volta."""
        self.item(mid, True)
        self._mudar_item(mid, dispensado=on is not False)

    # ---- As encomendas
    def hoje(self):
        return datetime.fromtimestamp(self.agora()).date()

    def le_entregas(self):
        e = self.escolhas()
        return e["on"] and e["entregas_on"]

    def encomendas(self):
        """As que estão a caminho e as que chegaram, na ordem da tela."""
        return parcel_rules.visiveis(parcel_rules.arrumar(self.estado()["encomendas"], self.hoje()), self.hoje())

    def mudar_encomenda(self, eid, **k):
        """Muda uma encomenda e a devolve; ValueError quando ela já saiu da lista."""
        with self.trava:
            st = self.estado()
            st["encomendas"] = parcel_rules.arrumar(st["encomendas"], self.hoje())
            x = next((x for x in st["encomendas"] if x["id"] == eid), None)
            if not x:
                raise ValueError("Essa encomenda não está mais na lista.")
            x.update(k)
            self._gravar_estado(st)
            return x

    def avisou_encomendas(self, ids):
        with self.trava:
            st, h = self.estado(), self.hoje().isoformat()
            for x in st["encomendas"]:
                if x["id"] in ids:
                    x["avisou"] = h
            self._gravar_estado(st)

    def lojas(self):
        """O Procurar lojas: [{dominio, nome, n}] de quem mandou e-mails de pedido nos últimos 90 dias, a que mais mandou antes. Lê só o
        cabeçalho (de quem é e se passou na conferência): nada do texto, e nada vai para a IA."""
        if not self.conta.permite(LER):
            raise ErroGoogle(PERMITIR, login=True)
        achadas, usados = {}, set(self.escolhas()["remetentes"] + self.escolhas()["agenda"])
        for mid in self._ids(f"{parcel_phrases.gmail_query()} newer_than:{LOJAS_DIAS}d", 1)[:LOJAS_LE]:
            try:
                msg = self.conta.pedir("GET", f"{_gmail()}/{urllib.parse.quote(mid, safe='')}?format=metadata&metadataHeaders=From&metadataHeaders=Authentication-Results")
            except ErroGoogle as err:
                if err.codigo != 404:
                    raise
                continue
            dominio = gov_rules.dominio_de(msg)
            loja = loja_do_dominio(dominio) if dominio else ""
            if not loja or dominio in gov_rules.DE_TODOS or gov_rules.RE_SO_ORGAO.fullmatch(dominio) or loja in usados:
                continue
            como, nome, _ = gov_rules.quem_mandou(msg, [loja])
            if como == "ok":
                x = achadas.setdefault(loja, {"dominio": loja, "nome": "", "n": 0})
                x.update(nome=x["nome"] or _puro(nome), n=x["n"] + 1)
        return sorted(achadas.values(), key=lambda x: (-x["n"], x["dominio"]))[:MAX_LOJAS]

    # ---- A nota de um item do InventarIA (missing_receipt.py), só quando a pessoa toca lá em Procurar no e-mail
    def procurar_nota(self, quem, nome, loja="", dia=""):
        """[{id, de, assunto, dia, arquivos: [nome]}], o mais provável antes. Só o que passou na conferência do Gmail. Guarda o que `quem`
        achou: o pegar_nota só abre um desses."""
        if not self.conta.permite(LER):
            raise ErroGoogle(PERMITIR, login=True)
        ps, lojas = missing_receipt.palavras(nome), missing_receipt.palavras(loja, 2)
        ids = []
        for q in missing_receipt.consultas(nome, loja, dia):
            ids += [x for x in self._ids(q, 1)[:missing_receipt.MAX_ACHADOS] if x not in ids]
            if len(ids) >= missing_receipt.MAX_LIDOS:
                break
        achados = []
        for mid in ids[:missing_receipt.MAX_LIDOS]:
            msg = self._le_um(mid)
            dominio = gov_rules.dominio_de(msg)
            como, quem_e, ender = gov_rules.quem_mandou(msg, [dominio]) if dominio else ("", "", "")
            if como != "ok" or DELA & set(msg.get("labelIds") or []):
                continue
            anexos, assunto = missing_receipt.arquivos(msg), gov_rules.sem_links(gov_rules.assunto(msg)).strip()
            n = missing_receipt.pontos(assunto, gov_rules.texto(msg), anexos, ps, lojas)
            if n:
                quando = datetime.fromtimestamp(_numero(msg.get("internalDate")) / 1000).date().isoformat()
                achados.append((n, {"id": mid, "de": de_quem(quem_e, ender), "assunto": assunto[:140] or "Sem assunto", "dia": quando, "arquivos": [a["nome"] for a in anexos[:missing_receipt.MAX_ARQUIVOS]]}))
        achados = [x for _, x in sorted(achados, key=lambda x: (-x[0], x[1]["dia"]))[:missing_receipt.MAX_ACHADOS]]
        self.achou_nota[quem] = {x["id"] for x in achados}
        return achados

    def pegar_nota(self, quem, mid):
        """O e-mail que a pessoa escolheu: {loja, dia, texto, arquivos: [{nome, tipo, b64}]}, sem nenhum link."""
        if mid not in self.achou_nota.get(quem, ()):
            raise ValueError("Procure de novo: esse e-mail não está mais na lista.")
        msg = self._le_um(mid)
        if not msg:
            raise ValueError("Esse e-mail não está mais no Gmail.")
        saem, cabe = [], missing_receipt.MAX_BYTES
        for a in missing_receipt.arquivos(msg)[:missing_receipt.MAX_ARQUIVOS]:
            dado = a["dado"] or self.conta.pedir("GET", f"{_gmail()}/{urllib.parse.quote(mid, safe='')}/attachments/{urllib.parse.quote(a['id'], safe='')}").get("data")
            try:
                dado = missing_receipt.abre(dado)
            except ValueError:
                continue
            if missing_receipt.serve(a["tipo"], dado) and len(dado) <= cabe:
                cabe -= len(dado)
                saem.append({"nome": a["nome"], "tipo": a["tipo"], "b64": base64.b64encode(dado).decode()})
        _, nome, ender = gov_rules.quem_mandou(msg, [gov_rules.dominio_de(msg)])
        return {"loja": _puro(nome) or loja_do_dominio(gov_rules.dominio_de(msg)), "de": de_quem(nome, ender), "assunto": gov_rules.sem_links(gov_rules.assunto(msg)).strip()[:140],
                "dia": datetime.fromtimestamp(_numero(msg.get("internalDate")) / 1000).date().isoformat(), "texto": gov_rules.texto(msg).replace("[link]", "").strip(), "arquivos": saem}

    def _le_um(self, mid):
        """Um e-mail inteiro; {} se foi apagado."""
        try:
            return self.conta.pedir("GET", f"{_gmail()}/{urllib.parse.quote(mid, safe='')}?format=full")
        except ErroGoogle as err:
            if err.codigo != 404:
                raise
            return {}

    # ---- pôr na conta ou no calendário, só com o toque da pessoa e o Sim de sempre
    def pedido(self, mid, onde):
        """(o app, a ferramenta, os argumentos) do Pôr nas contas ou do Pôr no calendário; se já foi posto, do Tirar."""
        it = self.item(mid)
        feito = it.get("feito") or {}
        ref = feito.get(onde)
        if onde in feito and not ref:  # o app não disse o id: daqui não dá para tirar, e pôr de novo seria em dobro
            raise ValueError("Já está nas contas. Para tirar, apague o lançamento no GerencIA." if onde == "contas" else
                             f"Já está {'na agenda' if onde == 'agenda' else 'no calendário'}. Para tirar, apague o compromisso no CronologIA.")
        if onde == "contas":
            if ref:
                return "gerencia", "apagar_lancamento", {"id": ref}
            if not it.get("valor"):
                raise ValueError("Esse e-mail não tem um valor para pôr nas contas.")
            return "gerencia", "lancar", {"tipo": "despesa", "descricao": it["titulo"], "valor": it["valor"], "pago": False,
                                          "data": it.get("vencimento") or datetime.fromtimestamp(self.agora()).date().isoformat(),
                                          "obs": f"Do e-mail de {it['de']}, {dia_br(it['dia'])}."}
        if onde not in ("calendario", "agenda"):
            raise ValueError("Escolha as contas ou o calendário.")
        if ref:
            return "cronologia", "apagar_compromisso", {"id": ref}
        if (it["tipo"] == "compromisso") is not (onde == "agenda"):
            raise ValueError("Esse e-mail não tem um compromisso para pôr na agenda." if onde == "agenda" else "O compromisso vai para a agenda.")
        if onde == "agenda":
            return "cronologia", "criar_compromisso", email_events.pedido(it)
        if not it.get("vencimento"):
            raise ValueError("Esse e-mail não tem uma data para pôr no calendário.")
        return "cronologia", "criar_compromisso", {"titulo": it["titulo"], "data": it["vencimento"],
                                                   "notas": "\n".join(x for x in (it["resumo"], f"Do e-mail de {it['de']}, {dia_br(it['dia'])}.") if x)}

    def fez(self, mid, onde, resposta=""):
        """Guarda o id do que foi posto, para o mesmo toque tirar; sem resposta, foi tirado. O app diz «id: …» no fim da primeira linha:
        vale o último dela, porque o título do e-mail, que vem antes, também pode ter um."""
        feito = dict(self.item(mid).get("feito") or {})
        m = re.search(r".*\bid: ?(\S.*?)\.?$", (str(resposta or "").strip().splitlines() or [""])[0])
        if resposta:
            feito[onde] = m[1] if m else ""
        else:
            feito.pop(onde, None)
        self._mudar_item(mid, feito=feito)
        return bool(m)

    # ---- a leitura
    def na_hora(self):
        e, st, agora = self.escolhas(), self.estado(), self.agora()
        if not (e["on"] and self.de_quem(e) and self.conta.permite(LER)) or st["espera"] > agora and st["espera"] - agora <= ESPERAS[-1] * 60:
            return False
        # a que falhou não espera a hora marcada; o relógio que voltou também conta
        return st["mais"] or st["falhas"] > 0 or not 0 <= agora - st["ultima"] < e["minutos"] * 60

    def rodada(self):
        """De minuto em minuto, pelo laço do servidor."""
        if self.na_hora():
            try:
                self.conferir()
            except ErroGoogle:  # a frase já está na tela
                pass
        elif self.escolhas()["on"] and self.lendo.acquire(blocking=False):
            try:
                st, agora = self.estado(), self.agora()
                for i in st["itens"]:
                    if not i.get("avisado") and agora - _numero(i.get("tentou")) >= DE_NOVO and agora - _numero(st["vistos"].get(i["id"])) <= DE_NOVO_ATE:
                        self._avisar(i)
            finally:
                self.lendo.release()

    def conferir(self):
        """Procura e lê os novos (a hora marcada e o Conferir agora). Devolve quantos chegaram; ErroGoogle com a frase para a pessoa."""
        if not self.lendo.acquire(blocking=False):  # a hora marcada e o botão juntos: um só lê
            return 0
        try:
            e, comeco = self.escolhas(), self.agora()
            if not (e["on"] and self.de_quem(e)):
                return 0
            if not self.conta.permite(LER):
                raise ErroGoogle(PERMITIR, login=True)
            n, mais = self._novos(e)
            with self.trava:
                st = self.estado()
                st.update(ultima=self.agora(), novos=n + (st["novos"] if st["mais"] else 0), erro=None, falhas=0, espera=0, mais=mais,
                          ate=st["ate"] if mais else comeco)
                self._gravar_estado(st)
            return n
        except ErroGoogle as err:
            with self.trava:
                st = self.estado()
                st["erro"] = {"texto": str(err), "link": list(err.link) if err.link else None, "login": err.login}
                if err.depois:
                    st["espera"] = self.agora() + ESPERAS[min(st["falhas"], len(ESPERAS) - 1)] * 60
                    st["falhas"] += 1
                else:
                    st.update(ultima=self.agora(), falhas=0, espera=0)
                self._gravar_estado(st)
            raise
        finally:
            self.lendo.release()

    def _novos(self, e):
        agora, rem = self.agora(), self.de_quem(e)
        with self.trava:
            st = self.estado()
            for r in rem:
                st["desde"].setdefault(r, agora)  # um backup trazido para outro computador: dali em diante
            corte = agora - (DIAS + 2) * DIA
            st["itens"] = [i for i in st["itens"] if _numero(i.get("quando")) >= corte]
            st["vistos"] = {k: v for k, v in st["vistos"].items() if _numero(v) >= corte}
            st["falsos"] = {k: v for k, v in st["falsos"].items() if k in e["remetentes"] + e["agenda"] + e["entregas"]}
            st["encomendas"] = parcel_rules.arrumar(st["encomendas"], self.hoje())
            self._gravar_estado(st)
        for i in st["itens"]:
            if not i.get("avisado"):  # o app parou, ou o Home Assistant não respondeu, na hora de avisar
                self._avisar(i)
        inicio = max(agora - DIAS * DIA, min(st["desde"][r] for r in rem), min(st["ate"], agora) - DIA)
        novos = [i for i in reversed(self._ids(gov_rules.busca(rem, inicio))) if i not in st["vistos"]]
        n = faltou = seguidos = 0
        for i in novos[:POR_VEZ]:
            try:
                chegou = self._um(i, rem, st["desde"])
                n, seguidos = n + chegou, 0 if chegou else seguidos
            except Depois:
                pass  # o Google pediu para esperar: a próxima volta continua
            except SemIa:  # os outros não esperam por ele; com dois seguidos, é ela que está fora do ar
                faltou, seguidos = faltou + 1, seguidos + 1
                if seguidos == 2:
                    break
        if faltou:
            raise ErroGoogle("A IA não respondeu agora. O CorrerIA tenta de novo sozinho.", depois=True)
        return n, len(novos) > POR_VEZ

    def _ids(self, q, paginas=PAGINAS):
        """Os ids do que o Gmail achou, do mais novo para o mais velho. O Spam e a Lixeira ficam de fora."""
        ids, pagina = [], ""
        for _ in range(paginas):
            r = self.conta.pedir("GET", _gmail() + "?" + urllib.parse.urlencode({"q": q, "maxResults": 100, **({"pageToken": pagina} if pagina else {})}))
            achados = r.get("messages")
            ids += [str(m["id"]) for m in (achados if isinstance(achados, list) else []) if isinstance(m, dict) and m.get("id")]
            pagina = r.get("nextPageToken")
            if not pagina:
                break
        return list(dict.fromkeys(ids))

    def _um(self, mid, rem, desde):
        """Lê um e-mail e guarda só o que a pessoa vê. 1 se chegou algo para ela."""
        if not self.escolhas()["on"]:
            return 0
        try:
            msg = self.conta.pedir("GET", f"{_gmail()}/{urllib.parse.quote(mid, safe='')}?format=full")
        except ErroGoogle as err:
            if err.codigo != 404:
                raise
            msg = {}  # apagado entre a procura e a leitura
        agora, it = self.agora(), None
        try:
            it = self._item(mid, msg, rem, desde, agora)
        except (SemIa, Depois):
            raise
        except Exception as err:  # um e-mail malfeito não segura os outros
            self.log(f"E-mails do governo: um e-mail não abriu ({type(err).__name__})")
        with self.trava:
            if not self.escolhas()["on"]:  # desligou, ou começou do zero, durante a leitura: nada fica
                return 0
            st, hoje = self.estado(), datetime.fromtimestamp(agora).date().isoformat()
            if it and it["tipo"] == "falso":  # uma linha por dia de cada remetente
                if st["falsos"].get(it["de"]) == hoje:
                    it = None
                else:
                    st["falsos"][it["de"]] = hoje
            st["vistos"][mid] = agora
            if it and it["tipo"] == "encomenda":  # Junta com os outros e-mails da mesma compra; não vai para a Conversa
                mudou = parcel_rules.juntar(st["encomendas"], it, agora)
                self._gravar_estado(st)
                return 1 if mudou else 0
            if it:
                st["itens"].append(it)
            self._gravar_estado(st)
        if it:
            self._avisar(it)
        return 1 if it else 0

    def _item(self, mid, msg, rem, desde, agora):
        """O que fica de um e-mail; None se não é de um dos escolhidos, se é da própria pessoa ou de antes de ligar."""
        if not msg or DELA & set(msg.get("labelIds") or []):
            return None
        quando, dia = _numero(msg.get("internalDate")) / 1000, lambda s: datetime.fromtimestamp(s).date()
        como, nome, de = gov_rules.quem_mandou(msg, rem)
        dele = gov_rules.de_qual(de, rem) if como == "ok" else [de] if como else []
        if not any(quando >= desde.get(r, agora) for r in dele):
            return None
        e = self.escolhas()
        agenda, lojas = set(dele) & set(e["agenda"]), set(dele) & set(e["entregas"])
        if como == "ok" and lojas:
            return self._entrega(mid, msg, de_quem(nome, de), loja_do_dominio(de.rpartition("@")[2]), dia(quando))
        if como != "ok":
            it = {"tipo": "falso", "de": de}
        else:
            it = self._compromisso(msg, de_quem(nome, de), dia(agora)) if agenda else None
            if not it and set(dele) - agenda:  # o do órgão que está nas duas listas (o saude.gov.br, com todo .gov.br marcado) ainda é um aviso
                it, agenda = self._resumo(msg, de_quem(nome, de), dia(agora)), None
        if not it:
            return None
        if agenda:
            it["agenda"] = True
        return {"id": mid, "quando": quando, "dia": dia(quando).isoformat(), **it, "avisado": False}

    def _resumo(self, msg, de, hoje):
        assunto, texto, lido = gov_rules.assunto(msg), "", None
        try:
            texto = gov_rules.texto(msg)
        except Exception as err:  # vai com o assunto
            self.log(f"E-mails do governo: o texto de um e-mail não abriu ({type(err).__name__})")
        try:
            lido = gov_rules.confere(self.ia(gov_rules.instrucoes(de, assunto, texto, hoje)), texto, assunto, hoje)
        except Exception as err:
            self.log(f"E-mails do governo: a IA não resumiu ({type(err).__name__})")
            if self.estado()["falhas"] < SEM_IA_DEPOIS:  # sem ela, o valor e a data se perderiam
                raise SemIa from err
        lido = lido or {"tipo": "aviso", "titulo": "", "resumo": "", "valor": None, "vencimento": ""}
        return {**lido, "titulo": _puro(lido["titulo"]) or _puro(assunto)[:80] or "Sem assunto", "resumo": _puro(lido["resumo"]), "de": _puro(de),
                "assunto": _puro(assunto), "onde": gov_rules.onde_conferir(assunto, texto)}

    def _compromisso(self, msg, de, hoje):
        """O compromisso do e-mail, com o dia certo; None quando não há, ou quando é o mesmo que já foi perguntado (a companhia
        manda a compra, o lembrete e o check-in do mesmo voo)."""
        assunto, texto = gov_rules.assunto(msg), ""
        try:
            texto = gov_rules.texto(msg)
        except Exception as err:  # o assunto também pode dizer o dia
            self.log(f"Compromissos por e-mail: o texto de um e-mail não abriu ({type(err).__name__})")
        try:
            lido = self.ia_agenda(email_events.instrucoes(de, assunto, texto, hoje))
        except Exception as err:
            self.log(f"Compromissos por e-mail: um e-mail não foi lido ({type(err).__name__})")
            if self.estado()["falhas"] < SEM_IA_DEPOIS:
                raise SemIa from err
            raise Depois from err
        c = email_events.confere(lido, texto, assunto, datetime.fromtimestamp(self.agora()))
        site = lambda x: x.rpartition("(")[2]  # noqa: E731
        if not c or any((i.get("data"), i.get("hora")) == (c["data"], c["hora"]) and site(i["de"]) == site(_puro(de)) for i in self.estado()["itens"]):
            return None
        return {"tipo": "compromisso", **c, "titulo": _puro(c["titulo"]) or "Compromisso", "local": _puro(c["local"]), "de": _puro(de), "assunto": _puro(assunto),
                "resumo": "", "valor": None, "vencimento": "", "onde": ""}

    def _entrega(self, mid, msg, de, site, dia):
        """O que o e-mail da loja diz da encomenda; None na propaganda. A IA lê o que tem uma frase conhecida e, até um limite por dia, o que não tem. dia: o do e-mail."""
        assunto, texto = gov_rules.assunto(msg), ""
        try:
            texto = gov_rules.texto(msg)
        except Exception as err:  # o assunto também diz («Seu pedido saiu para entrega»)
            self.log(f"Encomendas: o texto de um e-mail não abriu ({type(err).__name__})")
        known, has_ai = parcel_phrases.mentions(assunto, texto), self.has_ai()
        ask = has_ai and (known or self._may_ask(site))
        try:
            lido = self.ia_entrega(parcel_rules.instrucoes(de, assunto, texto, dia)) if ask else None
        except Exception as err:
            self.log(f"Encomendas: um e-mail não foi lido ({type(err).__name__})")
            if not known:  # um e-mail assim vai uma vez só
                return None
            if self.estado()["falhas"] < SEM_IA_DEPOIS:
                raise SemIa from err
            raise Depois from err
        x = parcel_rules.confere(lido, texto, assunto, dia) if lido else parcel_rules.without_ai(assunto, texto, dia)
        self._count_misses(site, bool(x) or has_ai and (lido is not None or not ask))
        return x and {"tipo": "encomenda", **x, "produto": _puro(x["produto"]), "id": mid, "de": _puro(de), "site": site,
                      "dia": dia.isoformat()}

    def _may_ask(self, site):
        with self.trava:
            st = self.estado()
            may = parcel_rules.may_ask(st["sem_frase"], site, self.hoje().isoformat())
            self._gravar_estado(st)
            return may

    def _count_misses(self, site, settled):
        """Quantos e-mails seguidos desta loja, sem uma IA para conferir, não falaram de encomenda: com muitos, a tela diz. settled: a encomenda veio, ou a IA leu."""
        with self.trava:
            st = self.estado()
            st["sem_encomenda"] = {k: v for k, v in st["sem_encomenda"].items() if k != site} | ({} if settled else {site: st["sem_encomenda"].get(site, 0) + 1})
            self._gravar_estado(st)

    def silent_stores(self):
        """As lojas escolhidas que mandam e-mail e não rendem encomenda, sem uma IA para conferir."""
        chosen = {loja_do_dominio(r.rpartition("@")[2]) for r in self.escolhas()["entregas"]}
        return [s for s in parcel_rules.silent_stores(self.estado()["sem_encomenda"]) if s in chosen]

    def _avisar(self, it):
        foi = True
        try:
            self.chegou(it)
        except Exception as err:  # vai de novo (o rodada)
            self.log(f"E-mails do governo: o aviso não saiu ({type(err).__name__})")
            foi = False
        self._mudar_item(it["id"], avisado=foi, tentou=self.agora(), foram=it.get("foram") or [])

    # ---- a tela
    def publico(self, falsos=False):
        """O que o cartão mostra: nada do corpo de um e-mail. falsos: também o alerta do que não passou (a tela sem a Conversa)."""
        e, st = self.escolhas(), self.estado()
        return {**e, "agenda_falta": self.agenda_falta(), "lojas_mudas": self.silent_stores(), "le": bool(self.de_quem(e)), "permitido": self.conta.permite(LER), "gov": gov_rules.GOV in e["remetentes"], "outros": [r for r in e["remetentes"] if r != gov_rules.GOV],
                "ultima": datetime.fromtimestamp(st["ultima"]).isoformat(timespec="minutes") if st["ultima"] else "", "erro": st["erro"],
                "novos": st["novos"], "lendo": self.lendo.locked(), "itens": [{k: i.get(k) for k in ("id", "tipo", "titulo", "resumo", "de", "dia", "valor", "vencimento", "onde")}
                                                       | {"feito": sorted(i.get("feito") or {})}
                                                       | ({k: i[k] for k in ("data", "hora", "local", "outra")} if i["tipo"] == "compromisso" else {})
                                                       | ({"titulo": "E-mail suspeito", "resumo": frase_do_falso(i["de"]), "de": ""} if i["tipo"] == "falso" else {}) for i in self.itens(falsos)]}
