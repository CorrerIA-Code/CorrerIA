"""O que chega pelo WhatsApp e pelo Telegram: a mensagem, a foto e a ronda. O endereço de quem escreveu (de) diz o canal; o telegram_inbox.py entrega a
mensagem do Telegram no formato da Meta, e daqui em diante o caminho é um só."""
import base64
import contextlib
from shared import access_control
from shared import speech_text
import os
import re
import threading
import time

from helpers import messengers
from integrations import apps
from integrations import house_assist
from services import scam_signs
from ai import ai_correria as ia
from services import rounds
from integrations import whatsapp
from ai import answer, app_tools, mcp_server
import context
from integrations import home_assistant, whatsapp_account
from services import config, home_alerts, messages, round_steps, scam_check
import settings


def enviar(wa, para, pessoa, texto, app=None, botoes=None):
    canal, nome = messages.channel_of(para)
    try:
        if botoes:
            try:  # O Sim e o Não em botões; se o serviço recusar, vai o texto (escrever sim também vale)
                wa.send_buttons(para, texto, botoes)
            except messengers.MessengerError as e:
                settings.log(f"{nome} (botões):", e.technical)
                wa.send_text(para, texto)
        else:
            wa.send_text(para, texto)
        messages.registrar("enviada", pessoa["nome"], whatsapp.para_whatsapp(texto), app["nome"] if app else "", canal=canal)
    except messengers.MessengerError as e:
        messages.registrar("erro", nome, str(e), canal=canal)
        settings.log(f"{nome}:", e.technical)


@contextlib.contextmanager
def only_open_modules(address, person):
    """No Telegram, a pessoa só alcança os módulos que o login dela abre, como na tela. O WhatsApp não passa por essa escolha (o manual, Quem abre este módulo)."""
    if messengers.is_telegram(address):
        login = next((p["usuario"] for p in home_assistant.pessoas_ha() if p["id"] == person["id"]), "")
        apps.sem_abrir(k for k, _, _ in apps.FAMILIA if not access_control.abre(settings.SHARE_DIR, k, login))
    try:
        yield
    finally:
        apps.sem_abrir(())


def tratar(m, nome_perfil, c):
    """Uma mensagem recebida: confere quem mandou, marca como lida, pergunta ao app e responde."""
    if messages.ja_vista(m["id"]):
        return None
    de = str(m["from"])
    texto = whatsapp.texto_da_mensagem(m)
    pessoa = home_assistant.pessoa_do_numero(de, c)
    if not pessoa:
        messages.registrar("bloqueada", nome_perfil or messages.mascarar(de), texto if texto is not None else f"[{m.get('type')}]")
        settings.log("WhatsApp: mensagem de um número sem cadastro (", messages.mascarar(de), ")")
        return None
    if not config.wa_ligado(c):  # O WhatsApp desligado no CorrerIA: nada é respondido nem guardado
        return None
    if not c["ligado"]:
        messages.registrar("recebida", pessoa["nome"], (texto or f"[{m.get('type')}]") + " (respostas pausadas)")
        return None
    wa = whatsapp_account.conta(c)
    with settings.travas_numero[messages.sender_key(de)]:
        try:
            wa.lida(m["id"])
        except whatsapp.ErroWhatsApp:
            pass  # sem os tracinhos azuis: a resposta vai do mesmo jeito
        return answer_message(wa, m, de, pessoa, c)


