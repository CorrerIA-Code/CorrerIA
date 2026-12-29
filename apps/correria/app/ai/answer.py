"""Quem responde na Conversa, no WhatsApp e no Telegram, e o Sim que faz a mudança."""
import json
import os
import re
import secrets
import threading
import time
from shared import usage_estimate
from collections import deque
from datetime import datetime, timedelta

from helpers import messengers
from integrations import apps
from integrations import house_assist
from ai import direct
from ai import ai_correria as ia
from ai import openrouter
from ai import openrouter_chat
from ai import provider_apis
from services import rounds
from ai import app_tools, memory, providers
import context
from integrations import home_assistant
from services import config, messages, round_steps
import settings

# O que a IA está fazendo agora em cada conversa da tela («Consultando o InventarIA…»), para a tela mostrar
PASSOS = {}
# O que o último sim fez em cada conversa (por 10 minutos), para o Desfazer
FEITOS = {}
DESFAZER_SEG = 10 * 60


def _pendente_vale(p):
    return isinstance(p, dict) and isinstance(p.get("acoes"), list) and str(p.get("em") or "") >= (datetime.now() - timedelta(seconds=settings.PENDENTE_VALE)).isoformat(timespec="seconds")


def pegar_pendente(chave, mudanca=""):
    """A mudança que espera o "sim" dessa conversa (sai da lista: vale uma resposta só). mudanca: o código da que a pessoa está lendo; se a que
    espera já é outra, ela fica, e aqui não vem nada."""
    with settings.TRAVA:
        c = messages.ler_conversas()
        p = c["pendentes"].get(chave)
        if p is None or (mudanca and p.get("id") and p["id"] != mudanca):
            return None
        c["pendentes"].pop(chave)
        messages._gravar_conversas(c)
    return p["acoes"] if _pendente_vale(p) else None


def guardar_pendente(chave, acoes):
    """Guarda (ou, sem acoes, tira) a mudança que espera o sim. Devolve o código dela (vai no Sim e no Não)."""
    cod = secrets.token_hex(4) if acoes else None
    with settings.TRAVA:
        c = messages.ler_conversas()
        if acoes:
            c["pendentes"][chave] = {"id": cod, "em": settings.agora_iso(), "acoes": acoes}
        else:
            c["pendentes"].pop(chave, None)
        messages._gravar_conversas(c)
    return cod


def pendente_id(chave):
    """O código da mudança que espera o sim agora nessa conversa, ou None."""
    p = messages.ler_conversas()["pendentes"].get(chave)
    return p.get("id") if _pendente_vale(p) else None


# O «Sim» só vale para a mudança que está em cima dele: quando ela já foi trocada por outra, nada é feito
TROCADA = "Essa mudança já foi trocada por outra. Confira a de agora."
NAO_ESPERA = "Essa mudança não espera mais o Sim. Veja como ficou."


# As últimas fotos que cada conversa mandou, para a ferramenta que recebe foto. Só na memória, por 30 minutos: não ficam em disco nem nas
# conversas guardadas. Até MAX_FOTOS, das que chegam juntas (várias na mesma mensagem, o álbum do WhatsApp); a mensagem seguinte com foto é
# outro assunto e troca as de antes.
FOTOS = {}
FOTOS_TRAVA = threading.RLock()  # o webhook e a tela mexem no FOTOS ao mesmo tempo
FOTO_SEG = 30 * 60
MAX_FOTOS = 6
MINI_RE = re.compile(r"^data:image/jpeg;base64,[A-Za-z0-9+/]+=*$")


