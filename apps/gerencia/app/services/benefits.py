"""Os benefícios: ler com IA, procurar de todos e procurar sozinho."""
import json
import os
import re
import threading
import time
from datetime import date, datetime

from integrations import avisos
from services import beneficios
from services import calc
from services import milhas
from ai import prompts, reading, requests, usage
from data import store
from integrations import home_assistant
from services import investment_offers, savings_tips
import settings
from shared import arquivos


def beneficios_ler(corpo):
    """Um print, uma foto, um PDF, um texto ou o endereço da página oficial: a IA lista os benefícios para a tela conferir.
    Da página e do texto, só fica o que está escrito lá (beneficios.limpar)."""
    origem = str(corpo.get("origem") or "")[:60]
    d, texto, arquivos, url = reading._fonte_ia(corpo, "Benefícios", vazio=bool(origem))
    de = beneficios.nome_origem(d, origem)
    # Sem print, texto nem página, só a conta (o banco e o nível) ou o fixo: o que a IA sabe dele, para conferir
    memoria = not texto and not arquivos
    if memoria and not de:
        raise ValueError("Envie um print, uma foto ou um PDF, ou cole o texto ou o endereço da página.")
    fixo = next((r for r in d.get("recorrencias") or [] if origem.startswith("fixo:") and r.get("id") == origem[5:]), None)
    preco = calc.mensal_recorrencia(fixo) if fixo else 0  # o plano de agora: a IA só traz os mais caros
    conferir = texto if not arquivos else ""  # do print e da foto não há texto para conferir
    opcoes = [] if origem else beneficios.origens(d)  # Sem De onde vêm, a IA diz de qual conta ou fixo vem cada um
    validas = {c for c, _ in opcoes}
    if settings.IA_MOCK:
        time.sleep(0.3)
        usage.registrar_uso("beneficios", "ai_task.simulada", 1500, 400, len(arquivos), 0.3, "ok")
        dados = beneficios.simulados(beneficios.EXEMPLO_MEMORIA if memoria else texto if not arquivos else beneficios.EXEMPLO_ANEXO)
    else:
        mandar = beneficios.trechos(texto) if url else texto[:14000]
        instr = beneficios.prompt(de, url, mandar, bool(arquivos), preco, memoria=memoria, conta=origem.startswith("conta:"), opcoes=opcoes)
        try:
            # Sem print, texto nem página, pesquisa no site oficial de hoje, pela IA Para pesquisar na internet
            dados = reading.ia_tarefa(d, "beneficios", "GerencIA: ler benefícios", instr, arquivos, uso="pesquisa" if memoria else None)
        except home_assistant.ErroHA as e:
            # IA que não aceita PDF: tenta de novo só com o texto tirado do arquivo
            extra = prompts.pdf_texto(arquivos[0][0]) if arquivos and arquivos[0][1] == "application/pdf" else ""
            if not extra:
                raise ValueError(str(e)) from None
            conferir = (texto + "\n" + extra).strip()
            try:
                dados = reading.ia_tarefa(d, "beneficios", "GerencIA: ler benefícios", beneficios.prompt(de, "", conferir[:14000], preco=preco, conta=origem.startswith("conta:"), opcoes=opcoes))
            except home_assistant.ErroHA as e2:
                raise ValueError(str(e2)) from None
    parsed = prompts.extrair_json(dados)
    itens, recusados = beneficios.limpar(parsed, conferir or None, validas)
    metas, recusadas = beneficios.limpar_metas(parsed, conferir or None, validas)
    # Numa conta, o próximo nível e quanto pede (a mesma condição não vem de novo como oportunidade)
    prox = beneficios.limpar_proximo(parsed, conferir or None) if origem.startswith("conta:") else None
    if prox:
        metas = [m for m in metas if not (m["tipo"] == "investido" and abs(m["valor"] - prox["valor"]) < 0.01)]
    # O nível que a pessoa já tem (e o que ele pede para continuar nele) não é oportunidade, nem próximo nível
    ja = beneficios.niveis_da_conta(d, origem)
    metas = [m for m in metas if not beneficios.do_nivel_atual(m["ganha"], ja)]
    if prox and beneficios.do_nivel_atual(prox["nivel"], beneficios.niveis_da_conta(d, origem, so_conta=True)):
        prox = None
    if not itens and not metas and not prox:
        if memoria:
            raise ValueError(f"A IA não sabe os benefícios de {de}. Mande um print ou a página deles.")
        raise ValueError("A IA citou benefícios que não estão escritos " + ("na página" if url else "no texto") + ", então o app ignorou."
                         if recusados or recusadas else "A IA não achou benefícios nem oportunidades aqui.")
    if not settings.IA_MOCK:
        _conferir_sites(itens)
    if not origem:
        beneficios.dar_origens(d, itens, metas)
    r = {"beneficios": itens, "oportunidades": metas, "recusados": recusados + recusadas, "origem": origem}
    if prox:
        r["proximo"] = prox
    if memoria:
        r["memoria"] = True  # do que a IA sabe, sem fonte: a tela pede para conferir
    return r


