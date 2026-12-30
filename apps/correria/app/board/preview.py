"""A prévia do quadro, com dados de exemplo."""

import json
import secrets
from datetime import datetime
from datetime import timedelta
from services import config
from board import catalog
from board import settings as board_settings
from board import house
from board import lines
from board import pages
from board import states
from board import energy
from board import feeds
from board import nasa
from board import now
from board import photos
from board import screen


# A prévia de uma lista só, sem gravar, com o que está escolhido agora na janela do quadro. Passa pelo mesmo conferir (o que não vale volta
# como erro) e pela mesma conta dos Gráficos (o _quadro_de); as outras listas do quadro ficam desligadas na conta.
NADA_AGORA = "Nada para mostrar agora."
# Sem nada na casa para um quadro, a prévia mostra como ele fica com uma casa inventada (Ana, Beto, os aparelhos e os apps de exemplo), com o aviso
# «exemplo». Nada disso é gravado.
PREVIA_SENSORES = ("sensor.sala_temperatura", "binary_sensor.porta_da_frente", "sensor.casa_toda_potencia")  # o Meus sensores ainda sem sensores


def previa_exemplo():
    """(estados, áreas, apps, placar) inventados, com as datas a partir de agora."""
    agora = datetime.now().astimezone()
    hoje = agora.date()
    iso = lambda d: d.isoformat(timespec="seconds")  # noqa: E731
    dia = lambda n: (hoje + timedelta(days=n)).isoformat()  # noqa: E731
    amanha = (agora + timedelta(days=1)).replace(second=0, microsecond=0)

    def s(eid, st, **a):
        return {"entity_id": eid, "state": st, "attributes": a}
    est = [*states.QUADRO_EXEMPLO, s("light.sala", "on", friendly_name="Luz da sala"), s("light.cozinha", "on", friendly_name="Luz da cozinha"), s("light.quarto", "off", friendly_name="Luz do quarto"), s("sensor.sensor_porta_bateria", "12", friendly_name="Sensor da porta", device_class="battery", unit_of_measurement="%"), s("sensor.controle_bateria", "18", friendly_name="Controle da TV", device_class="battery", unit_of_measurement="%"), s("sensor.termometro_bateria", "80", friendly_name="Termômetro", device_class="battery", unit_of_measurement="%"), s("media_player.tv_sala", "playing", friendly_name="TV da sala", media_title="Jornal da noite", app_name="TV aberta"), s("media_player.caixa_cozinha", "playing", friendly_name="Caixa da cozinha", media_title="Música Exemplo", media_artist="Banda Exemplo"), s("media_player.quarto", "off", friendly_name="Caixa do quarto"), s("climate.ar_quarto", "cool", friendly_name="Ar do quarto", temperature=23, current_temperature=26), s("climate.ar_sala", "off", friendly_name="Ar da sala"), s("alarm_control_panel.casa", "armed_home", friendly_name="Alarme"), s("lock.porta_da_frente", "locked", friendly_name="Fechadura da frente"), s("lock.portao", "unlocked", friendly_name="Portão"), s("switch.tomada_varanda", "unavailable", friendly_name="Tomada da varanda"), s("person.ana", "home", friendly_name="Ana", device_trackers=["device_tracker.celular_ana"]), s("person.beto", "Trabalho", friendly_name="Beto", device_trackers=["device_tracker.celular_beto"]), {**s("binary_sensor.movimento_corredor", "on", friendly_name="Movimento do corredor", device_class="motion"), "last_changed": iso(agora - timedelta(minutes=5))}, s("binary_sensor.presenca_escritorio", "off", friendly_name="Presença do escritório", device_class="occupancy"), s("switch.cafeteira", "on", friendly_name="Cafeteira"), s("fan.ventilador_quarto", "on", friendly_name="Ventilador do quarto"), s("switch.tomada_tv", "off", friendly_name="Tomada da TV"), s("vacuum.robo", "cleaning", friendly_name="Robô aspirador", battery_level=64), s("sensor.celular_ana_next_alarm", iso(amanha.replace(hour=6, minute=30))), s("sensor.celular_beto_next_alarm", iso(amanha.replace(hour=7, minute=15))), s("sensor.celular_ana_battery_level", "76"), s("sensor.celular_ana_battery_state", "discharging"), s("sensor.celular_beto_battery_level", "18"), s("sensor.celular_beto_battery_state", "charging"), s("binary_sensor.fumaca_cozinha", "off", friendly_name="Fumaça da cozinha", device_class="smoke"), s("binary_sensor.vazamento_lavanderia", "off", friendly_name="Vazamento da lavanderia", device_class="moisture"), s("sensor.co2_sala", "640", friendly_name="CO₂ da sala", device_class="carbon_dioxide", unit_of_measurement="ppm"), s("sensor.pm25_quarto", "18", friendly_name="Poeira do quarto", device_class="pm25", unit_of_measurement="µg/m³"), s("sensor.velocidade_download", "312", friendly_name="Velocidade de download", unit_of_measurement="Mbit/s"), s("sensor.velocidade_upload", "98", friendly_name="Velocidade de upload", unit_of_measurement="Mbit/s"), s("sensor.velocidade_ping", "14", friendly_name="Ping", unit_of_measurement="ms"), s("sensor.umidade_samambaia", "18", friendly_name="Samambaia", device_class="moisture", unit_of_measurement="%"), s("sensor.umidade_jiboia", "42", friendly_name="Jiboia", device_class="moisture", unit_of_measurement="%"), s("event.campainha", iso(agora - timedelta(hours=2)), friendly_name="Campainha", device_class="doorbell"), s("sun.sun", "above_horizon", next_rising=iso(amanha.replace(hour=5, minute=20)), next_setting=iso(agora + timedelta(hours=1)))]
    areas = {**states.QUADRO_AREAS_EXEMPLO, "light.sala": "Sala", "light.cozinha": "Cozinha", "light.quarto": "Quarto", "media_player.tv_sala": "Sala",
             "media_player.caixa_cozinha": "Cozinha", "lock.portao": "Garagem", "switch.tomada_varanda": "Varanda", "binary_sensor.movimento_corredor": "Corredor",
             "switch.cafeteira": "Cozinha", "fan.ventilador_quarto": "Quarto", "sensor.co2_sala": "Sala", "sensor.pm25_quarto": "Quarto"}
    j = json.dumps
    apps_ = {
        **feeds.QUADRO_APPS_EXEMPLO,
        "cronologia": {"linhas": [{"texto": "Vitamina D", "detalhe": "às 08:00", "tipo": "remedio"}, {"texto": "Dentista", "detalhe": "às 15:30", "tipo": "evento"},
                                  {"texto": "Trocar o filtro do ar", "detalhe": "vence hoje", "tipo": "manutencao", "tom": "hoje"}], "total": 3},
        "memoria": {"linhas": [{"texto": "Ideias para o fim de semana", "detalhe": "agora", "tipo": "bloco"}, {"texto": "Receitas", "detalhe": "às 18:00", "tipo": "bloco"}], "total": 2},
        "inventario": {"linhas": [{"texto": "Filtro de água", "detalhe": "acaba em 3 dias", "tipo": "consumivel"},
                                  {"texto": "Geladeira", "detalhe": f"garantia até {(hoje + timedelta(days=20)):%d/%m}", "tipo": "garantia"}], "total": 2,
                       "por_fazer": {"notas": {"n": 2, "nomes": ["Mercado Exemplo", "Farmácia Exemplo"]}, "novidades": {"n": 4, "nomes": ["Televisão", "Aspirador"]}}},
        "economia": {"linhas": [{"texto": "Café em pó", "detalhe": "hora de repor", "tipo": "repor"}, {"texto": "Leite integral", "detalhe": "2 unidades", "tipo": "compras"}, {"texto": "Pão de forma", "detalhe": "R$ 8,90 · Mercado do bairro", "tipo": "compras"}], "total": 7},
        "odisseia": {"linhas": [{"texto": "Série Exemplo", "detalhe": "episódio novo hoje", "tipo": "serie"}, {"texto": "Filme Exemplo", "detalhe": "estreia sexta", "tipo": "filme"}], "total": 2},
        **feeds.QUADRO_EXTRAS_EXEMPLO,
        "gerencia:beneficios": feeds.QUADRO_EXTRAS_EXEMPLO["gerencia:beneficios"] + "\n\nMilhas (programa | de quem | saldo | nível | vencem | trocas que já dão):\n"
                               f"Programa Exemplo | - | 42.300 | Ouro | {dia(120)} | 2 trocas\nOutro Programa | Beto | 8.150 | - | - | -",
        "cronologia:agenda": j({"eventos": [{"titulo": "Aniversário da Ana", "data": dia(2), "dia_todo": True}, {"titulo": "Aniversário do Beto", "data": dia(5), "dia_todo": True}]}),
        "cronologia:agenda_amanha": j({"eventos": [{"titulo": "Feira", "data": dia(1), "dia_todo": True}, {"titulo": "Reunião da escola", "data": dia(1), "inicio": "08:30"}]}),
        "gerencia:contas_a_pagar": j({"contas": [{"tipo": "fatura", "descricao": "Cartão Exemplo", "valor": 1234.5, "vencimento": dia(6), "situacao": "aberta"},
                                                 {"tipo": "fatura", "descricao": "Cartão da Ana", "valor": 389.9, "vencimento": dia(12), "situacao": "aberta"},
                                                 # As Contas de hoje e amanhã
                                                 {"tipo": "conta", "descricao": "Luz Exemplo", "valor": 187.4, "vencimento": dia(0), "situacao": "a pagar"},
                                                 {"tipo": "fixo", "descricao": "Internet Exemplo", "valor": 99.9, "vencimento": dia(1), "situacao": "a pagar"}]}),
        "gerencia:horas": "Salário por hora: R$ 50,00 a hora, estimativa de 160 h por mês, no fixo Salário Exemplo (f1).\n"
                          "Horas deste mês: 52,5 h em 9 de 22 dias úteis, 5,8 h por dia útil.\n"
                          "Previsão do mês: 128 h (pela média), R$ 6.400,00 no salário deste mês.",
        "gerencia:investimentos": j({"patrimonio": {"patrimonio": 85400}, "investimentos": [{"nome": "Tesouro Exemplo", "valor_hoje": 52000}, {"nome": "CDB Exemplo", "valor_hoje": 33400}]}),
        "economia:lista": "- 2 × Arroz 5 kg: mais barato no Mercado Exemplo, R$ 24,90\n- Café em pó: mais barato no Mercado Bom, R$ 18,49\n- Detergente: sem preço ainda",
        "odisseia:resumo": "Séries em andamento:\n- s1 | Série Exemplo (2024) · série · parou em T2E4 · faltam 6\n- s2 | Outra Série (2022) · série · parou em T1E8 · faltam 2",
        "gerencia:metas": j({"metas": [{"ganha": "Cashback em dobro", "ja": True, "pct": 100}, {"ganha": "Sala VIP", "programa": "Cartão Exemplo", "falta": 800, "pct": 73, "por": "mês"}]}),
        "gerencia:cambio": f"- Dólar: R$ 5,3120 ({hoje:%d/%m})\n- Euro: R$ 6,1480 ({hoje:%d/%m})\n- Libra: R$ 7,0210 ({hoje:%d/%m})",
        "inventario:vendas": j({"a_venda": [{"nome": "Bicicleta Exemplo", "preco_pedido": 900}, {"nome": "Cadeira de escritório", "preco_pedido": 350}],
                                "total_a_venda": 2, "soma_pedida": 1250}),
        "inventario:amados_e_odiados": j({"amados": [{"nome": "Café Torrado Exemplo", "por_que": "sabor forte"}],
                                          "odiados": [{"nome": "Detergente Exemplo", "por_que": "resseca as mãos"}],
                                          "marcas_e_produtos_amados": [{"tipo": "marca", "nome": "Marca Boa"}],
                                          "marcas_e_produtos_odiados": [{"tipo": "marca", "nome": "Marca Ruim"}]}),
        "odisseia:buscar": "2 títulos:\n- f1 | Filme Exemplo (2025) · filme · quero ver\n- s1 | Série Exemplo (2024) · série · quero ver",
        "gerencia:gastos_mes": j({"total": 4759.5, "categorias": [{"nome": "Mercado", "valor": 1820.3}, {"nome": "Casa", "valor": 1310}, {"nome": "Transporte", "valor": 640.2}]}),
        "gerencia:assinaturas": j({"total_mes": 88.7, "assinaturas": [{"nome": "Streaming Exemplo", "plano": "Padrão", "valor_mes": 44.9, "dia": 10},
                                                                       {"nome": "Música Exemplo", "valor_mes": 21.9, "dia": 5}, {"nome": "Nuvem Exemplo", "valor_mes": 21.9, "dia": 20}]}),
        "economia:promocoes": j({"itens": [{"produto": "Café em pó 500 g", "preco": 15.99, "loja": "Mercado Exemplo", "preco_normal": 19.9},
                                           {"produto": "Detergente", "preco": 2.49, "loja": "Mercado Bom"}]}),
        "resolvia:por_pessoa": j({"pessoas": [{"nome": "Ana", "pendentes": 4, "atrasadas": 1}, {"nome": "Beto", "pendentes": 2}], "da_casa": {"pendentes": 3}}),
        "memoria:lembretes_hoje": j({"hoje": [{"bloco": "Receitas", "titulo": "Bolo de cenoura", "hora": "17:00"}, {"bloco": "Casa", "hora": "09:00", "passou": True}]}),
        "casa:energia_hoje": energy.QUADRO_ENERGIA_HOJE_EXEMPLO, "casa:agua_hoje": energy.QUADRO_AGUA_HOJE_EXEMPLO, "casa:gas_hoje": energy.QUADRO_GAS_HOJE_EXEMPLO,
        "casa:energia_mes": energy.QUADRO_ENERGIA_MES_EXEMPLO, "casa:solar": energy.QUADRO_SOLAR_EXEMPLO, "correria:rondas": feeds.QUADRO_RONDAS_EXEMPLO,
        "correria:encomendas": [{"nome": "Ração do Rex", "valor": "Chega hoje, até as 18h", "tom": "hoje"}, {"nome": "Tênis da Ana", "valor": "Chega amanhã"}, {"nome": "Abajur", "valor": "A caminho"}],
        "casa:backup": dict(energy.QUADRO_BACKUP_EXEMPLO, quando=agora),
        "correria:saude": feeds.QUADRO_SAUDE_EXEMPLO, "correria:casa": feeds.QUADRO_CASA_EXEMPLO, "correria:cotas": feeds.QUADRO_COTAS_EXEMPLO,
    }
    placar = now.limpar_placar({"periodo": {"nome": "Esta semana"}, "pontos": {"Ana": 42, "Beto": 35}, "lider": "Ana", "premio": "Pizza no sábado"})
    return est, areas, apps_, placar


