"""É golpe?."""
import re
import time

from integrations import house_assist
from services import scam_signs
from ai import ai_correria as ia
from ai import provider_apis
from ai import answer, home_ai
from services import config, government_emails
import context
import settings

# ----------------------------------------------------------------
# A resposta é montada pelo scam_signs.py, com os fatos conferidos daqui, e não pela IA: ela só lê o print e acha trechos. A mensagem suspeita é
# dado: não vai para a IA da conversa, nem agora nem nas próximas perguntas (golpe.NA_HISTORIA)
GOLPE_PEDE, GOLPE_FOTO, GOLPE_SEG = {}, {}, 600  # {chave: quando perguntou sem mandar a mensagem}; {chave: (quando, as fotos)}: só na memória


def sinais_de_golpe(texto, do_print=False):
    """A resposta do scam_signs.py para uma mensagem. Sem a IA, ou se ela não responde, vão os fatos e os sinais achados daqui."""
    achados = {}
    if config.ler_config()["ia_on"]:
        try:
            achados = scam_signs.confere(government_emails.ia_dos_emails(scam_signs.instrucoes(texto), scam_signs.ESTRUTURA, "golpe", "é golpe?"), texto)
        except (ia.ErroIA, provider_apis.ErroProvedor, OSError, ValueError) as e:
            settings.log("É golpe?: a IA não leu a mensagem:", e)
    return scam_signs.conferir(texto, da_ia=achados, do_print=do_print, da_lista=context.SAFE_BROWSING.lines(texto))["texto"]


def e_golpe(chave, texto, fotos=(), antes="", encaminhada=False):
    """A resposta do «É golpe?», ou None: a mensagem não é sobre isso e segue o caminho dela. fotos: as desta mensagem. antes: a última
    mensagem da pessoa, para o «é golpe?» que vem depois. encaminhada: a que a pessoa encaminhou no WhatsApp vale sem a pergunta, se há um sinal."""
    agora = time.time()
    for d in (GOLPE_PEDE, GOLPE_FOTO):
        for k in [k for k, v in list(d.items()) if agora - (v[0] if isinstance(v, tuple) else v) > GOLPE_SEG]:
            d.pop(k, None)
    pediu = GOLPE_PEDE.pop(chave, None) is not None
    fotos = [f for f in fotos if len(str(f.get("b64") or "")) < 8_000_000][:3]
    if fotos:
        while len(GOLPE_FOTO) >= 10:
            GOLPE_FOTO.pop(next(iter(GOLPE_FOTO)))
        GOLPE_FOTO[chave] = (agora, fotos)
    pergunta, msg = scam_signs.separar(texto)
    tem = scam_signs.tem_o_que_conferir(msg)
    if fotos and (pergunta or pediu):
        return _golpe_do_print(chave, fotos, msg if tem else "")
    if pergunta == "forte" and (tem or len(msg) >= 40) or pergunta == "fraca" and tem or pediu and (tem or encaminhada or len(msg) >= 60):
        return _golpe_do_texto(chave, msg)
    if pergunta == "forte":
        if chave in GOLPE_FOTO:
            return _golpe_do_print(chave, GOLPE_FOTO[chave][1], "")
        if antes != scam_signs.NA_HISTORIA and scam_signs.tem_o_que_conferir(antes):
            return _golpe_do_texto(chave, antes)
        GOLPE_PEDE[chave] = agora
        return scam_signs.JA_DISSE if antes == scam_signs.NA_HISTORIA else scam_signs.PEDE
    if tem:
        GOLPE_FOTO.pop(chave, None)  # a próxima «é golpe?» é sobre esta mensagem, não sobre a foto de antes
    if encaminhada and scam_signs.suspeita(msg):
        return _golpe_do_texto(chave, msg)
    return None


def _golpe_do_texto(chave, msg):
    answer.PASSOS[chave] = "Conferindo a mensagem…"
    return sinais_de_golpe(msg)


def _golpe_do_print(chave, fotos, msg):
    answer.PASSOS[chave] = "Lendo o print…"
    GOLPE_FOTO.pop(chave, None)
    try:
        lido = home_ai.ler_arquivo_ia(list(fotos), scam_signs.LER_PRINT)
    except (ia.ErroIA, provider_apis.ErroProvedor) as e:
        GOLPE_PEDE[chave] = time.time()  # o texto que vier depois é o da mensagem
        return f"Não consegui ler o print. {e} Cole o texto da mensagem aqui."
    if len(lido) < 8 or re.match(r"sem texto\b", house_assist.dobrar(lido)):
        GOLPE_PEDE[chave] = time.time()
        return "Não achei texto no print. Cole a mensagem aqui."
    answer.PASSOS[chave] = "Conferindo a mensagem…"
    return sinais_de_golpe(f"{msg}\n{lido}".strip(), do_print=True)


def texto_e_golpe(args):
    """A correria_e_golpe: a mesma resposta, para a IA contar."""
    msg = str(args.get("mensagem") or "").strip()
    if not msg:
        raise ValueError("mensagem: o texto da mensagem suspeita, como chegou.")
    return f"{sinais_de_golpe(msg)}\n\n({scam_signs.PARA_IA})"