def answer_message(wa, m, de, pessoa, c):
    """A mensagem de quem pode conversar, no formato da Meta, na vez da pessoa: o texto, o botão, o áudio, a foto ou o PDF. wa: o WhatsApp ou o bot do Telegram."""
    with only_open_modules(de, pessoa):
        canal, nome = messages.channel_of(de)
        texto, tipo = whatsapp.texto_da_mensagem(m), m.get("type")
        if not c["ia_on"]:  # Sem a IA, nem o áudio vai para a fala para texto, nem a foto e o PDF para a IA de um app
            messages.registrar("recebida", pessoa["nome"], texto if texto is not None else f"[{tipo}]", canal=canal)
            enviar(wa, de, pessoa, config.IA_DESLIGADA, {"app": "_ia", "nome": "CorrerIA"})
            return None
        if tipo in ("image", "document"):
            return tratar_anexo(wa, m, de, pessoa)
        if tipo == "audio":
            try:
                bruto, _ = wa.download((m.get("audio") or {}).get("id"))
                texto = context.FALA.texto(bruto, "ogg", config.ler_config()["fala"])
            except (messengers.MessengerError, speech_text.ErroFala) as e:
                messages.registrar("recebida", pessoa["nome"], "[áudio]", canal=canal)
                if isinstance(e, messengers.MessengerError):  # O serviço não deu o áudio: o motivo fica no registro
                    settings.log(f"{nome} (áudio):", e.technical)
                if isinstance(e, messengers.MessengerError) or e.de_novo:
                    enviar(wa, de, pessoa, "Não consegui ouvir o áudio. Mande de novo ou escreva a pergunta, por favor.")
                    return None
                enviar(wa, de, pessoa, f"Não consegui ouvir o áudio: {str(e).rstrip('.')}. Escreva a pergunta, por favor.")
                return None
            messages.registrar("recebida", pessoa["nome"], f"[áudio] {texto}", canal=canal)
            return responder_texto(wa, de, pessoa, texto, ja_registrada=True)
        if texto is None:
            messages.registrar("recebida", pessoa["nome"], f"[{app_tools.ROTULO.get(tipo, tipo)}]", canal=canal)
            enviar(wa, de, pessoa, app_tools.SO_TEXTO)
            return None
        return responder_texto(wa, de, pessoa, texto, mudanca=whatsapp.mudanca_do_botao(m), encaminhada=whatsapp.encaminhada(m))


def responder_texto(wa, de, pessoa, texto, ja_registrada=False, mudanca="", fotos=(), encaminhada=False):
    """Uma pergunta em texto (ou o que a pessoa disse no áudio): vai para o app do assunto e a resposta volta. mudanca: o código da mudança do botão
    tocado. fotos: as que vieram com ela; encaminhada: a pessoa encaminhou de outra conversa."""
    texto = texto.strip()[:2000]
    if not texto:
        return None
    if not ja_registrada:
        messages.registrar("recebida", pessoa["nome"], texto, canal=messages.channel_of(de)[0])
    if not config.ler_config()["ia_on"]:  # Sem a IA, não há quem responda
        enviar(wa, de, pessoa, config.IA_DESLIGADA, {"app": "_ia", "nome": "CorrerIA"})
        return
    k = messages.conversation_key(de)
    if mudanca and (waiting := answer.pendente_id(k)) != mudanca:  # O Sim é da mudança que está em cima dele
        enviar(wa, de, pessoa, answer.TROCADA if waiting else answer.NAO_ESPERA, {"app": "_ia", "nome": "CorrerIA"})
        return
    diz = None if mudanca else scam_check.e_golpe(k, texto, fotos, antes=next((str(m.get("texto") or "") for m in reversed(messages.historico(de)) if m.get("papel") == "eu"), ""), encaminhada=encaminhada)
    answer.PASSOS.pop(k, None)
    if diz is not None:  # O texto de fora não fica na conversa que a IA lê
        answer.guardar_pendente(k, None)
        eu_app = {"app": "_ia", "nome": "CorrerIA"}
        messages.guardar_conversa(de, texto if diz in (scam_signs.PEDE, scam_signs.JA_DISSE) else scam_signs.NA_HISTORIA, scam_signs.sem_trechos(diz), eu_app)
        enviar(wa, de, pessoa, diz, eu_app)
        return
    rw = ronda_whatsapp(de, pessoa, texto)  # «ronda», «próxima», «voltar» e «sair»
    if rw:
        messages.guardar_conversa(de, texto, rw[0], {"app": "_ia", "nome": "CorrerIA"})
        enviar(wa, de, pessoa, rw[0], {"app": "_ia", "nome": "CorrerIA"}, botoes=rw[1])
        return
    confirmar = []
    resposta, app = answer.responder_pergunta(texto, pessoa, de, confirmar, mudanca)
    if app:
        messages.guardar_conversa(de, texto, resposta, app, usou=getattr(settings.CANAL, "usou", None))
    em_ronda = k in round_steps.RONDAS_ATIVAS
    enviar(wa, de, pessoa, resposta, app, botoes=answer.sim_nao() if confirmar else BOTOES_RONDA if em_ronda else None)
    return None


