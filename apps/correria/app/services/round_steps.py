"""As rondas: a que está em andamento, o editor e os passos."""
import json
import os
import re
import threading
import time
from datetime import datetime

from services import ano
from services import dados as copias
from ai import ia
from reports import relatorio
from services import rondas
from integrations import whatsapp
from ai import answer, app_tools, mcp_server, screen_chat
import context
from data import store
from services import config, home_alerts, incoming, notices
import settings
from shared import arquivos

# ---------- Rondas: um roteiro fixo pelos apps, uma etapa de cada vez, dentro da Conversa da tela ----------
# A ronda em andamento de cada login fica na memória e, no fim de cada passo, no arquivo (1.166.0). Cada etapa entra na conversa
# como uma mensagem da pessoa (só o rótulo: "Ronda da casa · Sala · Tarefas (1 de 4)") e a resposta da IA, que leu o app da
# etapa e faz a pergunta; o que a pessoa responder segue pela Conversa de sempre, com o sim antes de qualquer mudança.
RONDAS_ATIVAS = {}
# O app reinicia no meio de uma ronda (uma atualização, a luz que caiu) e ela continua de onde parou, na tela e no WhatsApp. O arquivo é só do
# momento: fora do Exportar e do backup (copias.ARQUIVOS; no do Home Assistant, o backup_exclude)
RONDA_AGORA_ARQ = os.path.join(settings.DATA_DIR, "ronda_agora.json")
RONDA_HORAS = 12  # ao abrir o app, a parada há mais que isso sai (a do WhatsApp, o RONDA_WA_HORAS)
TRAVA_AGORA = threading.Lock()


def guardar_ronda(chave):
    """O fim de um passo: a ronda desta chave vai para o arquivo como está; a que acabou sai dele. Gravada só com a pergunta já na
    conversa: se o app fecha com a IA pensando, ela volta na etapa que a pessoa está lendo."""
    with TRAVA_AGORA:
        todas, r = store.ler_json(RONDA_AGORA_ARQ), RONDAS_ATIVAS.get(chave)
        if r:
            r["em"] = time.time()
            todas[chave] = r
        else:
            todas.pop(chave, None)
        _gravar_agora(todas)


def _gravar_agora(todas):
    if not todas:
        return arquivos.apagar(RONDA_AGORA_ARQ)
    try:
        store.gravar_arquivo(RONDA_AGORA_ARQ, json.dumps(todas, ensure_ascii=False))
    except OSError as e:  # o disco cheio não para a ronda: ela segue na memória
        settings.log("Rondas: não consegui guardar a que está em andamento.", e)


def sair_da_ronda(chave):
    """A ronda em andamento desta chave acaba."""
    if RONDAS_ATIVAS.pop(chave, None) is not None:
        guardar_ronda(chave)


def acabar_rondas():
    """Todas acabam: uma ronda mudou no editor ou os dados foram trocados por outros."""
    with TRAVA_AGORA:  # um passo que termina neste instante não põe de volta no arquivo as que acabaram
        RONDAS_ATIVAS.clear()
        arquivos.apagar(RONDA_AGORA_ARQ)


def voltar_rondas(agora=None):
    """Ao abrir o app: as rondas em andamento continuam de onde pararam. Saem as paradas há mais de RONDA_HORAS e as que não
    existem mais; de uma que mudou na versão nova, ficam as etapas que existem."""
    agora, fica = time.time() if agora is None else agora, {}
    for chave, r in (store.ler_json(RONDA_AGORA_ARQ) if config.rondas_ligadas() else {}).items():
        try:
            etapas = [(n, e) for n, e in enumerate(r["etapas"]) if rondas.etapa_de(r["id"], e)]
            if etapas and agora - r["em"] <= (incoming.RONDA_WA_HORAS if chave.startswith("wa:") else RONDA_HORAS) * 3600:
                fica[chave] = {"id": r["id"], "onde": str(r["onde"]), "i": min(sum(n < r["i"] for n, _e in etapas), len(etapas) - 1),
                               "etapas": [e for _n, e in etapas], "opcoes": [str(x) for x in r["opcoes"]], "em": r["em"]}
        except (KeyError, TypeError):
            continue  # não é uma ronda daqui
    RONDAS_ATIVAS.update(fica)
    with TRAVA_AGORA:
        _gravar_agora(fica)
    if fica:
        settings.log(f"Rondas: {len(fica)} em andamento {'continua' if len(fica) == 1 else 'continuam'} de onde {'parou' if len(fica) == 1 else 'pararam'}.")


