"""Os sensores que o app publica no Home Assistant."""
import json
import threading
import time
import urllib.request
from datetime import date, datetime

from services import calc
from services import financia
from services import graficos
from integrations import integracao
from ai import usage
from data import store
from integrations import apps
import settings

# ---------------------------------------------------------------- sensores no HA

SENSORES = ("sensor.gerencia_patrimonio", "sensor.gerencia_meu", "sensor.gerencia_terceiros",
            "sensor.gerencia_rendimento_mensal", "sensor.gerencia_saldo_caixa", "sensor.gerencia_entradas_mes",
            "sensor.gerencia_saidas_mes", "sensor.gerencia_ia_hoje", "sensor.gerencia_bens",
            "sensor.gerencia_proxima_conta", "binary_sensor.gerencia_conta_vencida",
            "sensor.gerencia_saldo_previsto_mes", "sensor.gerencia_renda_comprometida")
# o último estado visto (desligar apaga os sensores uma vez), os sensores das faturas já criados (um por cartão) e a vez da
# última publicação (cada salvar publica numa thread; uma de dados mais velhos que chega depois não publica por cima).
# 1.175.0 (sensores.md, SE-VA2): pub, os mandados na última publicação; visto, a última conferida de que estão lá
_sensores = {"ligado": None, "faturas": set(), "vez": 0, "publicada": 0, "pub": set(), "visto": 0.0}
SENSORES_CONFERIR = 300  # a cada 5 minutos, um GET do primeiro mandado: o Home Assistant que reiniciou esquece todos
_sensores_trava = threading.Lock()


def sensores_ligados(d):
    return (d or {}).get("ajustes", {}).get("sensores") is True


def _apagar_sensor(ent):
    req = urllib.request.Request(f"{settings.HA_API}/states/{ent}", method="DELETE",
                                 headers={"Authorization": f"Bearer {settings.TOKEN}"})
    try:
        urllib.request.urlopen(req, timeout=10).read()
    except Exception:  # noqa: BLE001  (já não existia, ou o Home Assistant está fora: some no próximo reinício)
        pass


def remover_sensores(d=None):
    """Sensores no Home Assistant desligado: os sensores que o app criou somem do Home Assistant (as faturas: as
    criadas desde que o app abriu e as dos cartões de agora)."""
    faturas = set(_sensores.get("faturas") or ())
    try:
        faturas |= {e for e in integracao.sensores_contas(d) if e.startswith("sensor.gerencia_fatura_")} if d else set()
    except Exception:  # noqa: BLE001
        pass
    _sensores["faturas"], _sensores["pub"] = set(), set()
    for ent in sorted(faturas) + list(SENSORES):
        _apagar_sensor(ent)