def quadro_exemplo(l, lid):
    """A página de uma lista com a casa inventada (previa_exemplo), ou None."""
    if not l.get("pronta") and not l.get("sensores"):
        l = {**l, "sensores": [{"id": x} for x in PREVIA_SENSORES]}
    q = board_settings.conferir({"listas": [l]})
    q["listas"] = [x if x["id"] == lid else dict(x, ligada=False) for x in q["listas"]]
    est, areas, apps_, placar = previa_exemplo()
    p = next((x for x in pages.paginas(dict(q, ligado=True), est, areas, house.aparelhos(energy.QUADRO_ENERGIA_EXEMPLO, est, {}),
                                        states.tempo_previsao_exemplo(), apps_) if x["id"] == lid), None)
    if p and p.get("placar"):
        p = dict(p, placar=placar)
    return dict(p, exemplo=True) if p else None


def quadro_previa(lista, pessoa):
    """POST /api/quadro/previa {lista} → {pagina} (como os Gráficos mostram agora) ou {vazio} (a lista sem nada agora)."""
    if not config.ler_config()["quadros_on"]:
        raise ValueError(screen.QUADROS_DESLIGADOS)
    if not isinstance(lista, dict):
        raise ValueError("O quadro veio num formato que não vale.")
    pronta = lista.get("pronta") or ""
    # Uma pronta que não é texto (um número, uma lista) não existe: o erro de sempre, não um 500
    if pronta and (not isinstance(pronta, str) or (pronta not in dict(catalog.PRONTAS) and pronta not in catalog.MODELO)):
        raise ValueError("Esse quadro pronto não existe.")
    if pronta == "fotos":  # Uma das cópias, sem perguntar nada ao Google; sem nenhuma, a paisagem desenhada
        ids = photos.ids(lista.get("origem") == photos.FROM_FOLDER)
        ex = {} if ids else {"exemplo": True}
        return {"pagina": {"id": "fotos", "titulo": "Fotos", "fotos": {"n": len(ids), "uma": secrets.choice(ids) if ids else ""}, **ex}, **ex}
    if pronta == "nasa":  # A de hoje, sem perguntar nada à NASA; sem ela, a paisagem desenhada
        page = nasa.PHOTO.page()
        ex = {} if page else {"exemplo": True}
        return {"pagina": {"id": "nasa", "titulo": catalog.MODELO["nasa"][1], "nasa": page or {}, **ex}, **ex}
    lid = pronta or "previa"
    l = {**lista, "id": lid, "ligada": True}
    if not pronta:  # o Novo quadro ainda sem nome ou sem sensores: a prévia já aparece
        l["nome"] = " ".join(str(l.get("nome") or "").split()) or "Novo quadro"
        if not l.get("sensores"):
            return screen._previa_ou_nada(l, lid)
    q = board_settings.conferir({"listas": [l]})
    q["listas"] = [x if x["id"] == lid else dict(x, ligada=False) for x in q["listas"]]  # o conferir põe as prontas de sempre
    est, mapa = states.quadro_estados()
    p = next((x for x in screen._quadro_de(q, est, mapa, todas=True) if x["id"] == lid), None)
    if p and p.get("placar"):
        placar = now.agora_apps(pessoa, placar=True, so="cronologia")[1]
        p = dict(p, placar=placar) if placar else None
    # A página que só diz que não há nada (Nenhuma promoção agora, Tudo em dia…) também mostra o exemplo
    return {"pagina": p} if p and not lines.so_nada(p) else screen._previa_ou_nada(l, lid)
