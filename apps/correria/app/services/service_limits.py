"""O tamanho que cada serviço de fora aceita: o Gemini Notebook, o WhatsApp, o Telegram, a Alexa, o Tavily, e quantos sites e quantas ferramentas vão num pedido ao ChatGPT e ao Gemini. Os números vêm da tabela service-limits; aqui fica entre que valores cada um
faz sentido, e uma tabela com um teto zerado ou absurdo não entra."""

from shared import sensor_lists

TABLE = "service-limits"
RANGES = {
    "home_assistant": {"atributos_bytes": sensor_lists.SPAN},
    "notebook": {"texto_bytes": (50_000, 20_000_000), "arquivo_mb": (10, 500), "por_minuto": (1, 600)},
    "whatsapp": {"letras": (500, 20_000), "letras_com_botoes": (200, 10_000), "botoes": (2, 20), "letras_do_botao": (10, 200), "arquivo_mb": (5, 200)},
    "telegram": {"letras": (500, 20_000), "arquivo_mb": (5, 100)},  # o arquivo passa pela memória daqui
    "alexa": {"letras": (250, 10_000), "letras_por_fala": (100, 2_000), "letras_do_item": (50, 1_000), "segundos_do_audio": (30, 3_600)},
    "tavily": {"sites": (1, 2_000), "letras": (50, 20_000), "paginas": (1, 1_000)}, "planilhas": {"letras_por_celula": (5_000, 1_000_000)}, "claude": {"pedido_mb": (5, 1_000)}, "chatgpt": {"sites": (1, 2_000), "ferramentas_por_grupo": (2, 1_000), "pedido_mb": (5, 1_000)},
    # quantos itens pedir em cada página: o serviço que baixa o teto dele recusa o pedido maior, e a integração para
    "por_pagina": {"google_agenda": (10, 2_500), "google_tarefas": (10, 1_000), "gmail": (10, 500), "notebook": (10, 1_000), "alexa": (10, 1_000),
                   "github": (10, 1_000), "gemini": (10, 10_000), "claude": (10, 10_000)},
    "gemini": {"ferramentas": (64, 100_000), "pedido_mb": (5, 1_000), "textos_por_pedido": (10, 5_000)}}


def check_table(data):
    """Confere a tabela inteira; levanta ValueError."""
    for service, fields in RANGES.items():
        values = data.get(service) if isinstance(data, dict) else None
        for field, (low, high) in fields.items():
            value = values.get(field) if isinstance(values, dict) else None
            if type(value) is not int or not low <= value <= high:
                raise ValueError(f"o limite {service}.{field}")
