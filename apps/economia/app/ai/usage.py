"""O Uso da IA: quantos pedidos, tokens e custo, e o sensor dele."""
import threading

from data import config, files as data_files
from helpers import dates
from integrations import home_assistant, sensors
from services import options
import settings
from shared import uso_dias

# ---------- uso da IA: o HA não devolve tokens nem custo, então o add-on conta as chamadas ----------
_uso_local = threading.local()  # quantas chamadas a busca desta thread fez
SENSOR_USO = "sensor.economia_ia_hoje"


# O nome de cada pedido à IA. É o task_name que vai para o Home Assistant e para o CorrerIA (o Uso da IA de lá agrupa por ele) e o nome do tipo no
# Uso da IA daqui (o USO_TIPO do painel é igual). Um nome por tipo, sem loja, clube nem categoria dentro: o folheto, as capas e o post do Instagram
# também são «Ler os encartes das lojas». Até 40 letras, que o CorrerIA corta o resto; o sentido (os vetores) não vai como task_name: o nome é o que
# o CorrerIA dá a esse uso.
TAREFAS_IA = {
    "busca": "Pesquisar preços da lista na internet",
    "itens": "Pesquisar de novo os itens sem preço",
    "encarte": "Ler os encartes das lojas",
    "fotos": "Ler a lista de uma foto ou mensagem",
    "fala": "Ler a lista de compras falada",
    "voz": "Passar a fala para texto",  # O Falar pelo Gemini do CorrerIA
    "cupons": "Ler os cupons de desconto de um print",
    "nota": "Ler a nota ou o cupom fiscal da compra",
    "conversa": "Conversa por chat",  # a tela Conversa
    "avaliar": "Avaliar um produto pelas avaliações",
    "preco_bom": "Conferir se o preço está bom",
    "sentido": "Reconhecer o mesmo produto nas lojas e ofertas",
    "clube": "Achar os benefícios do clube de uma loja",
    "sites": "Achar o site de cada loja",
    "teste": "Testar a IA",
}


def tarefa_ia(tipo):
    """O task_name de um tipo de pedido à IA: «EconomIA: » e o nome claro (TAREFAS_IA)."""
    return "EconomIA: " + TAREFAS_IA[tipo]


def tipo_uso(nome):
    """O tipo de um pedido pelo task_name (o de tarefa_ia); outro nome conta como busca."""
    n = str(nome or "").replace("EconomIA: ", "")
    return next((k for k, v in TAREFAS_IA.items() if v == n), "busca")


USO = uso_dias.UsoPorDia("EconomIA", SENSOR_USO, lambda: data_files.ler_json(settings.USO_FILE, {}), lambda u: data_files.gravar_json(settings.USO_FILE, u),
                         lambda: dates.agora(), hoje=lambda: dates.hoje_br(), por_ia=False)


def registra_uso(nome, entidade, entrada, saida, imagens, segundos, resultado, gasto=None):
    USO.registrar(tipo_uso(nome), entidade, entrada, saida, imagens, segundos, resultado, gasto=gasto)
    if hasattr(_uso_local, "chamadas"):
        _uso_local.chamadas += 1
    threading.Thread(target=publica_sensor_uso, daemon=True).start()


def uso_resumo():
    return USO.resumo()


_sensor_dia = {"dia": None, "ligado": None, "uso": False}  # uso: o sensor da IA foi ao Home Assistant


def remove_sensor_uso():
    """Sensores no Home Assistant desligado: os sensores que o app criou somem do Home Assistant."""
    with sensors._sensores_trava:  # um publica_sensores_lista no meio do caminho não os cria de novo depois
        sensors._sensores_lista.update(sig=None, em=0.0, pub=set())
        _sensor_dia["uso"] = False
        for ent in (SENSOR_USO, *sensors.SENSORES_LISTA):
            try:
                home_assistant.ha_api("DELETE", "/states/" + ent)
            except Exception:  # noqa: BLE001  (já não existia, ou o HA está fora: some no próximo reinício)
                pass


def publica_sensor_uso():
    """Sensor no HA com as chamadas de hoje, para gráfico e automação (só com a opção ligada). Com o Usar IA desligado, só ele sai; os da lista
    ficam."""
    cfg = config.ler_config()
    if config.NAO_ABRIU:  # Sem saber se estão ligados, os sensores ficam como estão
        return
    ligado, antes = options.sensores_ligados(cfg), _sensor_dia["ligado"]
    com_ia = ligado and options.ia_ligada(cfg)
    _sensor_dia["ligado"] = ligado
    if not ligado:
        if antes is not False:
            remove_sensor_uso()
        _sensor_dia["dia"] = dates.hoje_br()
        return
    if not com_ia:
        _sensor_dia["uso"] = False
        try:
            home_assistant.ha_api("DELETE", "/states/" + SENSOR_USO)
        except Exception:  # noqa: BLE001  (já não existia)
            pass
        _sensor_dia["dia"] = dates.hoje_br()
        sensors.publica_sensores_lista()
        return
    try:
        home_assistant.ha_api("POST", "/states/" + SENSOR_USO, USO.estado())
        _sensor_dia.update(dia=dates.hoje_br(), uso=True)
    except Exception as e:  # noqa: BLE001
        if _sensor_dia["dia"] != dates.hoje_br():
            settings.log(f"sensor de uso da IA: {e}")
        _sensor_dia["dia"] = dates.hoje_br()
    sensors.publica_sensores_lista()