# As rondas que a pessoa criou ou mudou (Mais › Rondas › Editar), em /data/rondas_minhas.json; o rondas.montar põe por cima das daqui. avancado: o
# modo avançado (escrever o que a IA lê e criar etapas livres), desligado de início.
MINHAS_ARQ = os.path.join(settings.DATA_DIR, "rondas_minhas.json")
TRAVA_MINHAS = threading.Lock()


def ler_minhas():
    m = store.ler_json(MINHAS_ARQ)
    return {"avancado": m.get("avancado") is True, "rondas": m.get("rondas") if isinstance(m.get("rondas"), dict) else {}}


def montar_rondas():
    rondas.montar(ler_minhas())


def _leituras():
    """As ferramentas de leitura ligadas agora, para as etapas livres: {id: {app, nome_app, titulo}} (sem as que pedem arquivo)."""
    return {f["id"]: {"app": f["app"]["app"], "nome_app": f["app"]["nome"], "titulo": f["titulo"]}
            for f in context.FERR.todas() if not f["grava"] and not f.get("anexo") and not f["app"].get("mcp")}


def comodos_da_casa(pessoa=None):
    """Os nomes dos cômodos do InventarIA (para o Quando perguntar de uma etapa), ou [] sem ele."""
    try:
        inv = rondas._resumo_inventario(context.FERR, context.FERR.todas(), pessoa)
    except Exception:  # noqa: BLE001
        return []
    return [str(c.get("nome")) for c in inv.get("comodos") or [] if isinstance(c, dict) and c.get("nome")][:60]


def editor_rondas():
    m, todas = ler_minhas(), context.FERR.todas()
    ids = {f["id"] for f in todas}
    return {"avancado": m["avancado"], "rondas": rondas.para_editor(ids), "comodos": comodos_da_casa(),
            "catalogo": [dict(c, ligada=all(f in ids for f in (c["precisa"], *c["tambem"]))) for c in rondas.catalogo()],
            "leituras": [dict(v, id=k) for k, v in sorted(_leituras().items(), key=lambda kv: (kv[1]["nome_app"], kv[1]["titulo"]))] if m["avancado"] else [],
            "max": {"etapas": rondas.MAX_ETAPAS, "pergunta": rondas.MAX_PERGUNTA, "pedido": rondas.MAX_PEDIDO, "quando": rondas.MAX_QUANDO, "objetivo": rondas.MAX_OBJETIVO}}


def editar_rondas(c):
    """{acao: salvar, ronda: {id?, nome, onde, etapas}} | {acao: apagar | restaurar, id} | {acao: avancado, liga}."""
    acao = str(c.get("acao") or "")
    with TRAVA_MINHAS:
        m = ler_minhas()
        if acao == "avancado":
            m["avancado"] = c.get("liga") is True
        elif acao == "salvar":
            r = c.get("ronda") if isinstance(c.get("ronda"), dict) else {}
            rid = str(r.get("id") or "")
            if rid and rid not in rondas.RONDAS:
                raise ValueError("Essa ronda não existe mais.")
            tem_quando = r.get("onde") is True and any(isinstance(x, dict) and str(x.get("quando") or "").strip() for x in r.get("etapas") or [])
            nova = rondas.conferir_ronda(r, m["rondas"].get(rid), m["avancado"], _leituras() if m["avancado"] else None,
                                         comodos_da_casa() if tem_quando else None)
            if not rid:  # A resposta do Salvar se perdeu e a pessoa tocou de novo: é a mesma ronda, não outra igual
                rid = next((k for k, v in m["rondas"].items() if k not in rondas.PADRAO and v == nova), "")
            if not rid:
                if len([k for k in m["rondas"] if k not in rondas.PADRAO]) >= rondas.MAX_RONDAS:
                    raise ValueError(f"Já são {rondas.MAX_RONDAS} rondas suas. Apague alguma.")
                rid = rondas.nova_id(set(rondas.RONDAS) | set(m["rondas"]))
            m["rondas"][rid] = nova
            if rid in rondas.PADRAO and m["rondas"][rid].get("resumo") == rondas.PADRAO[rid]["resumo"]:
                m["rondas"][rid].pop("resumo")  # O objetivo de antes, igual ao que veio, segue o que vier numa versão nova
        elif acao in ("apagar", "restaurar"):
            rid = str(c.get("id") or "")
            if rid not in m["rondas"] or (acao == "apagar") != (rid not in rondas.PADRAO):
                raise ValueError("Essa ronda não existe mais.")
            m["rondas"].pop(rid)
        else:
            raise ValueError("Pedido inválido.")
        store.gravar_arquivo(MINHAS_ARQ, m)
        montar_rondas()
    if acao != "avancado":  # uma ronda em andamento era a de antes: acaba
        acabar_rondas()
    return editor_rondas()