def guardar_foto(chave, anexo, juntar=False):
    """anexo: uma foto ({tipo, nome, b64}), uma lista delas ou None (tira as fotos da conversa). juntar: junta às de antes
    (a próxima foto do mesmo álbum); sem ele, troca."""
    agora = time.time()
    with FOTOS_TRAVA:
        for k in [k for k, v in list(FOTOS.items()) if agora - v["em"] > FOTO_SEG]:
            FOTOS.pop(k, None)
        novas = [a for a in (anexo if isinstance(anexo, list) else [anexo]) if isinstance(a, dict)]
        if not novas:
            FOTOS.pop(chave, None)
            return
        while len(FOTOS) >= 20 and chave not in FOTOS:
            FOTOS.pop(min(FOTOS, key=lambda k: FOTOS[k]["em"]))
        antes = FOTOS.get(chave)
        lista = (antes["anexos"] if antes and juntar else []) + novas
        FOTOS[chave] = {"em": agora, "anexos": lista[-MAX_FOTOS:], "lido": {}}


def lido_de(chave):
    """O que as ferramentas já leram do arquivo desta conversa ({chamada: texto}); vai embora com o arquivo."""
    v = FOTOS.get(chave)
    return v.setdefault("lido", {}) if v and time.time() - v["em"] <= FOTO_SEG else {}


# O erro de um app, na tela, é a primeira frase dele, sem os ids nem a lista técnica (essa parte é para a IA)
def erro_para_gente(texto):
    t = " ".join(str(texto or "").split())
    t = re.sub(r"\s*\((?:[a-z]+[-_.:])+[a-z0-9_.:|-]*\)", "", t)  # (c-limpeza), (todo.lista:abc)
    m = re.match(r"(.{12,}?[.!?])(?:\s|$)", t)
    t = ia.o_que_fazer((m.group(1) if m else t)[:220].strip())
    return t or "o módulo não aceitou."


def fotos_de(chave):
    """As fotos (e o arquivo) à mão nesta conversa, da mais antiga à mais nova; [] sem nenhuma."""
    v = FOTOS.get(chave)
    return list(v["anexos"]) if v and time.time() - v["em"] <= FOTO_SEG else []


def foto_de(chave):
    """O último arquivo à mão (o que as ferramentas de ler recebem); None sem nenhum."""
    fs = fotos_de(chave)
    return fs[-1] if fs else None


def foto_txt(fotos):
    """O que a IA sabe do arquivo à mão: «foto, foto JPG» ou «3 fotos (foto JPG)»."""
    f = fotos[-1]
    tipo = ia.TIPO_NOME.get(f.get("tipo"), f.get("tipo") or "arquivo")
    return f"{f.get('nome') or 'arquivo'}, {tipo}" if len(fotos) == 1 else f"{len(fotos)} fotos ({tipo})"


NOTA_RE = re.compile(r"\b(nota fiscal|notinha|nota d[aeo] (compra|mercado|supermercado|farmacia|loja|pet ?shop)|cupom fiscal|recibo d[aeo] (compra|mercado))\b")


# Um saldo, crédito, vale ou cupom para usar depois é um benefício, não um lançamento
BENEF_RE = re.compile(r"\b(beneficios?|saldo|creditos?|vale(s| presente| compras?)?|cupo(m|ns)|voucher|gift ?card|cashback|milhas|pontos)\b")


