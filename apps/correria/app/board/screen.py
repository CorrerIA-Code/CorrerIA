"""O quadro como a tela pede: as páginas, os modelos, o álbum e as mudanças."""

import os
from datetime import datetime
from integrations import apps
from integrations import house_assist
from integrations import photo_album as album_fotos
import context
from services import config
from services import home_alerts
from services import parcels
from services import state
import settings
from board import catalog
from board import settings as board_settings
from board import apps as board_apps
from board import pages
from board import states
from board import energy
from board import feeds
from board import nasa
from board import now
from board import preview


def _leituras_do_quadro(usa):
    """O que as listas prontas leem dos apps: {chave: o que veio}, ou None. usa(*prontas): alguma lista é de uma delas."""
    dos_apps = usa("atencao", *[m[0] for m in catalog.MODELOS_DO_QUADRO if m[3] and m[0] not in catalog.EXTRAS and m[0] not in board_apps.CASA_Q])
    apps_ = feeds.quadro_apps() if dos_apps else None
    extras = [t for t in catalog.EXTRAS if usa(t)]  # O Combustível e o Saldo e mês leem outra ferramenta do app
    if extras:
        apps_ = {**(apps_ or {}), **feeds.quadro_extras(extras)}
    if usa("rondas"):
        apps_ = {**(apps_ or {}), "correria:rondas": feeds.quadro_rondas()}
    if usa("encomendas"):
        apps_ = {**(apps_ or {}), "correria:encomendas": parcels.board_lines()}
    if usa("fotos"):
        apps_ = {**(apps_ or {}), "correria:fotos": ALBUM_FOTOS.resumo()}
    if usa("nasa"):
        apps_ = {**(apps_ or {}), "correria:nasa": nasa.PHOTO.page()}
    if usa("saude"):
        apps_ = {**(apps_ or {}), "correria:saude": now.quadro_saude()}
    if usa("cotas"):  # Cotas das integrações de todos os apps
        apps_ = {**(apps_ or {}), "correria:cotas": feeds.quadro_cotas()}
    if usa(*board_apps.CASA_Q):  # Os quadros dos números dos apps, da mesma leitura guardada
        apps_ = {**(apps_ or {}), "correria:casa": feeds.quadro_casa()}
    if usa("casa_em_dia"):  # Onde está o último backup
        apps_ = {**(apps_ or {}), "casa:backup": energy.quadro_backup(), "casa:urgente": home_alerts.correcao_urgente(), "casa:urgente_sem_ler": home_alerts.urgent_stale_since()}
    return apps_


def _quadro_de(q, est, mapa, todas=False, visita=False):
    """As páginas das listas ligadas (todas: também com o quadro da Tela cheia desligado, para os Gráficos). A Energia do Home Assistant, a previsão
    do tempo e o agora dos apps só são lidos quando alguma lista ligada usa."""
    # A lista de um recurso desligado no app fica guardada, mas não vira página
    lista_apps = context.APPS.lista()
    q = dict(q, listas=[dict(l, ligada=False) if l["ligada"] and quadro_desligado(l.get("pronta"), lista_apps) else l for l in q["listas"]])
    ligadas = [l for l in q["listas"] if l["ligada"]]
    usa = lambda *ps: any(l.get("pronta") in ps for l in ligadas)  # noqa: E731
    apps_ = _leituras_do_quadro(usa)
    if visita:
        apps_ = catalog.agora_com_visita(apps_)
    if usa("energia_hoje"):  # O histórico dos medidores de energia do Home Assistant
        apps_ = {**(apps_ or {}), "casa:energia_hoje": energy.quadro_energia_hoje()}
    if usa("agua_hoje"):  # O mesmo para os medidores de água
        apps_ = {**(apps_ or {}), "casa:agua_hoje": energy.quadro_energia_hoje("water")}
    if usa("energia_mes"):  # As estatísticas do mês (o recorder do Home Assistant, pelo WebSocket)
        apps_ = {**(apps_ or {}), "casa:energia_mes": energy.quadro_energia_mes(est)}
    if usa("gas_hoje"):
        apps_ = {**(apps_ or {}), "casa:gas_hoje": energy.quadro_energia_hoje("gas")}
    if usa("solar"):
        apps_ = {**(apps_ or {}), "casa:solar": energy.quadro_solar()}
    return pages.paginas(dict(q, ligado=True) if todas else q, est, mapa, states.quadro_energia(est) if usa("energia", "comodos") else [],
                          states.tempo_previsao(est) if usa("tempo") else None, apps_, context.AIR.now() if usa("tempo") else None)


