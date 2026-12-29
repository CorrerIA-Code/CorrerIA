"""Os benefícios do clube de cada loja."""
import os
import threading
from datetime import datetime, timezone

from services import phone_notices
from ai import requests_economia as requests, search_prompts, usage
from data import config, export, files as data_files
from helpers import dates, text_economia as text
from integrations import postal_code
from services import notices, options
import settings
from stores import names, routine, store_list

# ---------- Benefícios do clube: a IA procura na web o que o clube de vantagens da loja dá (desconto, preço de
# clube, cashback, pontos, cupons…), com a fonte; fica guardado em clubes.json (por loja) e aparece em Mais › Lojas.
CLUBES_FILE = os.path.join(settings.DATA, "clubes.json")
MAX_BENEFICIOS = 8


def instrucoes_clube(nome, clube, cidade, uf):
    onde = f"{cidade} ({uf})" if cidade else "o Brasil"
    return f"""Use a busca na web agora e ache os benefícios do clube de vantagens (programa de fidelidade) da loja {nome}{f' ({clube})' if clube else ''}, que atende {onde}.
Diga o que o cliente ganha ao usar o clube: preço de clube nos produtos, descontos, cashback, pontos, cupons, frete grátis, ofertas no aniversário e o que mais tiver. Use a página oficial da loja ou do programa (regulamento, perguntas frequentes) e diga a fonte. Não invente: o que não achar, deixe de fora.
Responda somente com um objeto JSON, sem texto antes ou depois:
{{"clube": "o nome do programa", "custo": "Grátis ou o preço", "como_entrar": "como se cadastra (app, CPF no caixa…)", "beneficios": [{{"titulo": "curto", "detalhe": "uma frase"}}], "fonte": "https://..."}}
Até {MAX_BENEFICIOS} benefícios, do que mais economiza para o que menos. Se a loja não tiver clube, responda {{"clube": null}}."""


def limpa_clube(r):
    """O que a IA respondeu, conferido: textos curtos, só os benefícios com título, a fonte só se for um endereço."""
    if not isinstance(r, dict):
        raise settings.ErroBusca("A IA respondeu fora do formato. Tente de novo.")
    clube = text.texto(r.get("clube"), 60)
    bens = []
    for b in r.get("beneficios") or []:
        if isinstance(b, dict) and text.texto(b.get("titulo"), 80):
            bens.append({"titulo": text.texto(b.get("titulo"), 80), "detalhe": text.texto(b.get("detalhe"), 220) or ""})
    if not clube and not bens:
        return {"clube": None, "beneficios": [], "em": dates.agora()}
    return {"clube": clube or None, "custo": text.texto(r.get("custo"), 60) or None, "como_entrar": text.texto(r.get("como_entrar"), 160) or None,
            "beneficios": bens[:MAX_BENEFICIOS], "fonte": r.get("fonte") if text.url_ok(r.get("fonte")) else None, "em": dates.agora()}


def beneficios_clube(dado):
    """POST /api/clube/beneficios {nome, clube}: pergunta à IA e guarda (por loja, pelo nome)."""
    nome, clube = text.texto(dado.get("nome"), 60), text.texto(dado.get("clube"), 60)
    if not nome:
        raise settings.ErroBusca("Qual loja?")
    cfg = config.ler_config()
    try:
        cidade, uf = postal_code.cidade_do_cep(cfg.get("cep"), data_files.ler_json(settings.FOLHETOS, {}) or {})
    except Exception:  # noqa: BLE001
        cidade, uf = "", ""
    r = limpa_clube(requests.chamar_ai_task(usage.tarefa_ia("clube"), instrucoes_clube(nome, clube, cidade or "", uf or ""), uso="busca"))
    todos = data_files.ler_json(CLUBES_FILE, {}) or {}
    todos[names.chave_loja(nome)] = dict(r, loja=nome)
    data_files.gravar_json(CLUBES_FILE, todos)
    return todos[names.chave_loja(nome)]


# As lojas e os benefícios de tempos em tempos, com o aviso no celular: o lojas_cada e o ben_cada (dias; o segundo, só com a IA), cada um
# com o Avisar no celular (lojas_aviso, ben_aviso) e o Quem recebe (lojas_para, ben_para: os person.* do Home Assistant). O
# laco_sincronizacao chama o lojas_na_hora e o ben_na_hora.
BEN_LOTE = 20                  # as lojas de uma vez (a IA é chamada uma vez por loja)
BEN_CATS = ("farmacias", "mercados", "petshops", "online")


