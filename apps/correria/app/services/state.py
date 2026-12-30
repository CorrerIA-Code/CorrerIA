"""O que a tela recebe ao abrir."""
import json
import os
import re
import socket

from ai import tools_correria as ferramentas
from ai import ai_correria as ia
from services import rounds
from ai import answer, mcp_server, providers, screen_chat
import context
from data import store, tables
from integrations import alexa_devices, home_assistant, sensors
from services import coding, config, from_phone, government_emails, home_alerts, house_search, messages, notices, outside_keys, page_watch, parcel_tracking, public_door, round_steps, telegram_inbox, topic_follow
import settings
from board import catalog
from board import nasa
from board import photos
from board import screen

# ---------------------------------------------------------------- a tela (porta 8099, pelo painel)

def atalho(host=None):
    """O caminho deste app no Home Assistant (/app/<slug>), para o Atalho no celular (Configurações › Aparência): pelo nome
    do contêiner (a1b2c3d4-correria → /app/a1b2c3d4_correria). CORRERIA_HOST troca o nome (testes); fora do Home
    Assistant, None (o cartão não aparece)."""
    host = host if host is not None else (os.environ.get("CORRERIA_HOST") or socket.gethostname())
    return "/app/" + host.replace("-", "_") if re.fullmatch(r"[a-z0-9]+-correria", host or "") else None


PAINEL_RE = re.compile(r"^/api/hassio_ingress/[A-Za-z0-9_-]{8,128}$")


def _da_cronologia():
    try:
        with open(os.path.join(settings.SHARE_DIR, "cronologia", "integracao.json"), encoding="utf-8") as f:
            d = json.load(f)
            return str(d.get("tela") or "").rstrip("/"), str(d.get("versao") or "")
    except (OSError, ValueError, AttributeError):
        return "", ""


def versao_painel():
    """A versão da CronologIA que desenha a Tela cheia."""
    return public_door.versao_tupla(_da_cronologia()[1])


def painel():
    """O painel da CronologIA na Tela cheia, ao lado da Conversa: o endereço dela no navegador (a tela do share/cronologia/integracao.json)
    com ?painel=1; None sem o endereço. Na CronologIA que sabe, também &conversa=1: os botões da Conversa e do Sair ficam no alto do
    painel, e a Conversa aberta fica no lugar da folha."""
    tela, versao = _da_cronologia()
    if not PAINEL_RE.fullmatch(tela):
        return None
    return tela + "/?painel=1" + ("&conversa=1" if public_door.versao_tupla(versao) >= (1, 97, 0) else "")