# As rondas pelo WhatsApp e pelo Telegram. «ronda» mostra as rondas; «ronda da noite» (ou «ronda da casa sala») começa; cada etapa chega com os botões
# Próxima e Sair; «voltar» volta uma. O que a pessoa responde no meio vai para a IA com o contexto da etapa. Nada é mandado sem a pessoa
# escrever (a regra das 24 horas da Meta): cada etapa é a resposta a uma mensagem dela.
RONDA_WA_RE = re.compile(r"^(?:quero |vamos |bora )?(?:fazer |faz |comecar |comeca |iniciar |inicia )?(?:a |as |uma )?rondas?\b[\s:,-]*(.*)$")
PROXIMA_RE = re.compile(r"^(proxima|proximo|seguir|segue|pular|pula|continuar|continua|avancar|avanca)$")
VOLTAR_RE = re.compile(r"^(voltar|volta|anterior)$")
SAIR_RONDA_RE = re.compile(r"^(sair|sai|parar|para|encerrar|chega)( d?a ronda)?$")
BOTOES_RONDA = (("proxima", "Próxima"), ("sair", "Sair da ronda"))
RONDAS_WA = {}  # "wa:<número>" -> a escolha que espera a resposta: {"rondas": [ids]} ou {"ronda": id}
RONDA_WA_HORAS = 2  # uma ronda parada há mais que isso acaba sozinha
_ARTIGO_RE = re.compile(r"^(da|do|de|das|dos|na|no|em|a|o)\s+")


def _sem_artigo(t):
    return _ARTIGO_RE.sub("", t.strip())


def _ronda_pelo_nome(disps, resto):
    """(a ronda, o que sobrou do texto) pelo nome sem «Ronda» e sem o artigo («da noite», «noite», «de compras»); (None, resto) sem achar."""
    alvo = _sem_artigo(resto)
    for d in sorted(disps, key=lambda x: -len(x["nome"])):
        chave = _sem_artigo(house_assist.dobrar(d["nome"]).replace("ronda", "", 1))
        if chave and (alvo == chave or alvo.startswith(chave + " ")):
            return d, alvo[len(chave):].strip()
    return None, resto


def _lista_numerada(titulo, nomes, fim):
    return "\n".join([titulo] + [f"{i}. {n}" for i, n in enumerate(nomes, 1)] + [fim])


def ronda_whatsapp(de, pessoa, texto):
    """Uma mensagem que é das rondas: (a resposta, os botões) ou None (não é: segue para a IA)."""
    k = messages.conversation_key(de)
    if not config.rondas_ligadas():  # As rondas desligadas: tudo segue para a IA
        round_steps.sair_da_ronda(k)
        RONDAS_WA.pop(k, None)
        return None
    t = re.sub(r"\s+", " ", house_assist.dobrar(texto)).strip().rstrip(".!?").strip()
    r = round_steps.RONDAS_ATIVAS.get(k)
    if r and time.time() - r.get("em", 0) > RONDA_WA_HORAS * 3600:
        round_steps.sair_da_ronda(k)
        r = None
    esc = RONDAS_WA.pop(k, None)
    if r:
        nome = rounds.RONDAS.get(r["id"], {}).get("nome", "Ronda")
        if SAIR_RONDA_RE.match(t):
            round_steps.sair_da_ronda(k)
            return f"Saí da {nome}.", None
        if PROXIMA_RE.match(t):
            if r["i"] + 1 >= len(r["etapas"]):
                round_steps.sair_da_ronda(k)
                round_steps.anotar_ronda(r["id"], r["onde"], pessoa, len(r["etapas"]))
                threading.Thread(target=lambda: mcp_server._tentar(home_alerts.ronda_acabou, r["id"], r["onde"], pessoa), daemon=True).start()
                return f"{nome}{' · ' + r['onde'] if r['onde'] else ''} concluída.", None
            r["i"] += 1
            return _ronda_wa_etapa(k, de, r, pessoa)
        if VOLTAR_RE.match(t):
            r["i"] = max(0, r["i"] - 1)
            return _ronda_wa_etapa(k, de, r, pessoa)
    m = RONDA_WA_RE.match(t)
    if not m and not esc:
        return None
    disps = round_steps.rondas_disponiveis(pessoa) if context.FERR.tem() else []
    if not disps:
        return (f"Nenhuma ronda disponível. {app_tools.LIGAR_APPS}", None) if m else None
    d, resto, do_comodo = None, "", False
    if m:
        resto = m.group(1).strip()
        if not resto:
            RONDAS_WA[k] = {"rondas": [x["id"] for x in disps]}
            return _lista_numerada("Qual ronda?", [x["nome"] for x in disps], "Responda com o número ou o nome."), None
        d, resto = _ronda_pelo_nome(disps, resto)
        if not d:
            RONDAS_WA[k] = {"rondas": [x["id"] for x in disps]}
            return _lista_numerada("Não achei essa ronda. As que há:", [x["nome"] for x in disps], "Responda com o número ou o nome."), None
    elif "rondas" in esc:  # a resposta ao «Qual ronda?»
        ids = [i for i in esc["rondas"] if any(x["id"] == i for x in disps)]
        if t.isdigit():
            d = next((x for x in disps if 1 <= int(t) <= len(ids) and x["id"] == ids[int(t) - 1]), None)
        else:
            d, resto = _ronda_pelo_nome(disps, t)
        if not d:
            return None
    else:  # a resposta ao «Qual cômodo?»
        d = next((x for x in disps if x["id"] == esc["ronda"]), None)
        if not d:
            return None
        resto, do_comodo = t, True
    onde = ""
    if not d["sem_onde"]:
        alvo = _sem_artigo(resto)
        if alvo.isdigit() and 1 <= int(alvo) <= len(d["onde"]):
            onde = d["onde"][int(alvo) - 1]
        elif alvo:
            onde = (next((c for c in d["onde"] if house_assist.dobrar(c) == alvo), None) or next((c for c in d["onde"] if house_assist.dobrar(c).startswith(alvo)), None)
                    or (alvo.title()[:60] if d["livre"] else ""))
        if not onde:
            if do_comodo and alvo:  # não é um cômodo: a mensagem é outra coisa
                return None
            RONDAS_WA[k] = {"ronda": d["id"]}
            return (f"{d['nome']}: qual cômodo? Escreva o nome." if d["livre"]
                    else _lista_numerada(f"{d['nome']}: qual cômodo?", d["onde"], "Responda com o número ou o nome.")), None
    etapas = [e["id"] for e in d["etapas"] if rounds.vale_em(rounds.etapa_de(d["id"], e["id"]), onde)]
    if not etapas:
        return "Nenhuma pergunta desta ronda vale neste cômodo.", None
    r = round_steps.RONDAS_ATIVAS[k] = {"id": d["id"], "onde": onde, "i": 0, "etapas": etapas, "opcoes": d["opcoes"]}
    return _ronda_wa_etapa(k, de, r, pessoa)