HORA_RE = re.compile(r"^([01]\d|2[0-3]):(00|30)$")
MAX_RONDAS = 500
TRAVA_RONDAS = threading.Lock()


def historico_rondas():
    h = store.ler_json(settings.RONDAS_ARQ).get("historico")
    return [x for x in h if isinstance(x, dict) and x.get("em") and x.get("ronda") in rondas.RONDAS] if isinstance(h, list) else []


def rondas_disponiveis(pessoa=None):
    """O rondas.disponiveis, com os cômodos das rondas de antes (os mais recentes primeiro) para quando o InventarIA não responde."""
    return rondas.disponiveis(context.FERR, pessoa, de_antes=[x.get("onde") for x in reversed(historico_rondas())])


def apps_sem_resposta():
    """Os apps ligados no CorrerIA que não responderam na última leitura das ferramentas (os nomes)."""
    return [a["nome"] for a in context.FERR.apps.lista() if a.get("ferramentas") and a["app"] in context.FERR.erros]


def anotar_ronda(rid, onde, pessoa, perguntas):
    """Uma ronda concluída vai para o histórico (/data/rondas.json, as últimas 500)."""
    with TRAVA_RONDAS:
        h = [*historico_rondas(), {"ronda": rid, "onde": onde, "em": settings.agora_iso(), "pessoa": str((pessoa or {}).get("nome") or ""), "perguntas": perguntas}]
        avisado = store.ler_json(settings.RONDAS_ARQ).get("avisado")
        store.gravar_arquivo(settings.RONDAS_ARQ, {"historico": h[-MAX_RONDAS:], **({"avisado": avisado} if avisado else {})})


def _dias_desde(iso, agora=None):
    try:
        return max(0, ((agora or datetime.now()).date() - datetime.fromisoformat(str(iso)).date()).days)
    except ValueError:
        return None


def ultimas_rondas(rid="casa", agora=None):
    """{cômodo: há quantos dias foi a última ronda concluída ali}."""
    out = {}
    for x in historico_rondas():
        d = _dias_desde(x["em"], agora) if x.get("ronda") == rid and x.get("onde") else None
        if d is not None:
            out[x["onde"]] = d if x["onde"] not in out else min(out[x["onde"]], d)
    return out


def ultima_ronda(rid, agora=None):
    """Há quantos dias foi a última vez desta ronda (em qualquer cômodo), ou None."""
    dias = [d for d in (_dias_desde(x["em"], agora) for x in historico_rondas() if x.get("ronda") == rid) if d is not None]
    return min(dias) if dias else None


def ultimas_de_todas(agora=None):
    """{id da ronda: {cômodo, ou "" numa ronda sem cômodo: há quantos dias}}."""
    out = {}
    for x in historico_rondas():
        d = _dias_desde(x["em"], agora)
        if d is not None:
            r, k = out.setdefault(x["ronda"], {}), str(x.get("onde") or "")
            r[k] = d if k not in r else min(r[k], d)
    return out


def pulos_rondas(agora=None):
    """{ronda: {cômodo, ou "" numa ronda sem cômodo: há quantos dias foi pulada}}."""
    out = {}
    for rid, v in (store.ler_json(settings.PULOS_ARQ) or {}).items():
        dias = {str(k): d for k, d in ((k, _dias_desde(x, agora)) for k, x in (v if isinstance(v, dict) else {}).items()) if d is not None}
        if dias:
            out[rid] = dias
    return out


def _com_pulo(d, p):
    """Os dias que contam para o prazo: os da última vez feita ou, mais recente, os do pulo."""
    return p if d is None or (p is not None and p < d) else d