def estado(chave=None):
    """O que a tela mostra. chave: o login de quem está na tela, para dizer o que ele não leu na Conversa."""
    c, conversas = config.ler_config(), messages.ler_conversas()
    nums = c["pessoas"]
    pessoas = [{"id": p["id"], "nome": p["nome"], "numero": nums.get(p["id"], "")} for p in home_assistant.pessoas_ha()]
    pessoas += [{"id": k, "nome": k[7:].replace("_", " ").title(), "numero": v, "fora": True} for k, v in nums.items() if k not in {p["id"] for p in pessoas}]
    cc = public_door.certificado()
    reg = conversas["registro"]
    lista = context.APPS.publicos()
    todas = context.FERR.todas()
    for a in lista:  # o que cada app faz pelo CorrerIA: quantas ferramentas (e quantas gravam)
        fs = [f for f in todas if f["app"]["app"] == a["app"] and f["nome"] != ferramentas.PERGUNTAR]
        a.update(ferramentas=len(fs), gravam=sum(1 for f in fs if f["grava"]), erro=context.FERR.erros.get(a["app"], ""))
        # O que as ferramentas do app recebem (a foto para uma tarefa): a tela mostra o clipe por isso também
        a["guarda"] = sorted({t for f in fs for t in (f.get("anexo") or [])})
    return {
        "versao": settings.VERSAO,
        "config": {"numero_id": c["numero_id"], "token": config._fim(c["token"]), "segredo": config._fim(c["segredo"]), "verificacao": c["verificacao"],
                   "endereco": c["endereco"], "webhook": (c["endereco"] + "/webhook") if c["endereco"] else "", "ligado": c["ligado"], "whatsapp": config.wa_ligado(c)},
        "mcp": {"ligado": c["mcp"], "endereco": c["endereco_mcp"], "url": (c["endereco_mcp"] + "/mcp") if c["endereco_mcp"] else "",
                # O endereço público do conector é dele: o certificado confere com ele, não com o do webhook
                "cert_confere": public_door._cert_do_endereco(cc, c["endereco_mcp"])["cert_confere"],
                "pedidos": mcp_server.AUT.abertos() if c["mcp"] else [], "conexoes": [dict(x, leu=mcp_server.ACESSOS.publico(x["id"], x["criado"])) for x in mcp_server.AUT.conexoes()],
                "avisa": c["acesso_aviso"], "telas": c["mcp_telas"]},
        "voz": mcp_server.estado_voz(c),
        "celular": {"on": c["mandar_on"], "bloco": c["mandar_bloco"], "onde": from_phone.onde_guardar(), "quantos": len(from_phone.MANDADOS.esperando(chave)) if c["mandar_on"] else 0},
        "procurar": {"on": c["procurar_on"], "apps": [{"app": a["app"], "nome": a["nome"]} for a in house_search.procurar_apps()]},
        "ia": settings.ESTADO["ia"] or {"ok": None, "erro": "", "em": None, "simulada": context.AGENTE.simulada, "nome": home_assistant.nome_da_ia(c)},
        "ias": {"lista": home_assistant.ias_ha(), "escolhida": c["ia_entidade"], "pesquisa": c["ia_pesquisa"], "fotos": c["ia_fotos"]},
        # «Quem responde na Conversa»: as opções (o Claude direto só com a chave dele) e o modelo de cada uma
        "conversa_ia": {"escolhida": answer.quem_responde(c), "opcoes": [{"id": q, "nome": n, **({"modelo": context.MODELOS.nome(q, c[f"{q}_modelo"])} if q != "ha" else {}),
                                                                 # o que o OpenRouter não faz: pesquisar e, em alguns modelos, ler fotos
                                                                 **({"pesquisa": False, "imagens": context.MODELOS.reads_photos(q, c[f"{q}_modelo"])} if q == "openrouter" else {})}
                                                                for q, n in settings.QUEM_RESPONDE.items() if q == "ha" or c[f"{q}_chave"]],
                        "sentido": {"pode": bool(c["gemini_chave"]), "ligado": answer.sentido_ligado(c)}},
        "sensores": {"ligado": c["sensores"], "lista": sensors.sensores_validos(c)},
        # A casa do Home Assistant (o Assist); disponivel: só dentro do Home Assistant. O preço do kWh é o da Conta de luz do GerencIA
        # (kwh_gerencia: o GerencIA está ligado aqui)
        "casa": {"ligado": c["casa"], "disponivel": bool(settings.TOKEN), "kwh_preco": config.kwh_do_gerencia(),
                 "kwh_gerencia": any(a["app"] == "gerencia" for a in context.APPS.lista())},
        "recolher": c["recolher"], "apagar_dias": c["apagar_dias"], "cheia": c["cheia"], "ia_on": c["ia_on"],
        # O YouTube da Tela cheia (ligado) e a chave da busca (só o fim, ••••1234)
        "youtube": dict({"ligado": c["youtube_on"], "chave": config._fim(c["youtube_chave"])},
                        **({"cota": context.YT.cota_hoje(settings.agora_iso()[:10])} if c["youtube_chave"] else {})),
        "telegram": telegram_inbox.on_screen(c, reg),
        "radio": {"on": c["radio_on"], "site": tables.address("radio_browser_site")},
        "spotify": {"on": c["spotify_on"]}, "air": context.AIR.card(), "services": outside_keys.card(c, ["safe_browsing"] if context.SAFE_BROWSING.is_stopped else []), "tavily": context.TAVILY.card(),
        "leitor": context.CENTRAL.pages.card(c, [{"nome": u["nome"], "hoje": u["hoje"]} for u in context.CENTRAL.usado() if u["servico"] == "pagina" and u["hoje"]]),
        "graficos": {"ordem": c["graficos_ordem"], "ocultos": c["graficos_ocultos"]},
        "relatorio": {"ordem": c["relatorio_ordem"], "ocultos": c["relatorio_ocultos"]},
        # O Chrome virtual (disponivel: só no amd64; motivo: o porquê, fora dele)
        "chrome": context.CHROME.estado(),
        # O Gemini Notebook (o cliente só pelo fim; nenhum token volta)
        "notebook": dict(context.NB.publico(), ligado=c["notebook_on"]),
        # A conta do Google (o e-mail só pelo começo) e cada lista: a última vez, o link e o erro
        "google": dict(context.PLAN.publico(todas), ligado=c["planilhas_on"]),
        "emails": government_emails.emails_da_tela(chave, conversas),
        "rastreio": parcel_tracking.on_screen(), "paginas": page_watch.card(), "assuntos": topic_follow.card(),
        "agendas": context.AGENDAS.publico(), "outlook": public_door.outlook_da_tela(),
        # As chaves do Gemini e do Claude (só o fim), a central dos apps e o custo das chamadas diretas
        "central": providers.central_estado(c), "custo_ia": providers.custo_estado(),
        # O Quadro da Tela cheia (disponivel: dentro do Home Assistant, ou no computador, com os sensores de exemplo)
        "quadro": dict(c["quadro"], disponivel=bool(settings.TOKEN or settings.DEV), usar=c["quadros_on"], tempos=list(catalog.SEGUNDOS), max_sensores=catalog.MAX_SENSORES,
                       max_listas=catalog.MAX_LISTAS, max_pronta=catalog.MAX_PRONTA, some_visita=sorted(catalog.SOME_VISITA), modelos=screen.quadro_modelos(),
                       limites=tables.for_boards(),  # os campos dos quadros que avisam a partir de um número
                       placar_off=screen.quadro_desligado("placar"),  # As Recompensas desligadas na CronologIA
                       nasa=nasa.status(),
                       fotos=photos.screen_state(),  # Quantas fotos há, de onde vêm e o que falta
                       escondidos=sorted(catalog.DOS_APARELHOS) if context.AGENDAS.base == "site" else [],
                       proprios=sorted(catalog.VIS)),  # Os quadros com desenho próprio
        # As rondas: o prazo do aviso, os cômodos atrasados (conferidos de hora em hora) e as últimas 30 do histórico
        "rondas": {"ligado": config.rondas_ligadas(c), "escolha": c["rondas_on"], "avisar_dias": c["ronda_dias"], "prazos": c["ronda_prazos"], "hora": c["ronda_hora"], "para": c["ronda_para"], "celular": c["ronda_aviso"],
                   **notices._atrasados_para_tela(settings.ESTADO.get("rondas_atrasadas")),
                   "historico": [{"ronda": rounds.RONDAS[x["ronda"]]["nome"], "onde": x.get("onde") or "", "em": x["em"], "pessoa": x.get("pessoa") or "", "perguntas": x.get("perguntas") or 0} for x in round_steps.historico_rondas()[-30:][::-1]]},
        "resumo": {"dia": c["resumo"], "semana": c["resumo_semana"], "hora": c["resumo_hora"], "para": c["resumo_para"]},
        "aprovar": {"ligado": c["aprovar"], "para": c["aprovar_para"]},
        "pronto": bool(c["numero_id"] and c["token"] and c["segredo"]),
        "conta": settings.ESTADO["conta"],
        "webhook": {"https": bool(cc), "certificado": os.path.basename(cc[0]) if cc else "", "porta": settings.PORTA_WEBHOOK,
                    "verificado_em": settings.ESTADO["verificado_em"], "ultimo": settings.ESTADO["ultimo_webhook"],
                    "assinatura_errada": settings.ESTADO["assinatura_errada"], "saude": public_door.saudes(c),
                    # De quem é o certificado (e se é do endereço público) e a última conexão de fora
                    **public_door._cert_do_endereco(cc, c["endereco"]), "fora": dict(public_door.FORA),
                    # O túnel da Cloudflare (ligado na tela, a porta aberta e a última conexão por ele)
                    "tunel": {"ligado": c["tunel"], "porta": settings.PORTA_TUNEL, "aberto": bool(public_door.SERVIDOR_TUNEL["s"]), "em": public_door.tunel_em(),
                              "ip": public_door.ip_ha() if c["tunel"] else ""}},  # O IP de verdade no texto do Cloudflared
        "pessoas": pessoas,
        "apps": lista,
        "apps_desligados": context.APPS.desligados(),  # Os da família sem a opção CorrerIA ligada
        # O menu do Adicionar pelo CorrerIA: os 7 apps da família, cada um com ligado, tela, painel e novos (sem a chave)
        "adicionar": home_assistant.adicionar_com_tela(),  # Sem a tela no arquivo, a do Supervisor
        # O Falar de Integrações: a escolhida (ou a automática) para o microfone e para os áudios do WhatsApp
        "fala": context.FALA.status("ogg", c["fala"]),
        "fala_tela": tables.with_speech_notices(context.FALA.status("wav", c["fala"])),
        "fala_escolha": c["fala"],
        "preco_whatsapp": tables.whatsapp_price(),
        "registro": [r for r in reg if messages.canal_de(r) == "whatsapp"][:30],
        "registro_mcp": [dict(r, texto=ia.sem_ids(r.get("texto"))) for r in reg if messages.canal_de(r) == "mcp"][:30],  # Também nas gravadas antes
        "dados": store.dados_aviso(),  # Um arquivo dos dados que estragou
        "sem_banco": bool(store.BANCO.falhou),
        "backup_auto": c["backup_auto"],
        "avisos": {"parado": c["avisa_parado"], "modelo": c["modelo_aviso"], "para": c["modelo_para"], "urgente": c["urgente_aviso"],
                   **({"urgente_sem_ler": stale} if (stale := home_alerts.urgent_stale_since()) else {}),
                   "saiu": {"on": c["saiu_aviso"], "conta": c["saiu_conta"], "para": c["saiu_para"], "fora": c["saiu_fora"]},
                   "chegada": {"on": c["chegada_on"]},
                   "desp": {"on": c["desp_on"], "hora": c["desp_hora"], "folga": c["desp_folga"], "para": c["desp_para"]}},
        "caixas": {"on": c["falar_on"], "onde": c["falar_onde"], "que": c["falar_que"], "sino": c["falar_sino"], "de": c["falar_de"], "ate": c["falar_ate"]},
        "prog": coding.PROG.resumo(),
        "alexa": dict(alexa_devices.ALEXA.resumo(), compras=c["alexa_compras"], tarefas=c["alexa_tarefas"]),
        "aparencia": {"cor": c["cor"], "cor_dia": c["cor_dia"]},
        "atalho": atalho(),
        "uso_ia": store.USO.resumo(),
        "uso_pedido": answer.uso_pedido(),  # O tamanho dos últimos pedidos à IA
        "painel": (pn := painel()),
        "painel_cabecalho": bool(pn and pn.endswith("&conversa=1")),
        # O botão Visita é da CronologIA (pode: ela o tem)
        "visita": {"ligada": c["visita_on"], "agora": screen.visita_agora(c), "pode": bool(pn) and versao_painel() >= (1, 252, 0)},
        **({"nao_lidas": screen_chat.nao_lidas(chave, conversas)} if chave else {}),
    }