def publicar_sensores(d):
    if not settings.TOKEN:
        return
    ligado = sensores_ligados(d)
    antes, _sensores["ligado"] = _sensores["ligado"], ligado
    if not ligado:
        if antes is not False:
            remover_sensores(d)
        return
    t = calc.totais(d)
    base = {"unit_of_measurement": "BRL", "device_class": "monetary", "state_class": "total"}
    sensores = {
        # o patrimônio é só o seu: o dinheiro de terceiros fica de fora (em de_terceiros e com_terceiros)
        "sensor.gerencia_patrimonio": (t["meu"], "GerencIA: patrimônio", "mdi:cash-multiple",
                                       {"seu": t["meu"], "de_terceiros": t["terceiros"], "com_terceiros": t["total"],
                                        "investimentos": t["quantidade"]}),
        "sensor.gerencia_meu": (t["meu"], "GerencIA: seu dinheiro", "mdi:account-cash", {}),
        "sensor.gerencia_terceiros": (t["terceiros"], "GerencIA: de terceiros", "mdi:account-group",
                                      {"por_pessoa": t["pessoas"]}),
        "sensor.gerencia_rendimento_mensal": (t["rende_mes"], "GerencIA: rende por mês", "mdi:chart-line", {}),
    }
    cx = calc.caixa(d)
    sensores.update({
        "sensor.gerencia_saldo_caixa": (cx["saldo"], "GerencIA: saldo em caixa", "mdi:wallet", {}),
        "sensor.gerencia_entradas_mes": (cx["entrou_mes"], "GerencIA: entrou no mês", "mdi:arrow-down-bold-circle",
                                         {"a_receber": cx["a_receber_mes"]}),
        "sensor.gerencia_saidas_mes": (cx["saiu_mes"], "GerencIA: saiu no mês", "mdi:arrow-up-bold-circle",
                                       {"a_pagar": cx["a_pagar_mes"], "atrasado": cx["atrasado"]}),
    })
    b = apps.bens_estado(d)
    if b.get("ok"):
        sensores["sensor.gerencia_bens"] = (b["hoje"], "GerencIA: bens da casa", "mdi:sofa", {"registrado": b["registrado"], "perde_por_ano": b["perde_ano"], "itens": b["n"]})
        sensores["sensor.gerencia_patrimonio"][3]["com_bens"] = round(t["meu"] + b["hoje"], 2)
    if financia.ligado(d):
        sensores["sensor.gerencia_patrimonio"][3]["financiamentos"] = financia.falta_total(d)
    corpos = {ent: {"state": valor, "attributes": {**base, "friendly_name": nome, "icon": icone, **extra}}
              for ent, (valor, nome, icone, extra) in sensores.items()}
    # 1.175.0 (sensores.md, SE-GE3): o que entrou e o que saiu zeram no começo do mês do caixa; o last_reset diz isso ao
    # Home Assistant, e o gráfico de estatística não mostra o dia da virada negativo
    zera = datetime.fromisoformat(cx["inicio"]).astimezone().isoformat()
    for ent in ("sensor.gerencia_entradas_mes", "sensor.gerencia_saidas_mes"):
        corpos[ent]["attributes"]["last_reset"] = zera
    corpos.update(sensores_do_mes(d))
    # A próxima conta, a conta vencida e a fatura de cada cartão (sem state_class: não é um total que só cresce)
    contas = integracao.sensores_contas(d)
    corpos.update({ent: {"state": valor, "attributes": attrs} for ent, (valor, attrs) in contas.items()})
    faturas = {e for e in contas if e.startswith("sensor.gerencia_fatura_")}
    for ent in sorted(_sensores["faturas"] - faturas):  # um cartão que saiu (ou mudou de nome): o sensor dele some
        _apagar_sensor(ent)
    _sensores["faturas"] = faturas
    for ent, corpo in corpos.items():
        req = urllib.request.Request(
            f"{settings.HA_API}/states/{ent}", data=json.dumps(corpo).encode(), method="POST",
            headers={"Authorization": f"Bearer {settings.TOKEN}", "Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req, timeout=10).read()
        except Exception as e:  # noqa: BLE001
            settings.log("Sensor", ent, "não publicado:", e)
            return
    _sensores["pub"] = set(corpos)
    if antes is not True:
        usage.publicar_uso_sensor()


def sensores_do_mes(d, hoje=None):
    """SE-GE1, o
    sensor.gerencia_saldo_previsto_mes: quanto sobra ou falta no fim do mês do caixa (o calc.fim_do_mes, o mesmo do cartão
    Fim do mês do Agora e do saldo_previsto_mes do indicadores), em BRL sem state_class (não é um total), com negativo_em (o
    primeiro dia de caixa negativo, do graficos.caixa_do_mes, ou vazio), mes, entra, sai e dia_a_dia. SE-GE2, o
    sensor.gerencia_renda_comprometida: a parte da renda do mês que vai em fixos, parcelas e assinaturas (a Renda
    comprometida dos Gráficos e o renda_comprometida_pct do indicadores), em %, com detalhe e sinal; sem renda, unknown."""
    hoje = hoje or date.today()
    f = calc.fim_do_mes(d, hoje)
    neg = graficos.caixa_do_mes(d, hoje)["negativo_em"]
    res = f["resultado"]
    r = graficos.dados(d, hoje)["renda"]
    return {
        "sensor.gerencia_saldo_previsto_mes": {"state": res, "attributes": {
            "friendly_name": "GerencIA: fim do mês", "icon": "mdi:cash-minus" if res < 0 or neg else "mdi:cash-plus",
            "unit_of_measurement": "BRL", "device_class": "monetary",
            "negativo_em": neg, "mes": f["mes"], "entra": f["entra"], "sai": f["sai"], "dia_a_dia": f["dia_a_dia"]}},
        "sensor.gerencia_renda_comprometida": {"state": r["pct"] if r["pct"] is not None else "unknown", "attributes": {
            "friendly_name": "GerencIA: renda comprometida", "icon": "mdi:chart-donut",
            "unit_of_measurement": "%", "state_class": "measurement",
            "detalhe": graficos.texto_renda(r) or None, "sinal": r["sinal"]}},
    }


def sensores_mandados():
    """Os sensores que o app mandou e que o Home Assistant deve ter agora, em ordem alfabética (o da IA, com ela ligada)."""
    return sorted(set(_sensores["pub"]) | ({usage.USO_SENSOR} if usage._uso_sensor.get("apagado") is False and _sensores["pub"] else set()))


def sumiu_do_home_assistant(ent):
    """O Home Assistant respondeu 404 ao GET do sensor (fora do ar ou outro erro: não dá para saber; a volta seguinte vê)."""
    req = urllib.request.Request(f"{settings.HA_API}/states/{ent}", headers={"Authorization": f"Bearer {settings.TOKEN}"})
    try:
        urllib.request.urlopen(req, timeout=10).read()
    except urllib.error.HTTPError as e:
        e.close()
        return e.code == 404
    except Exception:  # noqa: BLE001
        return False
    return False


def rodada_sensores(agora=None):
    """1.175.0 (sensores.md, SE-VA2, como o rodada_sensores do CorrerIA 1.138.0): o Home Assistant que reinicia esquece os
    sensores mandados pela API, e a rotina só manda de novo em até 15 minutos. A cada SENSORES_CONFERIR, o primeiro dos
    mandados sumido (404) manda todos de novo na hora. Devolve se mandou."""
    agora = time.time() if agora is None else agora
    if not settings.TOKEN or agora - _sensores["visto"] < SENSORES_CONFERIR:
        return False
    _sensores["visto"] = agora
    pub = sensores_mandados()
    if not pub or not sumiu_do_home_assistant(pub[0]):
        return False
    d = store.ler()
    if not sensores_ligados(d):
        return False
    publicar_sensores_async(d)
    usage.publicar_uso_sensor()
    return True


def laco_sensores():
    """Uma volta por minuto: o rodada_sensores (a conferida mesmo é a cada 5 minutos)."""
    while True:
        time.sleep(60)
        try:
            rodada_sensores()
        except Exception as e:  # noqa: BLE001
            settings.log("Sensores:", e)


def _publicar_na_vez(d, vez):
    if store._ARQ_RUIM["erro"]:
        return  # os dados não abriram: os sensores ficam com os últimos valores, e não zerados
    with _sensores_trava:  # uma publicação de cada vez: o _sensores (as faturas, o ligado) não se atropela
        if vez < _sensores["publicada"]:
            return  # uma gravação mais nova já publicou
        _sensores["publicada"] = vez
        publicar_sensores(d)


def publicar_sensores_async(d):
    with _sensores_trava:
        _sensores["vez"] += 1
        vez = _sensores["vez"]
    threading.Thread(target=_publicar_na_vez, args=(json.loads(json.dumps(d)), vez), daemon=True).start()