def _site_abre(url):
    try:
        with investment_offers._abrir_url(url, timeout=6) as r:
            return r.status < 400
    except Exception:  # noqa: BLE001
        return False


def _conferir_sites(itens):
    """O site que a IA disse para cada benefício só fica se abrir (a IA pode inventar um endereço); em paralelo."""
    com = [x for x in itens if x.get("url")]
    if not com:
        return
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=6) as ex:
        for x, ok in zip(com, ex.map(lambda y: _site_abre(y["url"]), com)):
            if not ok:
                del x["url"]


def beneficios_explicar(corpo):
    """O que é um benefício já cadastrado e o site oficial dele (Explicar com IA, no formulário)."""
    d = store.ler()
    if not usage.ia_ligada(d):
        raise ValueError("A IA está desligada. Para usar, ligue em Mais › Configurações › Integrações.")
    nome = str(corpo.get("nome") or "").strip()[:60]
    if not nome:
        raise ValueError("Dê um nome ao benefício.")
    de = beneficios.nome_origem(d, str(corpo.get("origem") or "")[:60])
    if not settings.IA_MOCK and not savings_tips.ia_disponivel(d):
        raise ValueError(settings.SEM_IA + " Veja como configurar em Mais › Configurações › Integrações › IA.")

    def pedir(pesquisar):
        if settings.IA_MOCK:
            usage.registrar_uso("beneficios", "ai_task.simulada", 300, 80, 0, 0.1, "ok")
            return beneficios.sobre(beneficios.explicado_simulado(nome))
        dados = reading.ia_tarefa(d, "beneficios", "GerencIA: explicar benefício", beneficios.prompt_explicar(nome, de, pesquisar=pesquisar),
                          uso="pesquisa" if pesquisar else "conversa")
        return beneficios.sobre(prompts.extrair_json(dados))
    # Primeiro pesquisando na internet; sem achar, ou com a IA de pesquisar fora do ar (outra que a de conversar), pelo que a IA de conversar sabe
    try:
        r = pedir(True)
    except home_assistant.ErroHA as e:
        if settings.IA_MOCK or requests.ia_ent(d, "pesquisa") == requests.ia_ent(d, "conversa"):
            raise ValueError(str(e)) from None
        r = {}
    if not r.get("descricao"):
        try:
            r = pedir(False)
        except home_assistant.ErroHA as e:
            raise ValueError(str(e)) from None
    if not r.get("descricao"):
        raise ValueError(f"A IA não sabe o que é {nome}.")
    if r.get("url") and not settings.IA_MOCK and not _site_abre(r["url"]):
        del r["url"]
    return r


# ---------- Procurar de todos (Benefícios de Cartões e Benefícios Gerais) ----------
# Um lote por vez, em segundo plano: o
# beneficios_ler({"origem"}) de cada conta ou fixo, o mesmo do Identificar (o que a IA sabe dele). O que ela acha fica para
# conferir no banco (o `achados`, fora do Exportar e dos backups da pasta share) até a pessoa cadastrar ou descartar.
LOTE_BEN_GRUPOS = ("cartoes", "gerais", "metas")  # metas: o Para ganhar mais (todas as contas e os fixos)
LOTE_BEN_SEGUIDAS = 3  # três falhas da IA seguidas param o lote (a IA fora do ar)
RE_ORIGEM_BEN = re.compile(r"^(conta|fixo):\S{1,60}$")
_trava_lote_ben = threading.Lock()
_trava_achados = threading.Lock()
LOTE_BEN = {}  # o lote de agora, ou o último: grupo, total, feitos, achou, sem, falhou, atual, andando, erro, fim