def _app_do_quadro(tipo):
    """O app de onde vem um quadro pronto; "" no da casa."""
    return catalog.MODELO[tipo][3] if tipo in catalog.MODELO else catalog.SO_COM.get(tipo, "").split(".")[0]


# ---------------------------------------------------------------- O quadro Fotos (photo_album.py)
PAINEL_FOTOS = (1, 261, 0)  # a versão a partir da qual o painel da CronologIA desenha uma foto


def album_do_quadro():
    """O link do álbum do quadro Fotos ("" sem o quadro)."""
    return next((l["album"] for l in config.ler_config()["quadro"]["listas"] if l.get("pronta") == "fotos"), "")


ALBUM_FOTOS = album_fotos.Fotos(os.path.join(settings.DATA_DIR, "fotos"), album_do_quadro, settings.log)


def conferir_album(lista):
    """Antes de salvar o quadro Fotos com outro álbum: o link abre no Google Fotos? ValueError diz o que não vale. Fora da TRAVA:
    pode levar alguns segundos."""
    if isinstance(lista, dict) and lista.get("pronta") == "fotos":
        link = album_fotos.limpar_link(lista.get("album"))
        if link != album_do_quadro():
            ALBUM_FOTOS.conferir(link)


def sem_painel_de_fotos():
    """Por que a Tela cheia daqui não mostra as fotos; "" quando mostra."""
    return "" if (settings.DEV and not settings.TOKEN) or state.versao_painel() >= PAINEL_FOTOS else "Precisa do CronologIA 1.261.0 ou mais novo."


def quadro_desligado(tipo, lista=None):
    """O quadro pronto cujo recurso está desligado no app (quadro.SO_COM e o recursos do correria.json)."""
    lista = context.APPS.lista() if lista is None else lista
    if _app_do_quadro(tipo) in apps.fora():
        return True
    if tipo == "por_fazer":
        return bool(feeds.sem_por_fazer(lista))
    if tipo == "encomendas":
        return not parcels.has_parcels()
    if tipo == "fotos":
        return bool(sem_painel_de_fotos())
    return not apps.recurso_ligado(lista, catalog.SO_COM.get(tipo, ""))


def quadro_modelos():
    """O catálogo dos quadros prontos: [{tipo, nome, sub, app, disponivel}]. porque: «App desligado» (o app sem o CorrerIA ligado) ou
    «Desligado no <app>» (o recurso dele desligado lá); a lista que já estava no quadro fica, com o porquê. fora: o que nem aparece no
    Novo quadro quando não está disponível."""
    lista = context.APPS.lista()
    ligados, nomes, out = {a["app"] for a in lista}, {k: n for k, n, _ in apps.FAMILIA}, []
    for t, n, sub, app in catalog.MODELOS_DO_QUADRO:
        if app in apps.fora():  # Nem aparece no Novo quadro; na lista que já existe, o porquê
            out.append({"tipo": t, "nome": n, "sub": sub, "app": app, "disponivel": False, "porque": f"O {nomes[app]} não está liberado para você.", "fora": True})
            continue
        sem_app = bool(app) and app not in ligados and not (settings.DEV and not settings.TOKEN)
        desligado = not sem_app and quadro_desligado(t, lista)
        out.append({"tipo": t, "nome": n, "sub": sub, "app": app, "disponivel": not sem_app and not desligado,
                    "porque": f"Módulo desligado: o {nomes.get(app, app)} sem o CorrerIA ligado." if sem_app
                    else feeds.sem_por_fazer(lista) if desligado and t == "por_fazer" else sem_painel_de_fotos() if t == "fotos" else f"Desligado no {nomes.get(app, app)}." if desligado else "",
                    **({"fora": True} if t == "por_fazer" and (sem_app or desligado) else {})})
    return out