def _ronda_wa_etapa(k, de, r, pessoa):
    r["em"] = time.time()
    answer.guardar_pendente(k, None)  # mudou de etapa: o que esperava o sim da anterior não vale mais
    rot, texto, _nomes, confirmar, _link = round_steps._ronda_etapa(r, k, messages.historico(de), pessoa, *messages.channel_of(de))
    round_steps.guardar_ronda(k)
    return f"*{rot}*\n{whatsapp.para_whatsapp(texto)}", answer.sim_nao() if confirmar else BOTOES_RONDA


# O álbum do WhatsApp e o do Telegram chegam como uma mensagem por foto (a legenda só na primeira). As fotos que chegam em seguida, até ALBUM_SEG segundos uma da
# outra, ficam juntas e a IA responde uma vez só, com todas à mão.
ALBUM = {}
ALBUM_SEG = float(os.environ.get("CORRERIA_ALBUM_SEG", "4"))
ALBUM_TRAVA = threading.Lock()


def album_juntar(wa, de, pessoa, foto, legenda):
    k = messages.conversation_key(de)
    with ALBUM_TRAVA:
        a = ALBUM.get(k)
        if a and a.get("timer"):
            a["timer"].cancel()
        if not a:
            a = ALBUM[k] = {"fotos": [], "legendas": []}
        a["fotos"].append(foto)
        if legenda:
            a["legendas"].append(legenda)
        a.update(wa=wa, pessoa=pessoa)
        if ALBUM_SEG > 0:
            a["timer"] = threading.Timer(ALBUM_SEG, album_fechar, (k, de))
            a["timer"].daemon = True
            a["timer"].start()
            return None
    return album_fechar(k, de)


def album_fechar(k, de):
    # na vez da pessoa, como o tratar: o álbum que fecha enquanto o «sim» de outra mensagem é tratado não pode guardar o pendente dele por
    # cima
    with settings.travas_numero[messages.sender_key(de)]:
        with ALBUM_TRAVA:
            a = ALBUM.pop(k, None)
        if not a:
            return None
        answer.guardar_foto(k, a["fotos"])
        n = min(len(a["fotos"]), answer.MAX_FOTOS)
        texto = "\n".join(a["legendas"])[:2000] or ("Mandei uma foto." if n == 1 else f"Mandei {n} fotos.")
        canal, nome = messages.channel_of(de)
        try:
            with a["wa"].typing(de), only_open_modules(de, a["pessoa"]):
                return responder_texto(a["wa"], de, a["pessoa"], texto, ja_registrada=True, fotos=a["fotos"])
        except Exception as e:  # noqa: BLE001  (fora da linha do webhook: o erro vai para o registro)
            settings.log(f"{nome}: erro ao responder às fotos:", e)
            messages.registrar("erro", "CorrerIA", str(e), canal=canal)
            return None


