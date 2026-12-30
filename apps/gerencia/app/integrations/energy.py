"""A conta de luz: o medidor, o preço do kWh e a conta por horário."""
import json
import os
import re
import threading
from datetime import date, datetime, timedelta

from services import aneel, peak_hours
from integrations import notify_gerencia as avisos
from services import calc
from integrations import energy_meter
from integrations import shared_data
from ai import prompts, requests_gerencia as requests, usage
from data import store, tables
from integrations import apps, home_assistant
from services import investment_offers, savings_tips
import settings
from shared import ws_ha
from shared import safe_files
import contextlib

# A conta de luz pelo consumo. A escolha fica em /data/energia.json (o fixo, o medidor do Home Assistant, o preço do kWh, o percentual a mais e a
# última conta).
ENERGIA_ARQ = os.path.join(settings.DATA_DIR, "energia.json")
ENERGIA_HORAS = 6
ENERGIA_MOCK = os.environ.get("GERENCIA_ENERGIA_MOCK")  # só para testes: {"medidores": [...], "kwh": 120}
SENSOR_RE = re.compile(r"^sensor\.[a-z0-9_]{1,80}$")
# Uma trava só para o energia.json: quem muda lê de novo, muda o seu e grava com ela. A leitura do medidor, que pode demorar, fica fora:
# senão, desligar a Conta de luz durante a leitura voltaria ligada.
_energia_trava = threading.RLock()
ENERGIA_ESCOLHA = ("ligado", "fixo", "sensor", "preco", "extra")  # o que a pessoa escolhe; a leitura do medidor não mexe
# A luz por horário compensa? O que veio da ANEEL fica no aneel.json; a escolha e a conta, no «hora» do energia.json
ANEEL = aneel.Aneel(os.path.join(settings.DATA_DIR, "aneel.json"), settings.log)
TARIFF_DAYS = 7  # de quanto em quanto tempo olha se a tarifa da distribuidora mudou
HORA_TENTAR = 3  # sem a resposta da ANEEL ou do medidor, tenta de novo depois de 3 horas