def foto_para_ferramenta(texto, tipo, ultimo=None, recentes=(), ler=False):
    """A foto vai para a IA com as ferramentas (e não para o app que lê fotos com a IA dele) quando algum app tem ferramenta que recebe esse
    tipo e nenhum app lê esse tipo, ou a legenda fala mais do assunto do app da ferramenta (tarefa, lista) do que do app que leria
    (fatura, conta). ler (só na tela): a arquivo_ler daqui lê esse tipo; sem app que receba a foto, ela vai para a IA do mesmo jeito."""
    donos = context.FERR.recebem(tipo) if context.FERR.tem() else set()
    if not donos and not (ler and context.FERR.tem() and tipo in ia.LEITURA["anexo"]):
        return False
    # A nota de compra é dos dois (o gasto no GerencIA e os itens no EconomIA): com o EconomIA lendo a nota, vai para a IA
    if "economia" in donos and NOTA_RE.search(house_assist.dobrar(texto)) and any(f["id"] == "economia_comprei" for f in context.FERR.todas()):
        return True
    # O pedido fala de um benefício (um saldo, um crédito, um vale) e o GerencIA sabe cadastrar e ler o arquivo: vai para a IA com as ferramentas
    # (gerencia_novo_beneficio), não para o leitor de gastos dele
    if "gerencia" in donos and BENEF_RE.search(house_assist.dobrar(texto)) and any(f["id"] == "gerencia_novo_beneficio" for f in context.FERR.todas()):
        return True
    leitor = context.APPS.escolher(texto, ultimo, tipo=tipo)
    if not leitor:
        return True
    melhor = max((context.APPS.pontos(a, texto) for a in context.APPS.lista() if a["app"] in donos), default=0)
    do_leitor = context.APPS.pontos(leitor, texto)
    if melhor > 0 and melhor > do_leitor:
        return True
    if do_leitor > 0:
        return False  # a legenda fala do assunto de quem lê (uma conta, uma fatura): vai para ele
    # Uma legenda que não fala do assunto de quem leria: vai para a IA com as ferramentas, que escolhe o app pelo pedido (ou pergunta). A
    # foto sem legenda vai para quem lê, a não ser que a conversa viesse de outro app que recebe a foto.
    if re.search(r"[a-zà-ú]{3,}", str(texto or "").lower()):
        return True
    return bool(set(recentes) & donos) and leitor["app"] not in set(recentes)


def executar(acoes, pessoa, cliente, chave=None, falhas=None):
    """O "sim": faz cada mudança proposta, pelas ferramentas dos apps. Devolve (texto, nomes dos apps).
     falhas (uma lista): ganha (ação, o erro inteiro do app) de cada mudança que o app recusou."""
    lista, linhas, nomes = context.FERR.todas(), [], []
    feitos = []
    settings.CANAL.feitos = feitos
    # As fotos valem para todas as mudanças deste sim que as pedem (cada cadastro pela foto leva as dele) e saem da conversa só no fim; a que só
    # aceita (anexo_opcional) leva só a primeira vez
    usou_fotos = opcional_usou = False
    for a in acoes:
        if a.get("ferramenta") == ia.LEMBRAR["id"]:  # A lembrança da casa é daqui, não de um app
            try:
                linhas.append(f"- Vou lembrar: {memory.lembrar((a.get('argumentos') or {}).get('fato'), pessoa)}")
            except ValueError as e:
                linhas.append(f"- Não deu: {e}")
            nomes += [] if "CorrerIA" in nomes else ["CorrerIA"]
            continue
        f = context.FERR.achar(str(a.get("ferramenta") or ""), lista)
        if not f:
            mudo, resumo = ia.o_que_fazer(context.FERR.mudo(str(a.get("ferramenta") or "")) or ""), a.get("resumo") or a.get("ferramenta")
            linhas.append(f"- Não deu: {str(resumo).rstrip('. ')}. {mudo}" if mudo else f"- Não deu: {resumo} (o módulo não está mais ligado).")
            continue
        recusa = []
        if chave and chave.startswith("tela:"):
            PASSOS[chave] = f"Fazendo no {f['app']['nome']}…"
        fotos = fotos_de(chave) if chave and f.get("anexo") and not (f.get("anexo_opcional") and opcional_usou) else []
        texto, erro = context.FERR.usar(f, a.get("argumentos") or {}, pessoa, cliente, anexo=fotos or None, recusa=recusa)
        if fotos and not erro:
            usou_fotos = True
            opcional_usou = opcional_usou or bool(f.get("anexo_opcional"))
        if erro:
            linhas.append(f"- Não deu: {str(a.get('resumo') or f['titulo']).rstrip('. ')}. {erro_para_gente(texto)}")
            if falhas is not None and recusa:
                falhas.append((a, texto))
        else:
            # Sem o id que é para a IA; O MCP de fora responde em inglês ou em código: vale o que a pessoa confirmou
            linhas.append(f"- {a.get('resumo') or f['titulo']}" if f["app"].get("mcp") else f"- {ia.sem_ids(texto.splitlines()[0]) if texto else 'feito.'}")
            feitos.append({"ferramenta": f["id"], "argumentos": a.get("argumentos") or {}, "resumo": a.get("resumo") or f["titulo"], "resultado": str(texto or "")[:600]})
            if fotos:
                settings.CANAL.arquivo = True
        if f["app"]["nome"] not in nomes:
            nomes.append(f["app"]["nome"])
        if erro:
            messages.registrar("erro", f["app"]["nome"], texto, canal=next((code for code, name in messengers.NAMES.items() if name == cliente), "tela"))
    if usou_fotos:
        guardar_foto(chave, None)  # as fotos foram para o lugar delas: não vão duas vezes
    ok = all(not x.startswith("- Não deu") for x in linhas)
    return ("Feito!\n" if ok else "") + "\n".join(linhas), nomes