def pular_ronda(corpo, agora=None):
    """A ronda (ou os cômodos dela) que
    vence hoje passa a contar o prazo de hoje, sem ser feita; o histórico e o «feita há…» ficam como estão."""
    rid = str(corpo.get("ronda") or "")
    prazo = config.ler_config()["ronda_prazos"].get(rid, 0)
    if rid not in rondas.RONDAS or not prazo:
        raise ValueError("Esta ronda não tem prazo: não há o que pular.")
    onde = corpo.get("onde") if isinstance(corpo.get("onde"), list) else [""]
    ult, pul = ultimas_de_todas(agora).get(rid, {}), pulos_rondas(agora).get(rid, {})
    vencem = [o for o in onde[:50] if isinstance(o, str) and _com_pulo(ult.get(o), pul.get(o)) == prazo]
    if not vencem:
        raise ValueError("Esta ronda não vence hoje.")
    quando = (agora or datetime.now()).isoformat(timespec="seconds")
    tudo = store.ler_json(settings.PULOS_ARQ) or {}
    tudo.setdefault(rid, {}).update({o: quando for o in vencem})
    tudo = {r: {k: x for k, x in v.items() if (_dias_desde(x, agora) or 0) <= 400} for r, v in tudo.items() if isinstance(v, dict)}
    store.gravar_arquivo(settings.PULOS_ARQ, {r: v for r, v in tudo.items() if v})
    return {"ok": True, "pulados": vencem, "volta": prazo, "pulos": pulos_rondas(agora)}


def rondas_com_prazo(disps, agora=None):
    """Cada ronda tem o seu prazo. [{ronda, nome, onde, dias, prazo, atrasada}]: numa ronda por cômodo, cada cômodo
    (atrasado, sem ronda há mais do que o prazo dela; um que nunca teve só conta depois da primeira vez dessa ronda); numa sem
    cômodo, a própria ronda (onde ""), também quando nunca foi feita: o aviso dela só existe porque a pessoa ligou. A
    pulada conta do pulo. Com as em dia, para o «3 de 6» do Relatório; só as atrasadas, o atrasadas_todas."""
    prazos, out, pulos = config.ler_config()["ronda_prazos"], [], pulos_rondas(agora)
    for x in disps or []:
        limite = prazos.get(x["id"], 0)
        if not limite:
            continue
        pul = pulos.get(x["id"], {})
        if x.get("sem_onde"):
            dias = {"": _com_pulo(ultima_ronda(x["id"], agora), pul.get(""))}
        else:
            ult = ultimas_rondas(x["id"], agora)
            dias = {c: _com_pulo(ult.get(c), pul.get(c)) for c in (x.get("onde") or [])} if ult else {}
        out += [{"ronda": x["id"], "nome": x["nome"], "onde": c, "dias": d, "prazo": limite, "atrasada": d is None or d > limite}
                for c, d in dias.items()]
    return out


def atrasadas_todas(disps, agora=None):
    """[{ronda, nome, onde, dias, prazo}]: das rondas com prazo, as que passaram dele."""
    return [{k: v for k, v in x.items() if k != "atrasada"} for x in rondas_com_prazo(disps, agora) if x["atrasada"]]


def nomes_das_rondas():
    return {rid: r.get("nome") or rid for rid, r in rondas.RONDAS.items()}


def ano_da_casa(qual="", dinheiro=False):
    """O ano da casa: o que cada app conta do ano e, com as Rondas ligadas, as feitas aqui. dinheiro: com os valores
    em reais (a chave da tela). ValueError: o ano não existe."""
    n = ano.conferir(qual)
    c = config.ler_config()
    daqui = ano.proprio(historico_rondas(), nomes_das_rondas(), n) if c["rondas_on"] and c["ia_on"] else None
    return context.ANO.todos(n, dinheiro, daqui)


def relatorio_rondas_dados(pessoa, periodo="30d", ronda_id="", de="", ate=""):
    """Dados do relatório das rondas (histórico, atrasadas, por ronda, por cômodo e por pessoa). de e ate (AAAA-MM-DD):
    as datas do período «outro»."""
    historico = historico_rondas()
    if store.nao_abriu(settings.RONDAS_ARQ):  # Com o arquivo das rondas sem abrir, o relatório sairia de uma casa sem nenhuma feita
        raise copias.ErroDados(store.NAO_ABRIU_TXT)
    disps = rondas_disponiveis(pessoa) if context.FERR.tem() else []
    c = config.ler_config()
    nomes = nomes_das_rondas()
    return relatorio.dados_relatorio(
        historico, disps, rondas_com_prazo(disps), prazos=c.get("ronda_prazos"), nomes_rondas=nomes,
        periodo=periodo or "30d", ronda_id=ronda_id or "", de=de, ate=ate,
    )