def contas_com_cartao(d):
    """As origens (conta:<id>) das contas com cartão de crédito."""
    return {"conta:" + str(c["id"]) for bc in d.get("bancos") or [] if isinstance(bc, dict)
            for c in bc.get("contas") or [] if isinstance(c, dict) and c.get("id") and c.get("cartao")}


def origens_lote(d, grupo):
    """As origens de um grupo, [(código, nome)]: cartoes, as contas com cartão; gerais, as contas sem cartão e os fixos; metas, todas."""
    if grupo == "metas":
        return beneficios.origens(d)
    com = contas_com_cartao(d)
    return [(c, n) for c, n in beneficios.origens(d) if (c in com) == (grupo == "cartoes")]


def achados_ler():
    try:
        a = store.BANCO.ler("achados")
    except (OSError, ValueError):
        a = {}
    return {k: v for k, v in a.items() if RE_ORIGEM_BEN.match(str(k)) and isinstance(v, dict)} if isinstance(a, dict) else {}


def _achados_mudar(f):
    with _trava_achados:
        a = achados_ler()
        f(a)
        store.BANCO.gravar("achados", a)


def lote_ben_estado():
    with _trava_lote_ben:
        lote = {k: v for k, v in LOTE_BEN.items() if k != "parar"} or None
    return {"lote": lote, "achados": achados_ler()}


def lote_ben_comecar(corpo):
    """{grupo: cartoes|gerais|metas, origens?: [conta:… | fixo:…]}: sem origens, os que ainda não têm benefício (nas metas,
    oportunidade) nem achado."""
    d = store.ler()
    if not usage.ia_ligada(d):
        raise ValueError("Ligue o Usar IA em Mais › Configurações › Integrações.")
    grupo = corpo.get("grupo")
    if grupo not in LOTE_BEN_GRUPOS:
        raise ValueError("O grupo é cartoes, gerais ou metas.")
    todas = origens_lote(d, grupo)
    if not todas:
        raise ValueError({"cartoes": "Nenhuma conta com cartão.", "metas": "Nenhuma conta nem fixo."}.get(grupo, "Nenhum fixo nem conta sem cartão."))
    pedidas = corpo.get("origens")
    if pedidas is None:
        tem = {str(b.get("origem")) for b in d.get("metas" if grupo == "metas" else "beneficios") or [] if isinstance(b, dict) and b.get("origem")}
        achados = achados_ler()
        lista = [(c, n) for c, n in todas if c not in tem and c not in achados]
        if not lista:
            raise ValueError({"cartoes": "Todos os cartões já têm benefícios.", "metas": "Todos já têm oportunidades."}.get(grupo, "Todos já têm benefícios."))
    else:
        if not isinstance(pedidas, list) or not all(isinstance(x, str) for x in pedidas):
            raise ValueError("Mande as contas e os fixos numa lista.")
        quer = set(pedidas)
        lista = [(c, n) for c, n in todas if c in quer]
        if not lista:
            raise ValueError("Escolha pelo menos um.")
    with _trava_lote_ben:  # um lote por vez: um segundo toque acompanha o que já anda
        if not LOTE_BEN.get("andando"):
            LOTE_BEN.clear()
            LOTE_BEN.update(grupo=grupo, total=len(lista), feitos=0, achou=0, sem=0, falhou=0, atual="", andando=True,
                            erro="", parar=False)
            threading.Thread(target=_lote_ben_rodar, args=(lista,), daemon=True).start()
    return lote_ben_estado()


def lote_ben_parar():
    with _trava_lote_ben:
        if LOTE_BEN.get("andando"):
            LOTE_BEN["parar"] = True
    return lote_ben_estado()