# O tamanho dos últimos pedidos à IA (as letras de cada rodada, quantas ferramentas foram), na memória: o registro e o Uso da IA mostram (o usage_estimate.py é
# igual ao do OdisseIA e conta só as chamadas)
PEDIDOS_IA = deque(maxlen=30)


def anotar_pedido(info):
    """Guarda e registra o que foi para a IA numa pergunta (o info do ia.Agente.responder)."""
    letras = [int(x) for x in (info or {}).get("letras") or []]
    if not letras:
        return
    PEDIDOS_IA.append({"letras": letras, "ferramentas": int(info.get("ferramentas") or 0), "todas": int(info.get("todas") or 0)})
    media = round(sum(letras) / len(letras))
    settings.log(f"IA: {len(letras)} {'rodada' if len(letras) == 1 else 'rodadas'}, {media} letras por rodada (≈ {round(media / 4)} tokens), "
        f"{info.get('ferramentas')} de {info.get('todas')} ferramentas ({', '.join(info.get('apps') or []) or 'só o núcleo'}; {info.get('motivo')})")


def uso_pedido():
    """O tamanho médio dos últimos pedidos à IA, para o Uso da IA: {perguntas, rodadas, letras e tokens por rodada, ferramentas, todas}."""
    lista = list(PEDIDOS_IA)
    if not lista:
        return None
    rodadas = sum(len(p["letras"]) for p in lista)
    letras = sum(sum(p["letras"]) for p in lista) / rodadas
    return {"perguntas": len(lista), "rodadas": round(rodadas / len(lista), 1), "letras": round(letras), "tokens": round(letras / 4),
            "ferramentas": round(sum(p["ferramentas"] for p in lista) / len(lista)), "todas": round(sum(p["todas"] for p in lista) / len(lista))}


VETORES_ARQ = os.path.join(settings.DATA_DIR, "vetores_ferramentas.json")  # Os vetores das ferramentas (o Sentido)


def quem_responde(c=None):
    """Quem responde na Conversa agora: o escolhido, se a chave dele ainda está aqui; senão, a IA do Home Assistant."""
    c = c or config.ler_config()
    q = c["conversa_ia"]
    return q if q == "ha" or c[f"{q}_chave"] else "ha"


def ia_de(c, uso):
    """Quem faz o uso («fotos» ou «pesquisa»): ("claude" | "gemini" | "chatgpt" | "openrouter", "") ou ("ha", a entidade; "" é a padrão).
    Vazia, ou com uma delas sem a chave, é igual à de conversar."""
    v = c[f"ia_{uso}"]
    if v in settings.CHAVE_RE and not c[f"{v}_chave"]:
        v = ""
    if not v:
        q = quem_responde(c)
        return (q, "") if q != "ha" else ("ha", c["ia_entidade"])
    return (v, "") if v in settings.CHAVE_RE else ("ha", v)