def rondas_estado(chave, pessoa=None, listar=False):
    """{ativa: a ronda em andamento ou None, rondas: as que dá para fazer (só com listar: chama o InventarIA)}."""
    r = RONDAS_ATIVAS.get(chave)
    ativa = None
    if r:
        e = rondas.etapa_de(r["id"], r["etapas"][r["i"]])
        ativa = {"id": r["id"], "nome": rondas.RONDAS[r["id"]]["nome"], "onde": r["onde"], "n": r["i"] + 1, "total": len(r["etapas"]),
                 "etapa": e["titulo"], "grupo": e["grupo"], "app": e["nome_app"]}
    ult = ultimas_rondas()
    c = config.ler_config()
    out = {"ativa": ativa, "feitos": [c_ for c_, d in ult.items() if d == 0], "ultimas": ult, "avisar_dias": c["ronda_dias"],
           "ultimas_de": ultimas_de_todas(), "prazos": c["ronda_prazos"], "pulos": pulos_rondas()}  # De cada ronda; Os pulos
    if listar:
        out["rondas"] = rondas_disponiveis(pessoa) if context.FERR.tem() else []
        out["sem_resposta"] = apps_sem_resposta()
        out.update(notices._atrasados_para_tela(atrasadas_todas(out["rondas"])))
    return out


def ronda_passo(corpo, pessoa, chave):
    """Começar, ir para a próxima etapa, voltar ou sair de uma ronda. Devolve a conversa e o estado da ronda."""
    acao = str(corpo.get("acao") or "")
    r = RONDAS_ATIVAS.get(chave)
    if acao == "sair":
        sair_da_ronda(chave)
        return {"mensagens": screen_chat.conversa_tela(chave)[-screen_chat.MAX_TELA:], "conversa": screen_chat.conversa_aberta(chave), "ronda": rondas_estado(chave)}
    if acao == "iniciar":
        if not config.rondas_ligadas():
            raise ValueError("As rondas estão desligadas: ligue em Mais › Configurações › Opções.")
        rid = str(corpo.get("ronda") or "")
        onde = " ".join(str(corpo.get("onde") or "").split())[:60]
        disp = next((x for x in rondas_disponiveis(pessoa) if x["id"] == rid), None) if context.FERR.tem() else None
        if not disp:
            raise ValueError(f"Esta ronda não está disponível. {app_tools.LIGAR_APPS}")
        if disp["sem_onde"]:
            onde = ""
        elif not onde or (disp["onde"] and onde not in disp["onde"]):
            raise ValueError("Escolha o cômodo.")
        # O Quando perguntar de cada etapa: as que não valem neste cômodo ficam de fora
        etapas = [e["id"] for e in disp["etapas"] if rondas.vale_em(rondas.etapa_de(rid, e["id"]), onde)]
        if not etapas:
            raise ValueError("Nenhuma pergunta desta ronda vale neste cômodo.")
        r = RONDAS_ATIVAS[chave] = {"id": rid, "onde": onde, "i": 0, "etapas": etapas, "opcoes": disp["opcoes"]}
    elif not r:
        raise ValueError("Nenhuma ronda em andamento.")
    elif acao == "proxima":
        if r["i"] + 1 >= len(r["etapas"]):  # a última etapa: o cômodo fica feito e a ronda espera o próximo
            sair_da_ronda(chave)
            nome = rondas.RONDAS[r["id"]]["nome"]
            cid, lista = screen_chat._acrescentar_tela(chave, screen_chat._ABERTA, [
                {"papel": "eu", "texto": f"{r['onde'] or nome} · concluída", "em": settings.agora_iso(), "ronda": True},
                {"papel": "ia", "texto": "Ronda concluída. Quando quiser, escolha o próximo cômodo." if r["onde"] else f"{nome} concluída.",
                 "em": settings.agora_iso(), "app": "CorrerIA", "app_id": "_ia"}])
            anotar_ronda(r["id"], r["onde"], pessoa, len(r["etapas"]))
            threading.Thread(target=lambda: mcp_server._tentar(home_alerts.ronda_acabou, r["id"], r["onde"], pessoa), daemon=True).start()
            est = rondas_estado(chave, pessoa, listar=True)
            if r["onde"]:
                est["proximo"] = r["id"]  # a tela abre a escolha do próximo cômodo
            return {"mensagens": lista[-screen_chat.MAX_TELA:], "conversa": cid, "ronda": est}
        r["i"] += 1
    elif acao == "voltar":
        r["i"] = max(0, r["i"] - 1)
    else:
        raise ValueError("acao vale iniciar, proxima, voltar ou sair.")
    answer.guardar_pendente("tela:" + chave, None)  # mudou de etapa: o que esperava o sim da anterior não vale mais
    cid = screen_chat.conversa_aberta(chave)  # a revisão: a etapa vai para esta conversa, mesmo que a pessoa abra outra no meio
    lista = screen_chat.conversa_tela(chave)
    hist = [{"papel": m.get("papel"), "texto": screen_chat._texto_para_ia(m)} for m in lista][-settings.MAX_HISTORICO:]  # O texto de um e-mail não vai
    rot, texto, nomes, confirmar, link = _ronda_etapa(r, "tela:" + chave, hist, pessoa, "correria", "CorrerIA")
    eu = {"papel": "eu", "em": settings.agora_iso(), "ronda": True, "texto": rot}
    ia_msg = {"papel": "ia", "texto": whatsapp.para_whatsapp(texto), "em": settings.agora_iso(), "app": ", ".join(nomes) or "CorrerIA", "app_id": "_ia"}
    if confirmar:
        ia_msg.update(confirmar=True, **screen_chat._mudanca())
    if link:
        ia_msg["abrir"] = link
    cid, lista = screen_chat._acrescentar_tela(chave, cid, [eu, ia_msg])
    guardar_ronda(chave)
    return {"mensagens": lista[-screen_chat.MAX_TELA:], "conversa": cid, "ronda": rondas_estado(chave)}