def _lote_ben_rodar(lista, auto=False):
    seguidas, erro, ultimo, novos = 0, "", "", []
    for cod, nome in lista:
        with _trava_lote_ben:
            if LOTE_BEN.get("parar"):
                break
            LOTE_BEN["atual"] = nome
        if not usage.ia_ligada():
            erro = "A IA foi desligada."
            break
        try:
            r = beneficios_ler({"origem": cod})
            r.update(nome=nome, em=settings.agora_iso())
            if auto and not ben_novos(store.ler(), cod, r):
                conta = "iguais"  # A busca sozinha achou só o que já está cadastrado: nada para conferir
            else:
                if auto:
                    ns = ben_novos(store.ler(), cod, r, achados_ler().get(cod))
                    if ns:
                        novos.append((nome, ns))
                _achados_mudar(lambda a, cod=cod, r=r: a.__setitem__(cod, r))
                conta = "achou"
        except ValueError as e:  # a IA não sabe os benefícios dele: segue para o próximo
            conta, ultimo = ("sem" if str(e).startswith("A IA não sabe") else "falhou"), str(e)
        except Exception as e:  # noqa: BLE001
            settings.log("Erro no lote de benefícios", cod, e)
            conta, ultimo = "falhou", "A IA não respondeu."
        seguidas = seguidas + 1 if conta == "falhou" else 0
        with _trava_lote_ben:
            LOTE_BEN[conta] = LOTE_BEN.get(conta, 0) + 1
            LOTE_BEN["feitos"] += 1
        if seguidas >= LOTE_BEN_SEGUIDAS:
            erro = ultimo
            break
    try:
        if auto:
            ben_auto_fim(novos)  # O aviso sai antes do fim; quem espera o lote acabar já encontra o aviso enviado
    finally:
        with _trava_lote_ben:
            LOTE_BEN.update(andando=False, atual="", fim=settings.agora_iso(), erro=erro)


# ---------- O Procurar sozinho dos benefícios ----------
# Com a
# chave em Configurações › Opções › Benefícios e a IA ligada, no Horário (ben_hora), a cada tantos dias (ben_dias,
# contando da última vez), o Procurar de todos dos dois grupos roda sozinho. Só fica para conferir a conta ou o fixo com
# algo que ainda não está cadastrado; o que é novo de verdade (nem cadastrado, nem no achado de antes, ainda por conferir)
# vai para os celulares de Quem recebe (ben_para). O dia da última vez fica em BEN_AUTO_ARQ, marcado antes de começar.
BEN_AUTO_ARQ = os.path.join(settings.DATA_DIR, "beneficios_auto.json")


def ben_auto_ler():
    try:
        c = arquivos.ler_json(BEN_AUTO_ARQ)
    except (OSError, ValueError):
        return {}
    return c if isinstance(c, dict) else {}


def _ben_auto_gravar(c):
    os.makedirs(settings.DATA_DIR, exist_ok=True)
    arquivos.gravar(BEN_AUTO_ARQ, json.dumps(c, ensure_ascii=False, indent=1))


def _nome_ben(t):
    return calc._sem_acento(str(t or "")).lower().strip()


def ben_novos(d, cod, r, antes=None):
    """Os nomes do que a IA achou numa conta ou num fixo que ainda não está cadastrado nele: os benefícios (o mesmo nome,
    sem acento nem maiúsculas, como o blerResposta da tela) e as oportunidades (o mesmo tipo e o mesmo valor). Com antes
    (o achado ainda por conferir), também sem o que já estava nele."""
    tem = {_nome_ben(b.get("nome")) for b in d.get("beneficios") or [] if isinstance(b, dict) and str(b.get("origem") or "") == cod}
    metas = {(m.get("tipo"), round(calc.num(m.get("valor")), 2)) for m in d.get("metas") or []
             if isinstance(m, dict) and str(m.get("origem") or "") == cod}
    if isinstance(antes, dict):
        tem |= {_nome_ben(x.get("nome")) for x in antes.get("beneficios") or [] if isinstance(x, dict)}
        metas |= {(x.get("tipo"), round(calc.num(x.get("valor")), 2)) for x in antes.get("oportunidades") or [] if isinstance(x, dict)}
    saida = [str(x.get("nome")) for x in r.get("beneficios") or [] if isinstance(x, dict) and x.get("nome") and _nome_ben(x.get("nome")) not in tem]
    saida += [str(x.get("ganha") or x.get("tipo")) for x in r.get("oportunidades") or []
              if isinstance(x, dict) and (x.get("tipo"), round(calc.num(x.get("valor")), 2)) not in metas]
    return list(dict.fromkeys(saida))


def linha_ben(nome, novos):
    """«Cartão Rex · Ana: Sala VIP, Frete grátis e mais 2»."""
    mais = f" e mais {len(novos) - 3}" if len(novos) > 3 else ""
    return f"{nome}: {', '.join(novos[:3])}{mais}"