def motor_conversa(canal, c=None):
    """O motor da Conversa (o Claude, o Gemini, o ChatGPT ou o OpenRouter direto, com a chave e o modelo daqui) ou None (a IA do Home
    Assistant)."""
    c = c or config.ler_config()
    tipo = (canal if canal in messengers.NAMES or canal == "resumo" else "conversa") + ":"
    q, pq = quem_responde(c), "tavily" if context.TAVILY.ready() else ia_de(c, "pesquisa")[0]
    if q in ("claude", "chatgpt"):
        m = (direct.Claude if q == "claude" else direct.ChatGPT)(c[f"{q}_chave"], c[f"{q}_modelo"], registrar=providers.registrar_direta, log=settings.log, tipo=tipo + q)
        if pq != q:  # Outra IA pesquisa (a internet_pesquisar), não a busca na web desta
            m.busca_web = lambda canal: False
        return m
    if q == "openrouter":
        return openrouter_chat.OpenRouter(c["openrouter_chave"], c["openrouter_modelo"], registrar=providers.registrar_direta, log=settings.log, tipo=tipo + q)
    if q == "gemini":  # As ferramentas pelo sentido (os vetores guardados em /data)
        m = direct.Gemini(c["gemini_chave"], c["gemini_modelo"], registrar=providers.registrar_direta, log=settings.log, tipo=tipo + "gemini",
                          sentido=direct.Sentido(c["gemini_chave"], VETORES_ARQ, log=settings.log, registrar=providers.registrar_direta))
        if pq != "gemini":  # Outra IA pesquisa, pelo pesquisar_internet
            m.pesquisar = None
        return m
    return None


def usa_google(c):
    """A Conversa já usa o Google (a IA do Home Assistant que conversa é do Google ou do Gemini)."""
    return bool(re.search(r"google|gemini", f"{c['ia_entidade']} {home_assistant.nome_da_ia(c)}", re.I))


def sentido_ligado(c):
    """As ferramentas pelo sentido na IA do Home Assistant: só com a chave do Gemini; de início, só se a Conversa
    já usa o Google."""
    return bool(c["gemini_chave"]) and (c["sentido"] if c["sentido"] is not None else usa_google(c))


def sentido_ha(c):
    """O Sentido do caminho da IA do Home Assistant (3 s; os vetores que faltam em segundo plano) ou None."""
    return (direct.Sentido(c["gemini_chave"], VETORES_ARQ, log=settings.log, registrar=providers.registrar_direta, timeout=3, esperar=False)
            if sentido_ligado(c) else None)


class ErroDireto(ia.ErroIA):
    """A IA direta não respondeu; a frase vai para a pessoa como está."""


def agente_responder(hist, pessoa, canal, cliente, info, c=None, **kw):
    """A pergunta pelo motor escolhido. Se ele falhar, o erro volta para a pessoa (ErroDireto): a mensagem não vai por outra IA no lugar. A
    exceção é o limite do dia do OpenRouter, quando a pessoa deixou outra responder; a resposta começa dizendo quem respondeu."""
    c = c or config.ler_config()
    motor = motor_conversa(canal, c)
    if motor:
        try:
            r = context.AGENTE.responder(hist, pessoa, canal, cliente, info=info, motor=motor, **kw)
        except provider_apis.ErroProvedor as e:
            other = openrouter.fallback(c, e)
            if other and not _changed_something(info):
                r = agente_responder(hist, pessoa, canal, cliente, info, dict(c, conversa_ia=other), **kw)
                return dict(r, resposta=f"{fallback_note(other)}\n\n{r['resposta']}")
            raise ErroDireto(direct.frase(e), f"{motor.nome} não respondeu: {e.tecnico}") from e
        settings.CANAL.fontes = motor.fontes
        return r
    return context.AGENTE.responder(hist, pessoa, canal, cliente, info=info, sentido=sentido_ha(c), **kw)


def fallback_note(other):
    return f"{ia.LIMIT_REACHED} Quem respondeu foi {'a' if other == 'ha' else 'o'} {settings.QUEM_RESPONDE[other]}."