def tratar_anexo(wa, m, de, pessoa):
    """Uma foto ou um documento (PDF): vai para o app do assunto que lê esse tipo (pela legenda, pela última conversa
    ou o primeiro), junto com a legenda; o app lê com a IA e responde."""
    tipo = m.get("type")
    info = m.get(tipo) or {}
    legenda = str(info.get("caption") or "").strip()[:2000]
    mime = str(info.get("mime_type") or "").split(";")[0].strip().lower()
    nome = str(info.get("filename") or "")[:120]
    rot = app_tools.ROTULO.get(tipo, tipo)
    k, (canal, canal_nome) = messages.conversation_key(de), messages.channel_of(de)
    messages.registrar("recebida", pessoa["nome"], f"[{rot}] {legenda}".strip(), canal=canal)
    no_album = k in ALBUM  # A foto seguinte do mesmo álbum vai junto com a primeira
    # O print do «é golpe?» vai pelo mesmo caminho; o arquivo sem essa pergunta segue para o app das notas e contas
    print_ = mime in ia.LEITURA["anexo"] and (time.time() - scam_check.GOLPE_PEDE.get(k, 0) < scam_check.GOLPE_SEG or bool(scam_signs.separar(legenda)[0]))
    if no_album or print_ or answer.foto_para_ferramenta(legenda, mime, messages.ultimo_app(de)):
        # Uma foto para guardar (numa tarefa): fica à mão e a IA com as ferramentas decide onde
        try:
            bruto, tipo_meta = wa.download(info.get("id"))
        except messengers.MessengerError as e:
            messages.registrar("erro", canal_nome, str(e), canal=canal)
            settings.log(f"{canal_nome} (arquivo):", e.technical)
            enviar(wa, de, pessoa, f"Não consegui pegar o arquivo. {e}")
            return None
        foto = {"tipo": tipo_meta or mime, "nome": nome or "foto", "b64": f"data:{tipo_meta or mime};base64," + base64.b64encode(bruto).decode()}
        return album_juntar(wa, de, pessoa, foto, legenda)
    app = context.APPS.escolher(legenda, messages.ultimo_app(de), tipo=mime)
    if not app:
        enviar(wa, de, pessoa, app_tools.NAO_LE if context.APPS.lista() else app_tools.SEM_APP)
        return None
    answer.guardar_pendente(k, None)  # uma foto no meio desfaz a mudança que esperava o sim
    try:
        bruto, tipo_meta = wa.download(info.get("id"))
    except messengers.MessengerError as e:
        messages.registrar("erro", canal_nome, str(e), canal=canal)
        settings.log(f"{canal_nome} (arquivo):", e.technical)
        enviar(wa, de, pessoa, f"Não consegui pegar o arquivo. {e}")
        return None
    anexo = {"tipo": tipo_meta or mime, "nome": nome, "b64": f"data:{tipo_meta or mime};base64," + base64.b64encode(bruto).decode()}
    scam_check.e_golpe(k, "", [anexo])  # só guarda, para o «é golpe?» que vier logo depois
    try:
        resposta = context.APPS.perguntar(app, legenda, messages.historico(de), pessoa, timeout=300, anexo=anexo)
    except apps.ErroApp as e:
        messages.registrar("erro", app["nome"], str(e), canal=canal)
        resposta = f"Não consegui falar com o {app['nome']} agora. Tente de novo daqui a pouco."
    messages.guardar_conversa(de, f"[{rot}] {legenda}".strip(), resposta, app)
    enviar(wa, de, pessoa, resposta, app)
    return None


def receber(corpo):
    """O que a Meta mandou no webhook (já com a assinatura conferida)."""
    c = config.ler_config()
    for numero_id, m, nome in whatsapp.mensagens(corpo):
        if c["numero_id"] and numero_id and numero_id != c["numero_id"]:
            continue  # de outro número da mesma conta da Meta
        try:
            tratar(m, nome, c)
        except Exception as e:  # noqa: BLE001  (uma mensagem com problema não derruba as outras)
            settings.log("WhatsApp: erro ao tratar a mensagem:", e)
            messages.registrar("erro", "CorrerIA", str(e))
    for para, erro in whatsapp.falhas(corpo):
        messages.registrar("erro", "WhatsApp", f"Não chegou para {(home_assistant.pessoa_do_numero(para, c) or {}).get('nome') or messages.mascarar(para)}: {erro}")