def ben_auto_vez(d, agora=None):
    """Na rotina de minuto em minuto: está na hora do Procurar sozinho? Começa o lote (em segundo plano) e devolve True."""
    aj = d["ajustes"]
    agora = agora or datetime.now()
    if aj.get("ben_auto") is not True or not usage.ia_ligada(d):
        return False
    h, m = (int(x) for x in aj["ben_hora"].split(":"))
    if (agora.hour, agora.minute) < (h, m):
        return False
    try:
        if (agora.date() - date.fromisoformat(str(ben_auto_ler().get("dia")))).days < aj["ben_dias"]:
            return False
    except ValueError:
        pass  # nunca procurou: hoje
    lista = origens_lote(d, "cartoes") + origens_lote(d, "gerais")
    if not lista:
        return False
    with _trava_lote_ben:
        if LOTE_BEN.get("andando"):
            return False  # um lote da tela andando: tenta de novo no minuto seguinte
        _ben_auto_gravar({"dia": agora.date().isoformat(), "em": settings.agora_iso()})
        LOTE_BEN.clear()
        LOTE_BEN.update(grupo="todos", total=len(lista), feitos=0, achou=0, sem=0, falhou=0, iguais=0, atual="", andando=True,
                        erro="", parar=False, auto=True)
        threading.Thread(target=_lote_ben_rodar, args=(lista, True), daemon=True).start()
    return True


def ben_auto_fim(novos):
    """O fim do Procurar sozinho: anota quantos novos e avisa Quem recebe. Devolve quantos celulares receberam."""
    c = ben_auto_ler()
    c.update(fim=settings.agora_iso(), novos=sum(len(n) for _, n in novos))
    _ben_auto_gravar(c)
    if not novos:
        return 0
    try:
        alvos = investment_offers._celulares_de(store.ler()["ajustes"].get("ben_para"))
    except Exception as e:  # noqa: BLE001
        settings.log("Benefícios, o aviso:", e)
        return 0
    texto = avisos.texto_beneficios([linha_ben(n, ns) for n, ns in novos], c["novos"])
    return savings_tips.AVISOS.enviar(alvos, texto, "gerencia-beneficios", grupo="gerencia-beneficios", canal="Benefícios",
                         caminho="/beneficios") if alvos else 0


def achado_tirar(corpo):
    """Cadastrou ou descartou o que o lote achou de uma conta ou fixo: sai da lista para conferir."""
    o = str(corpo.get("origem") or "")
    if not RE_ORIGEM_BEN.match(o):
        raise ValueError("Diga a conta ou o fixo (origem).")
    _achados_mudar(lambda a: a.pop(o, None))
    return lote_ben_estado()


def milhas_ler(corpo):
    """Milhas: um print ou uma foto da conta do programa (saldo, nível, qualificáveis, o que vence), um texto ou a página oficial (benefícios do
    nível, o próximo nível, como trocar, a tabela de resgate). Da página e do texto, só fica o que está escrito lá (milhas.limpar); a tela põe o
    que veio no formulário para a pessoa conferir e salvar."""
    d, texto, arquivos, url = reading._fonte_ia(corpo, "Milhas")
    programa, nivel = str(corpo.get("programa") or "")[:40], str(corpo.get("nivel") or "")[:30]
    conferir = texto if not arquivos else ""
    if settings.IA_MOCK:
        time.sleep(0.3)
        usage.registrar_uso("milhas", "ai_task.simulada", 1500, 400, len(arquivos), 0.3, "ok")
        dados = milhas.simulados(texto if not arquivos else milhas.EXEMPLO_ANEXO)
    else:
        mandar = milhas.trechos(texto) if url else texto[:14000]
        try:
            dados = reading.ia_tarefa(d, "milhas", "GerencIA: ler milhas", milhas.prompt(programa, nivel, url, mandar, bool(arquivos)), arquivos)
        except home_assistant.ErroHA as e:
            extra = prompts.pdf_texto(arquivos[0][0]) if arquivos and arquivos[0][1] == "application/pdf" else ""
            if not extra:
                raise ValueError(str(e)) from None
            conferir = (texto + "\n" + extra).strip()
            try:
                dados = reading.ia_tarefa(d, "milhas", "GerencIA: ler milhas", milhas.prompt(programa, nivel, "", conferir[:14000]))
            except home_assistant.ErroHA as e2:
                raise ValueError(str(e2)) from None
    lido, recusados = milhas.limpar(prompts.extrair_json(dados), conferir or None)
    if not lido:
        raise ValueError(("A IA citou coisas que não estão escritas " + ("na página" if url else "no texto") + ", então o app ignorou.")
                         if recusados else "A IA não achou milhas aqui.")
    if url:
        lido["url"] = url
    return dict(lido, recusados=recusados)