def _changed_something(info):
    """A pergunta que parou no limite já tinha feito algo na hora (acender a luz, criar a tarefa)? Então outra IA não a repete."""
    used = {u.get("ferramenta") for u in info.get("usou") or []}
    return any(f["grava"] for f in context.FERR.todas() if f["id"] in used)


def responder_ia(chave, texto, hist, pessoa, canal, cliente, foco=(), mudanca=""):
    """A pergunta pela IA do Home Assistant com as ferramentas dos apps: (resposta, nomes dos apps, espera o sim), ou None sem nenhum app
    com ferramentas ou com a IA fora do ar e um app que responde sozinho. foco: os apps que estão na tela. mudanca: o código da mudança
    que a pessoa está lendo. CANAL.usou ganha as ferramentas da resposta; CANAL.mudanca, o código da que ela propõe."""
    settings.CANAL.usou = settings.CANAL.fontes = settings.CANAL.mudanca = settings.CANAL.telas = None
    pend = pegar_pendente(chave, mudanca)
    if pend:
        if app_tools.SIM_RE.match(texto):
            falhas = []
            feito, nomes = executar(pend, pessoa, cliente, chave, falhas)
            # O que o app recusou volta para a IA, com o erro inteiro, para ela corrigir e propor de novo (uma vez só por mudança); sem conserto,
            # fica o «Não deu» com a frase do app
            de_novo = [(a, e) for a, e in falhas if not a.get("corrigida")]
            if de_novo and context.FERR.tem():
                nota = ("(Eu disse sim. O módulo respondeu:\n" + feito + "\nO erro inteiro de cada mudança que não deu:\n"
                        + "\n".join(f"- {a.get('ferramenta')}({json.dumps(a.get('argumentos') or {}, ensure_ascii=False)}) → {e}" for a, e in de_novo)
                        + "\nCorrija os argumentos pelo que o erro diz e chame de novo só as que não deram; se faltar um dado que só eu sei, "
                          "pergunte uma coisa só. Não repita as que já foram feitas.)")
                info = {}
                try:
                    fotos = fotos_de(chave)
                    r = agente_responder([*hist, {"papel": "eu", "texto": nota}], pessoa, canal, cliente, info,
                                         **({"foto": foto_txt(fotos), "anexo": fotos, "lido": lido_de(chave)} if fotos else {}),
                                         passo=(lambda t: PASSOS.__setitem__(chave, t)) if chave.startswith("tela:") else None,
                                         foco=foco)
                except ia.ErroIA as e:
                    settings.log("IA:", e.tecnico)
                    r = None
                anotar_pedido(info)
                settings.CANAL.usou = ia.usou_curto(info.get("usou"))
                if r and r["pendente"]:
                    for p in r["pendente"]:
                        p["corrigida"] = True
                    settings.CANAL.mudanca = guardar_pendente(chave, r["pendente"])
                    bloco = ia.BLOCO_SIM_RE.search(r["resposta"])
                    return (feito + "\n\nCorrigi o que não deu. " + (bloco.group(0) if bloco else r["resposta"]),
                            sorted(set(nomes) | set(r["apps"])), True)
                if r and r["resposta"] and not r["resposta"].startswith("Não consegui"):
                    return feito + "\n\n" + r["resposta"], nomes, False
            return feito, nomes, False
        if app_tools.NAO_RE.match(texto):
            if app_tools.NAO_SO_RE.match(texto):
                return "Tudo bem, não mudei nada.", [], False
            texto = f"{texto}\n(Não fiz a mudança que você propôs. Refaça pelo que eu disse; se precisar, leia o arquivo de novo.)"
    if not context.FERR.tem():
        return None
    settings.CANAL.tipo = canal if canal in messengers.NAMES else "conversa"
    info = {}
    try:
        fotos = fotos_de(chave)
        r = agente_responder([*hist, {"papel": "eu", "texto": texto}], pessoa, canal, cliente, info,
                             **({"foto": foto_txt(fotos), "anexo": fotos, "lido": lido_de(chave)} if fotos else {}),
                             passo=(lambda t: PASSOS.__setitem__(chave, t)) if chave.startswith("tela:") else None, foco=foco)
    except ia.ErroIA as e:
        anotar_pedido(info)
        settings.log("IA:", e.tecnico)
        # O Claude ou o Gemini direto não tem reserva. Fora do ar, sobrecarregada ou sem cota, a mesma IA não responde pelo app: diz logo. Só a
        # frase; o que o provedor disse fica no registro e no Uso da IA
        passageiro = isinstance(e, ErroDireto) or apps.erro_cru(e.tecnico) or usage_estimate.resultado(e.tecnico) == "cota"
        if not passageiro and any(a["rota"] for a in context.APPS.lista()):
            return None
        return str(e), [], False
    anotar_pedido(info)
    settings.CANAL.usou = ia.usou_curto(info.get("usou"))
    if r["pendente"]:
        settings.CANAL.mudanca = guardar_pendente(chave, r["pendente"])
    if r.get("fotos_usadas"):
        guardar_foto(chave, None)  # A criação feita na hora levou as fotos: não vão duas vezes
    if r.get("arquivo"):
        settings.CANAL.arquivo = True  # A resposta usou o arquivo da conversa: a tela mostra qual
    feitos = [x for x in r.get("feitos") or [] if not x.get("erro")]
    if feitos:  # A casa fez na hora, sem o sim: o Desfazer vale como depois de um sim
        settings.CANAL.feitos = [{k: x[k] for k in ("ferramenta", "argumentos", "resumo", "resultado")} for x in feitos]
    settings.CANAL.telas = r.get("telas")
    return r["resposta"], r["apps"], bool(r["pendente"])