def _ronda_etapa(r, chave_ia, hist, pessoa, canal, cliente):
    """A etapa de agora de uma ronda (r muda: as etapas que saem com o TOTAL 0): (o rótulo, o texto, os apps, espera o sim, o link do Abrir). A mesma
    para a tela e para o WhatsApp."""
    eid, total = r["etapas"][r["i"]], len(r["etapas"])
    ped = rondas.pedido(r["id"], eid, r["onde"], context.FERR.todas(), r["i"] + 1, total, r.get("opcoes") or ())
    etapa = rondas.etapa_de(r["id"], eid)
    if ped is None:  # a etapa só pergunta: sem a IA, na hora
        texto, nomes, confirmar = rondas.arrumar("", r["id"], eid, r["onde"]), [etapa["nome_app"]], False
    else:
        resp = answer.responder_ia(chave_ia, ped, hist, pessoa, canal, cliente, foco={etapa["app"]})
        texto, nomes, confirmar = resp if resp is not None else ("", [etapa["nome_app"]], False)
        if str(texto or "").strip() in ia.NAO_DEU:
            # A IA não conseguiu ler o app; a etapa é um guia e segue com a pergunta (e o Abrir no app). E com a linha do app que diz que a leitura
            # não deu (rondas.vazio)
            settings.log(f"Ronda: a IA não leu o {etapa['nome_app']} na etapa {eid}: {texto}")
            texto, nomes, confirmar = "", [etapa["nome_app"]], False
        achou, texto = rondas.total(texto)  # Sem nada ali, as perguntas que não fazem sentido saem
        # O que o app diz se a resposta não deixar texto (da etapa que leu); sem IA nenhuma (resp None), a etapa é só o guia
        sem_texto = rondas.vazio(r["id"], eid, achou) if resp is not None else None
        r["etapas"] = rondas.sem_o_que_perguntar(r["id"], r["etapas"], r["i"], achou)
        junta = rondas.junta_com(r["id"], r["etapas"], r["i"], achou)
        if junta is not None:  # Nada ali: a pergunta seguinte do grupo vem na mesma mensagem (a etapa que leu sai)
            r["etapas"] = r["etapas"][:r["i"]] + r["etapas"][junta:]
            eid = r["etapas"][r["i"]]
            etapa = rondas.etapa_de(r["id"], eid)
        texto = rondas.arrumar(texto, r["id"], eid, r["onde"], perguntar=junta is not None or not (achou == 0 and etapa.get("se_tem")), vazio=sem_texto)
        texto = rondas.e_mais(texto, achou)
    # O botão embaixo da mensagem abre o app da etapa, já no lugar. Só na etapa que leu o app e mostrou o que há lá; numa pergunta só, não
    link = rondas.abrir(r["id"], eid, r["onde"], {a["app"]: a.get("painel") for a in context.APPS.lista()}) if ped is not None else None
    return rondas.rotulo(r["id"], eid, r["onde"], r["i"] + 1, len(r["etapas"])), texto, nomes, confirmar, link