def visita_agora(c):
    """Há visita em casa: alguém tocou no botão hoje (passou da meia-noite, tudo volta)."""
    return c["visita_on"] and c["visita"] == datetime.now().strftime("%Y-%m-%d")


def quadro_paginas():
    c = config.ler_config()
    q, on = c["quadro"], c["quadro"]["ligado"] and c["quadros_on"]  # Os Quadros desligados, nada no painel
    est, mapa = states.quadro_estados() if on else ([], {})
    vis = visita_agora(c)
    return {"ligado": on, "trocas": q["trocas"], "visita": vis,
            "paginas": _quadro_de(catalog.com_visita(q) if vis else q, est, mapa, visita=vis) if on else []}


QUADROS_DESLIGADOS = "Os Quadros estão desligados (Configurações › Opções › Quadros; ou correria_mudar_opcoes com quadros true, se a pessoa pedir)."


def quadro_texto():
    if not config.ler_config()["quadros_on"]:
        return QUADROS_DESLIGADOS
    est, mapa = states.quadro_estados()
    # O texto vai para a IA (também pelo MCP): só o que está exposto ao Assist (a previsão do tempo fica)
    try:
        ok = states.assist_expostos()
    except Exception as e:  # noqa: BLE001
        settings.log(f"Quadros: não consegui ver o que está exposto ao Assist ({e}).")
        raise ValueError(house_assist.NAO_RESPONDEU) from e
    if ok is not None:
        est = [x for x in est if x.get("entity_id") in ok or str(x.get("entity_id", "")).startswith("weather.")]
    q = config.ler_config()["quadro"]
    # E o Atenção agora, que lê os apps e não é de um só, e os que leem outra ferramenta do app (o Saldo e mês, a Lista de compras): a IA lia «nada
    # para mostrar agora»
    fora = {t for t in (*catalog.SO_COM, "por_fazer", "encomendas", "fotos") if quadro_desligado(t)}
    prontas = {l.get("pronta") for l in q["listas"]} - fora
    dos_apps = any(p == "atencao" or p in catalog.MODELO and catalog.MODELO[p][3] for p in prontas)
    lidas = {**((feeds.quadro_apps() or {}) if dos_apps else {}), **(_leituras_do_quadro(lambda *ps: any(p in prontas for p in ps)) or {})}
    return pages.texto(q, est, mapa, states.quadro_energia(est), states.tempo_previsao(est), lidas or None, {a["app"] for a in context.APPS.lista()}, fora, context.AIR.now(wait="tempo" in prontas))


def _previa_ou_nada(l, lid):
    """Sem nada na casa, a página com a casa inventada; sem ela também, o Nada para mostrar agora."""
    p = preview.quadro_exemplo(l, lid)
    return {"pagina": p, "exemplo": True} if p else {"vazio": preview.NADA_AGORA}


def quadro_mudar(args):
    """correria_mudar_quadro: ValueError diz o que vale (a IA lê e tenta de novo)."""
    if not config.ler_config()["quadros_on"]:
        raise ValueError(QUADROS_DESLIGADOS)
    if isinstance(args, dict) and args.get("album"):
        conferir_album({"pronta": "fotos", "album": args["album"]})
    est = states.quadro_estados()[0]
    with settings.TRAVA:  # na vez, como o salvar_config: a tela e a IA podem mudar juntas
        c = config.ler_config()
        c["quadro"], txt = board_settings.mudar(c["quadro"], args if isinstance(args, dict) else {}, est)
        config.gravar_config(c)
    ALBUM_FOTOS.acorda.set()
    nasa.PHOTO.wake.set()
    return txt