def responder_pergunta(texto, pessoa, numero=None, confirmar=None, mudanca=""):
    """A pergunta do WhatsApp ou do Telegram (o numero diz qual), pela IA com as ferramentas ou, sem elas, pelo app do assunto que responde com a IA dele: (resposta, app).
    confirmar (uma lista) ganha True quando a resposta espera o «sim» e vai com os botões."""
    settings.CANAL.usou = None
    (canal, cliente), chave = messages.channel_of(numero), messages.conversation_key(numero or "")
    hist = messages.historico(numero) if numero else []
    rd = round_steps.RONDAS_ATIVAS.get(chave) if numero else None
    if rd:  # No meio de uma ronda por aqui, a resposta é da etapa (como na tela)
        hist = [*hist, {"papel": "eu", "texto": rounds.contexto(rd["id"], rd["etapas"][rd["i"]], rd["onde"])}]
    foco = {rounds.etapa_de(rd["id"], rd["etapas"][rd["i"]])["app"]} if rd else ()
    r = responder_ia(chave, texto, hist, pessoa, canal, cliente, foco=foco, mudanca=mudanca)
    if r is not None:
        if confirmar is not None and r[2]:
            confirmar.append(True)
        return r[0], {"app": "_ia", "nome": ", ".join(r[1]) or "CorrerIA"}
    app = context.APPS.escolher(texto, messages.ultimo_app(numero) if numero else None)
    if not app:
        return app_tools.SEM_APP, None
    try:
        return context.APPS.perguntar(app, texto, hist, pessoa), app  # o canal «whatsapp» do contrato vale para os dois: o módulo só separa a mensagem da tela
    except apps.ErroApp as e:
        messages.registrar("erro", app["nome"], str(e), canal=canal)
        settings.log("CorrerIA:", e)
        return f"Não consegui falar com o {app['nome']} agora. Tente de novo daqui a pouco.", app


def sim_nao():
    """O Sim e o Não em botões. Com o código da mudança, para o de uma mensagem antiga não confirmar outra."""
    cod = getattr(settings.CANAL, "mudanca", None)
    return tuple((i + (f":{cod}" if cod else ""), t) for i, t in (("sim", "Sim"), ("nao", "Não")))