def ben_cada(cfg):
    """De quantos em quantos dias o app procura de novo os benefícios dos clubes das lojas (0: Nunca, o de início)."""
    return routine._cada(cfg, "ben_cada")


def lojas_dos_beneficios(cfg, of, dias, agora_=None):
    """As lojas acompanhadas (farmácias, mercados, pet shops e online, das mais perto) e os marketplaces de Online cujos
    benefícios não foram procurados nos últimos `dias` dias, até BEN_LOTE: o lojasBeneficios da página."""
    agora_ = agora_ or datetime.now(timezone.utc)
    info, acompanha = export.redes_acompanhadas(cfg, of)
    ativas = set(cfg.get("categorias") or [c.get("id") for c in of.get("categorias") or [] if isinstance(c, dict)])
    clubes = data_files.ler_json(CLUBES_FILE, {}) or {}
    vistas, nomes = set(), []

    def poe(nome):
        k = names.chave_loja(nome)
        if k and k not in vistas:
            vistas.add(k)
            if routine._velho((clubes.get(k) or {}).get("em"), dias, agora_):
                nomes.append(nome)
    for c in of.get("categorias") or []:
        if not isinstance(c, dict) or c.get("id") not in BEN_CATS or c.get("id") not in ativas:
            continue
        for l in sorted((l for l in c.get("lojas") or [] if isinstance(l, dict)), key=lambda l: 99 if l.get("distancia_km") is None else l["distancia_km"]):
            if l.get("rede") in info and acompanha(l["rede"]):
                poe(info[l["rede"]]["nome"])
    if "online" in ativas:
        for mk in search_prompts.mkts_marcados(cfg):
            if mk in store_list.MARKETPLACES:
                poe(store_list.MARKETPLACES[mk])
    return nomes[:BEN_LOTE]


def ben_na_hora(agora_=None):
    """No laço do servidor, uma vez por dia: com o Procurar os benefícios a cada e a IA ligada, procura os das lojas que
    passaram do prazo (lojas_dos_beneficios), numa thread. Devolve a thread."""
    cfg = config.ler_config()
    dias = ben_cada(cfg)
    if not dias or not options.ia_ligada(cfg) or routine.ROTINA["ben_rodando"] or routine.ROTINA["ben_dia"] == dates.hoje_br():
        return None
    routine.ROTINA["ben_dia"] = dates.hoje_br()
    nomes = lojas_dos_beneficios(cfg, data_files.ler_json(settings.OFERTAS, {}) or {}, dias, agora_)
    if not nomes:
        return None
    routine.ROTINA["ben_rodando"] = True
    t = threading.Thread(target=ben_rodar, args=(nomes,), daemon=True)
    t.start()
    return t


def ben_novos(antes, r):
    """O que o aviso diz de uma loja: o clube que apareceu («Clube X») ou o benefício que não havia («Clube X · título»);
    vazio sem clube ou sem nada novo."""
    if not r.get("clube"):
        return ""
    if not (antes or {}).get("clube"):
        return r["clube"]
    velhos = {text.norm(b.get("titulo")) for b in antes.get("beneficios") or [] if isinstance(b, dict)}
    novos = [b["titulo"] for b in r.get("beneficios") or [] if text.norm(b["titulo"]) not in velhos]
    return f"{r['clube']} · {novos[0]}" + (f" e mais {len(novos) - 1}" if len(novos) > 1 else "") if novos else ""


def ben_rodar(nomes):
    """Os benefícios de cada loja, uma de cada vez (o beneficios_clube do Benefícios de todas da tela); três erros seguidos
    param (a IA fora do ar). O que é novo vai para o aviso."""
    linhas, erros = [], 0
    try:
        for nome in nomes:
            antes = (data_files.ler_json(CLUBES_FILE, {}) or {}).get(names.chave_loja(nome)) or {}
            try:
                r = beneficios_clube({"nome": nome, "clube": antes.get("clube") or ""})
            except settings.ErroCota as e:  # a cota da IA acabou: o resto fica para o próximo dia
                settings.log(f"Benefícios de {nome}: {e}")
                break
            except Exception as e:  # noqa: BLE001
                settings.log(f"Benefícios de {nome}: {e}")
                erros += 1
                if erros >= 3:
                    break
                continue
            erros = 0
            novo = ben_novos(antes, r)
            if novo:
                linhas.append(f"{nome}: {novo}")
        if linhas:
            notices.avisar(config.ler_config(), "ben", phone_notices.texto_beneficios(linhas), "economia-beneficios", "Benefícios dos clubes")
        return linhas
    finally:
        routine.ROTINA["ben_rodando"] = False