def _energia_ler():
    try:
        with open(ENERGIA_ARQ, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _kwh_preco():
    """O preço do kWh da Conta de luz que vai para os outros apps: um número maior que zero, ou nada."""
    preco = _energia_ler().get("preco")
    return preco if isinstance(preco, (int, float)) and not isinstance(preco, bool) and preco > 0 else None


_kwh_publicado = {"v": None}  # o preço do kWh que está no correria.json


def _energia_gravar(c):
    safe_files.gravar(ENERGIA_ARQ, json.dumps(c, ensure_ascii=False))
    if (c.get("preco") or None) != _kwh_publicado["v"]:  # o preço mudou: o CorrerIA fica sabendo
        for publica in (apps.publicar_correria, apps.publicar_integracao):  # E o InventarIA, que conta o gasto de luz de cada item
            try:
                publica()
            except Exception as e:  # noqa: BLE001 (o preço guardado não depende do arquivo dos outros apps)
                settings.log("Energia: não publiquei o preço do kWh:", e)


def _energia_mock():
    try:
        m = json.loads(ENERGIA_MOCK) if ENERGIA_MOCK else None
    except ValueError:
        m = None
    return m if isinstance(m, dict) else None


# O aparelho e a área (o cômodo) de cada medidor, num pedido só ao Home Assistant
ENERGIA_ONDE = ("{% set ns = namespace(o={}) %}{% for e in ids %}{% set ns.o = dict(ns.o, **{e: "
                "[device_attr(e, 'name_by_user') or device_attr(e, 'name') or '', area_name(e) or '']}) %}{% endfor %}"
                "{{ ns.o | tojson }}")


def energia_onde(ids):
    """{id: [aparelho, área]} dos medidores; sem a resposta, {} (os nomes ficam só com o nome do medidor)."""
    if not ids:
        return {}
    try:
        r = home_assistant.ha_request("POST", "/template", {"template": ENERGIA_ONDE, "variables": {"ids": ids}})
        if isinstance(r, str):
            r = json.loads(r)
        return {k: v for k, v in r.items() if isinstance(v, list)} if isinstance(r, dict) else {}
    except Exception as e:  # noqa: BLE001
        settings.log("Energia: o aparelho e a área dos medidores:", e)
        return {}


def energia_medidores():
    m = _energia_mock()
    if m is not None:
        return [x for x in m.get("medidores") or [] if isinstance(x, dict)]
    try:
        est = home_assistant.ha_request("GET", "/states")
    except Exception as e:  # noqa: BLE001
        settings.log("Energia: os medidores:", e)
        return []
    return energy_meter.medidores(est, energia_onde(energy_meter.ids_medidores(est)))


def energia_kwh(sensor, agora):
    """Quanto o medidor andou do dia 1 até agora (kWh), pelas estatísticas do Home Assistant; None sem nada."""
    m = _energia_mock()
    if m is not None:
        return m.get("kwh")
    return energy_meter.kwh_da_resposta(ws_ha.perguntar(settings.HA_WS, settings.TOKEN, energy_meter.pedido(sensor, agora)), sensor)


def energia_auto():
    """O fixo que o consumo atualiza sozinho ('' com a Conta de luz desligada); a tela e o editar_lancamento travam o valor do mês dele até ser pago."""
    c = _energia_ler()
    return str(c.get("fixo") or "") if c.get("ligado") is True else ""


def energia_estado(d=None, medidores=True):
    c = _energia_ler()
    d = d if d is not None else store.ler()
    # Os que valem neste mês ou depois (um fixo que acaba no fim do ano ainda vale), pelo nome; o escolhido fica
    ym = date.today().strftime("%Y-%m")
    fixos = sorted(({"id": r["id"], "nome": r.get("descricao") or "Fixo"} for r in d.get("recorrencias", [])
                    if r.get("id") and r.get("tipo") != "receita" and (not r.get("fim") or str(r["fim"]) >= ym or r["id"] == c.get("fixo"))),
                   key=lambda x: calc._sem_acento(x["nome"]).lower())
    return {"ligado": c.get("ligado") is True, "fixo": c.get("fixo") or "", "sensor": c.get("sensor") or "", "preco": c.get("preco") or 0,
            "extra": c.get("extra") or 0, "onde": c.get("onde") or "", "tarifa": c.get("tarifa") or None, "ultimo": c.get("ultimo") or None,
            "erro": c.get("erro") or "", "fixos": fixos, "medidores": energia_medidores() if medidores else [],
            "hora": _hora_estado(c), "bandeira": ANEEL.bandeira(buscar=False),
            "disponivel": bool(settings.TOKEN) or _energia_mock() is not None, "ia": usage.ia_ligada(d)}


def _hora_estado(c):
    h = c.get("hora") if isinstance(c.get("hora"), dict) else {}
    ligado = h.get("ligado") is True
    lista = ANEEL.ler().get("lista") or [] if ligado else []
    if lista and h.get("de") and h["de"] not in lista:  # a que mudou de nome depois de a lista ser lida
        lista = [*lista, h["de"]]
    table = tables.TABLES.table(tables.PEAK_HOURS)
    return {"ligado": ligado, "de": h.get("de") or "", "nome": peak_hours.name(h.get("de")), "ini": _peak_start(h), "lista": [{"id": x, "nome": peak_hours.name(x)} for x in lista],
            "da_lista": peak_hours.hours(h.get("de"))[1], "propria": _own_start(h), "lida": table["updated"], "fonte": table["source"], "mudou": new_tariff(c),
            "conta": dict(h["conta"], vale=aneel.veredito(h["conta"])) if ligado and h.get("conta") else None, "erro": h.get("erro") or "" if ligado else ""}


def _own_start(h):
    """A pessoa escolheu a hora, no lugar da que veio na lista? As escolhas de antes não diziam: a que é diferente da lista é dela."""
    return h["propria"] is True if "propria" in h else bool(h.get("ini")) and h["ini"] != peak_hours.hours(h.get("de"))[1]


def _peak_start(h):
    """O começo da hora mais cara, em minutos: a da pessoa sempre ganha; sem ela, a da lista."""
    return (h.get("ini") or 0) if _own_start(h) else peak_hours.hours(h.get("de"))[1]


def new_tariff(c=None):
    """O dia em que a tarifa da distribuidora mudou, até a pessoa conferir a hora mais cara; "" sem nada novo. É na revisão da tarifa que a hora pode mudar."""
    c = _energia_ler() if c is None else c
    h = c.get("hora") if isinstance(c.get("hora"), dict) else {}
    return h["vigencia"] if h.get("ligado") is True and h.get("de") and str(h.get("vigencia") or "") > str(h.get("conferida") or "9") else ""


def tariff_notice():
    """O aviso do Agora: {nome, desde}, ou None."""
    since = new_tariff()
    return {"nome": peak_hours.name(_energia_ler()["hora"]["de"]), "desde": since} if since else None


def _keep_start_date(h, since):
    """O dia em que começou a tarifa que vale; a primeira que se lê de uma distribuidora já conta como conferida."""
    h["vigencia"] = since
    h.setdefault("conferida", since)


def _follow_new_name(h, code):
    """A distribuidora mudou de nome nos dados da ANEEL: a escolha segue o nome novo, com a hora mais cara que já valia."""
    if not code or code == h.get("de"):
        return
    start = _peak_start(h)
    if start and (_own_start(h) or not peak_hours.hours(code)[1]):
        h.update(ini=start, propria=True)
    h["de"] = code


def tariff_is_due():
    """Na rotina, uma vez por semana: a tarifa muda uma vez por ano, e o aviso não espera a conta do mês que vem."""
    h = _energia_ler().get("hora") or {}
    return h.get("ligado") is True and bool(h.get("de")) and ANEEL._velho(ANEEL.ler().get("precos_em"), TARIFF_DAYS * 24) and ANEEL._velho(h.get("tarifa_tentou"), HORA_TENTAR)


def check_tariff():
    code, since, name = _energia_ler()["hora"]["de"], "", ""
    try:
        found = ANEEL.precos(code)
        since, name = found["desde"], found.get("sigla")
    except aneel.Erro as e:
        settings.log("Tarifa da distribuidora:", e)
    with _energia_trava:
        c = _energia_ler()
        if (c.get("hora") or {}).get("de") == code:
            c["hora"]["tarifa_tentou"] = ANEEL.agora().isoformat(timespec="seconds")
            if since:
                _keep_start_date(c["hora"], since)
            _follow_new_name(c["hora"], name)
            _energia_gravar(c)


def _hora_pedido(c, agora):
    """De que é a conta por horário: o medidor, o preço, a distribuidora, a hora e o mês; None com a escolha incompleta."""
    h = c.get("hora") or {}
    ini = _peak_start(h)
    ok = h.get("ligado") is True and h.get("de") and ini and c.get("sensor") and c.get("preco")
    return [c["sensor"], c["preco"], h["de"], ini, f"{agora:%Y-%m}"] if ok else None


def energia_horas(sensor, agora):
    """[(a hora, kWh)] dos últimos meses, pelas estatísticas do Home Assistant."""
    m = _energia_mock()
    r = {sensor: m.get("horas")} if m is not None else ws_ha.perguntar(settings.HA_WS, settings.TOKEN, aneel.pedido(sensor, agora), 30)
    return aneel.horas(r, sensor)


def energia_por_hora(agora=None):
    """Refaz os últimos meses com os preços oficiais e guarda a conta. Sem resposta, a de antes fica, se é da mesma escolha."""
    c = _energia_ler()
    agora = agora or energy_meter.agora_local()
    pedido = _hora_pedido(c, agora)
    if not pedido:
        return
    h, conta, erro, since, name = c["hora"], None, "", "", ""
    antes, _, depois = peak_hours.hours(h["de"])
    try:
        p = ANEEL.precos(h["de"])
        since, name = p["desde"], p.get("sigla")
        linhas = energia_horas(c["sensor"], agora)
        conta = aneel.comparar(linhas, float(c["preco"]), p, (ANEEL.bandeira() or {}).get("valor") or 0, (antes, pedido[3], depois), agora.date())
        erro = "" if conta else "O medidor não tem nenhum mês inteiro guardado por hora."
    except aneel.SemPreco:
        erro = "A ANEEL não tem o preço de hoje dessa distribuidora."
    except aneel.Erro as e:
        settings.log("Luz por horário:", e)
        erro = "A ANEEL não respondeu agora. O GerencIA tenta de novo sozinho."
    except Exception as e:  # noqa: BLE001
        settings.log("Luz por horário:", e)
        erro = "Não consegui ler o medidor no Home Assistant agora."
    with _energia_trava:
        atual = _energia_ler()
        if _hora_pedido(atual, agora) != pedido:  # a escolha mudou enquanto lia
            return
        h = atual["hora"]
        if conta:
            h.update(conta=conta, pedido=pedido)
        elif (h.get("pedido") or [])[:4] != pedido[:4]:
            h.pop("conta", None)
        if since:
            _keep_start_date(h, since)
        _follow_new_name(h, name)
        h.update(erro=erro, tentou=settings.agora_iso())
        _energia_gravar(atual)


def energia_hora_na_hora(agora=None):
    """Na rotina: o mês virou ou o preço do kWh mudou desde a última conta (e a última tentativa já tem 3 horas)."""
    c = _energia_ler()
    pedido, h = _hora_pedido(c, agora or datetime.now()), c.get("hora") or {}
    if not pedido or h.get("pedido") == pedido:
        return False
    try:
        return (agora or datetime.now()) - datetime.fromisoformat(str(h.get("tentou") or "")) > timedelta(hours=HORA_TENTAR)
    except ValueError:
        return True


def _hora_mudar(c, corpo):
    """A chave, a distribuidora (já com as horas dela), a hora mais cara (vazia: a da lista) e a conferência da hora, no energia.json aberto por quem chama."""
    h = c["hora"] = c.get("hora") if isinstance(c.get("hora"), dict) else {}
    if "hora" in corpo:
        h["ligado"] = corpo["hora"] is True
    if "hora_de" in corpo:
        de = str(corpo["hora_de"] or "")
        if de and de not in (ANEEL.ler().get("lista") or []):
            raise ValueError("Escolha uma distribuidora da lista.")
        for k in ("vigencia", "conferida", "tarifa_tentou"):
            h.pop(k, None)
        h.update(de=de, ini=0, propria=False)
    if "hora_ini" in corpo:
        n = 0 if corpo["hora_ini"] == "" and peak_hours.hours(h.get("de"))[1] else energy_meter.numero(corpo["hora_ini"], peak_hours.FIRST, peak_hours.LAST)
        if n is None:
            raise ValueError("Escolha a hora mais cara, das 15h às 21h.")
        h.update(ini=int(n), propria=n > 0)
    if h.get("vigencia") and ("hora_ini" in corpo or corpo.get("hora_conferida") is True):
        h["conferida"] = h["vigencia"]


PEDIDO_TARIFA = (
    "Busque na internet o preço atual da energia elétrica residencial (grupo B1, tarifa convencional) da distribuidora que "
    "atende {onde}, no Brasil. Quero o preço FINAL por kWh que a pessoa paga na conta: a tarifa homologada pela ANEEL (TE + TUSD) "
    "com o ICMS, o PIS e a COFINS e a bandeira tarifária deste mês. Se a fonte só traz a tarifa sem impostos, calcule o final e "
    "diga como. Responda só com JSON: {{\"preco_kwh\": número em reais com os impostos, \"sem_impostos\": número ou null, "
    "\"distribuidora\": \"nome\", \"bandeira\": \"verde, amarela ou vermelha\", \"como\": \"uma frase com a conta\", \"fonte\": \"endereço da página\"}}. "
    "Sem achar um valor de confiança, responda {{\"erro\": \"sem_tarifa\"}}.")


def energia_buscar_preco(onde):
    """Com a IA ligada: a IA de pesquisar na internet acha o preço do kWh com os impostos (a pessoa confere e pode mudar)."""
    d = store.ler()
    if not usage.ia_ligada(d):
        raise ValueError("A IA está desligada: escreva o preço do kWh da sua conta de luz.")
    onde = " ".join(str(onde or "").split())[:80]
    if len(onde) < 3:
        raise ValueError("Diga a cidade (ou a distribuidora), como Campinas, SP.")
    if settings.IA_MOCK:
        usage.registrar_uso("energia", "ai_task.simulada", 400, 200, 0, 0.5, "ok")
        dados = {"preco_kwh": 0.98, "sem_impostos": 0.76, "distribuidora": "Distribuidora Exemplo", "bandeira": "verde",
                 "como": "0,76 com os impostos de exemplo", "fonte": "https://exemplo.invalid/tarifas"}
    else:
        payload = {"task_name": "GerencIA: Preço da energia (kWh)", "instructions": PEDIDO_TARIFA.format(onde=onde)}
        pesq = requests.ia_pesquisar(d, payload)  # Pelo CorrerIA, com o pesquisar
        try:
            dados = prompts.extrair_json(((requests.ia_chamar("energia", payload, 0, pesquisar=pesq) or {}).get("service_response") or {}).get("data"))
        except home_assistant.ErroHA as e:
            raise ValueError(str(e)) from None
        except ValueError:
            dados = None
    p = energy_meter.numero((dados or {}).get("preco_kwh"), 0.05, 10) if isinstance(dados, dict) else None
    if not p:
        raise ValueError("A IA não achou o preço do kWh com confiança: escreva o da sua conta de luz (o total dividido pelos kWh).")
    fonte = str(dados.get("fonte") or "")[:300]
    with _energia_trava:
        c = _energia_ler()
        c.update(onde=onde, preco=round(p, 4), tarifa={"distribuidora": str(dados.get("distribuidora") or "")[:60], "bandeira": str(dados.get("bandeira") or "")[:20],
                                                      "sem_impostos": energy_meter.numero(dados.get("sem_impostos"), 0.05, 10), "como": str(dados.get("como") or "")[:200],
                                                      "fonte": fonte if fonte.startswith("https://") else "", "em": settings.agora_iso()})
        _energia_gravar(c)
    return atualizar_energia() if c.get("ligado") else energia_estado()


def atualizar_energia(agora=None):
    """Lê o consumo do mês e põe a projeção no fixo do mês (se ainda não foi pago); guarda o atual e o projetado. A
    escolha mudou enquanto o medidor era lido (desligou, outro fixo, outro preço): essa leitura não vale, e nada muda."""
    c = _energia_ler()
    if c.get("ligado") is not True:
        return energia_estado()
    agora = agora or energy_meter.agora_local()
    ym = f"{agora.year:04d}-{agora.month:02d}"
    erro, conta, pago = "", None, False
    try:
        kwh = energia_kwh(c.get("sensor") or "", agora)
    except Exception as e:  # noqa: BLE001
        settings.log("Energia:", e)
        kwh, erro = None, "Não consegui ler o medidor no Home Assistant agora."
    if kwh is None:
        erro = erro or "O medidor ainda não tem consumo guardado neste mês."
    else:
        conta = energy_meter.conta(float(kwh), float(c.get("preco") or 0), float(c.get("extra") or 0), agora)
    with _energia_trava:
        atual = _energia_ler()
        if any(atual.get(k) != c.get(k) for k in ENERGIA_ESCOLHA):
            conta = erro = None
        if conta:
            with store.TRAVA:
                d = store.ler()
                r = next((x for x in d.get("recorrencias", []) if x.get("id") == c.get("fixo")), None)
                if not r or not calc.ativa_em(r, ym):
                    erro = "O fixo escolhido não existe mais (ou não vale neste mês)."
                else:
                    x = next((y for y in d["lancamentos"] if y.get("recorrencia") == r["id"] and y.get("competencia") == ym), None)
                    pago = bool(x and (x.get("pago") or x.get("pulado")))
                    if not pago:
                        if not x:
                            o = next(o for o in calc.ocorrencias_mes(d, ym) if o.get("recorrencia") == r["id"] and o.get("competencia") == ym)
                            x = shared_data._materializar(o, pago=False)
                            d["lancamentos"].append(x)
                        resto = re.sub(r"(?:^| · )?Energia: .*$", "", str(x.get("obs") or "")).strip(" ·")
                        novo_obs = (resto + " · " if resto else "") + energy_meter.obs(conta)
                        if x.get("valor") != conta["projetado"] or x.get("obs") != novo_obs:
                            x.update(valor=conta["projetado"], obs=novo_obs)
                            d["rev"] = d["rev"] + 1  # a tela aberta vê o valor novo pelo /api/rev
                            store.salvar(d, versao=False)
            atual["ultimo"] = dict(conta, mes=ym, pago=pago)
        if erro is not None:
            atual.update(em=settings.agora_iso(), erro=erro)
            _energia_gravar(atual)
    return energia_estado()


def energia_mudar(corpo):
    """{atualizar: true} | {buscar_preco: true, onde} | os campos (ligado, fixo, sensor, preco, extra, onde): confere e guarda."""
    if corpo.get("atualizar") is True:
        energia_por_hora()
        return atualizar_energia()
    if corpo.get("buscar_preco") is True:
        return energia_buscar_preco(corpo.get("onde"))
    d = store.ler()
    if corpo.get("hora") is True:
        try:
            ANEEL.lista()  # fora da trava: vai à internet
        except aneel.Erro as e:
            settings.log("Luz por horário:", e)
            raise ValueError("A ANEEL não respondeu agora. Tente de novo em alguns minutos.") from None
    with _energia_trava:  # dois pedidos seguidos (um campo e o Ligar) e a leitura do medidor não se atropelam
        c = _energia_ler()
        if "fixo" in corpo:
            if corpo["fixo"] and not any(r.get("id") == corpo["fixo"] and r.get("tipo") != "receita" for r in d.get("recorrencias", [])):
                raise ValueError("Escolha um fixo que exista (a conta de luz).")
            c["fixo"] = str(corpo["fixo"] or "")
        if "sensor" in corpo:
            if corpo["sensor"] and not SENSOR_RE.match(str(corpo["sensor"])):
                raise ValueError("Escolha um medidor de energia do Home Assistant.")
            c["sensor"] = str(corpo["sensor"] or "")
        if "preco" in corpo:
            p = 0 if corpo["preco"] in ("", None, 0) else energy_meter.numero(corpo["preco"], 0.01, 10)
            if p is None:
                raise ValueError("O preço do kWh fica entre R$ 0,01 e R$ 10,00.")
            c["preco"] = round(p, 4)
        if "extra" in corpo:
            e = 0 if corpo["extra"] in ("", None) else energy_meter.numero(corpo["extra"], 0, 200)
            if e is None:
                raise ValueError("O percentual a mais vai de 0 a 200.")
            c["extra"] = round(e, 2)
        if "onde" in corpo:
            c["onde"] = " ".join(str(corpo["onde"] or "").split())[:80]
        if "ligado" in corpo:
            if corpo["ligado"] is True and not (c.get("fixo") and c.get("sensor") and c.get("preco")):
                raise ValueError("Antes de ligar, escolha o fixo, o medidor e o preço do kWh.")
            c["ligado"] = corpo["ligado"] is True
        if not (c.get("fixo") and c.get("sensor") and c.get("preco")):
            c["ligado"] = False
        if any(k in corpo for k in ("hora", "hora_de", "hora_ini", "hora_conferida")):
            _hora_mudar(c, corpo)
        _energia_gravar(c)
    if _hora_pedido(c, energy_meter.agora_local()) != (c.get("hora") or {}).get("pedido"):
        energia_por_hora()
    return atualizar_energia() if c.get("ligado") else energia_estado(d)


def energia_na_hora(agora=None):
    c = _energia_ler()
    if c.get("ligado") is not True:
        return False
    try:
        return (agora or datetime.now()) - datetime.fromisoformat(str(c.get("em") or "")) > timedelta(hours=ENERGIA_HORAS)
    except ValueError:
        return True


def energia_preco_na_hora(agora=None):
    """Com a IA ligada, a cidade escrita e o A cada escolhido, a última busca (a do botão ou a sozinha, certa ou não) passou de en_cada dias."""
    d = store.ler()
    cada = d["ajustes"].get("en_cada") or 0
    if not cada or not usage.ia_ligada(d):
        return False
    c = _energia_ler()
    if len(str(c.get("onde") or "")) < 3:
        return False
    quando = []
    for v in (c.get("preco_auto_em"), (c.get("tarifa") or {}).get("em")):
        with contextlib.suppress(ValueError):
            quando.append(datetime.fromisoformat(str(v)))
    return not quando or (agora or datetime.now()) - max(quando) >= timedelta(days=cada)


def energia_preco_auto():
    """A busca sozinha do preço do kWh (o mesmo Buscar o preço com IA da tela). Mudou (em centavos): o aviso vai para
    quem foi escolhido, com o de antes e o de agora. A hora da tentativa fica guardada antes, para um erro não repetir a
    busca a cada minuto. Devolve quantos celulares receberam o aviso."""
    with _energia_trava:
        c = _energia_ler()
        antes = float(c.get("preco") or 0)
        c["preco_auto_em"] = settings.agora_iso()
        _energia_gravar(c)
    try:
        energia_buscar_preco(c.get("onde"))
    except Exception as e:  # noqa: BLE001
        settings.log("Energia, o preço sozinho:", e)
        return 0
    c = _energia_ler()
    agora = float(c.get("preco") or 0)
    aj = store.ler()["ajustes"]
    if not antes or round(agora, 2) == round(antes, 2) or aj.get("en_aviso") is not True:
        return 0
    alvos = investment_offers._celulares_de(aj.get("en_para"))
    return savings_tips.AVISOS.enviar(alvos, avisos.texto_kwh(antes, agora, (c.get("tarifa") or {}).get("distribuidora")), "gerencia-kwh",
                         grupo="gerencia-kwh", canal="Conta de luz") if alvos else 0


def energia_sem_erro():
    try:
        atualizar_energia()
    except Exception as e:  # noqa: BLE001
        settings.log("Energia:", e)
