"""O Falar: a fala vira texto."""
from shared import central_ai
import functools
import time
from shared import voice_input

from ai import meaning, requests_economia as requests, usage
from data import config
from integrations import correria_economia as correria, home_assistant
from services import options
import settings

# ---------- Falar: o áudio vai para a fala para texto do Home Assistant ----------
def central_fala(ia):
    """O nome do Gemini ou
    do ChatGPT do CorrerIA na Fala para texto, ou "" sem ele (a opção CorrerIA desligada aqui, ou o CorrerIA sem a chave)."""
    return central_ai.IAS[ia] if requests.correria_pronta() and central_ai.fala(meaning.CENTRAL_ARQ, ia) else ""


def central_texto(ia, pcm):
    """O que foi dito, pelo Gemini ou pelo ChatGPT do CorrerIA, com os tokens e o custo no Uso da IA."""
    inicio, uso, resultado = time.time(), None, "ok"
    try:
        r = central_ai.transcrever(meaning.CENTRAL_ARQ if requests.correria_pronta() else None, correria.correria_chave(), "economia", pcm, ia, log=settings.log)
        uso = r["uso"]
        return r["texto"]
    except central_ai.Erro as e:
        resultado = "cota" if e.codigo == "cota" else "erro"
        raise voice_input.ErroVoz(str(e)) from None
    finally:
        usage.registra_uso(usage.tarefa_ia("voz"), ia, 0, 0, 0, time.time() - inicio, resultado, uso)


VOZ = voice_input.Voz(settings.HA_API, settings.HA_WS, None, lambda *a: settings.log(" ".join(str(x) for x in a)), simulada=settings.VOZ_SIMULADA,
              texto_simulado="Compra leite integral, dois pacotes de café de 500 gramas e detergente", centrais={ia: (functools.partial(central_fala, ia), functools.partial(central_texto, ia)) for ia in central_ai.FALAS})


# o que fazer quando o Home Assistant não tem fala para texto (o voice_input.py, igual ao do GerencIA, tem o texto de antes; o app troca aqui, sem
# mexer no arquivo de todos)
VOZ_COMO = ("Para falar em vez de digitar, o Home Assistant precisa de um assistente de voz com fala para texto. Crie um no "
            "Home Assistant, em Configurações › Assistentes de voz. Com o Home Assistant Cloud, ele já vem pronto.")
VOZ_SEM_MOTOR = "Para falar, o Home Assistant precisa de um assistente de voz"


def voz_status():
    if not options.ia_ligada():
        return {"pronta": False, "motivo": "A IA está desligada em Mais › Configurações › Integrações."}
    VOZ.token = home_assistant.token_ha()
    if not VOZ.token and not settings.VOZ_SIMULADA:
        return {"pronta": False, "motivo": "Fora do Home Assistant não dá para falar."}
    escolha = str((config.ler_config().get("ia") or {}).get("voz") or "").strip() or None
    st = VOZ.status(escolha)
    if str(st.get("motivo") or "").startswith(VOZ_SEM_MOTOR):
        st["motivo"] = VOZ_COMO
    st["opcoes"] = [{"id": o["id"], "nome": o["nome"], "preferido": o["preferido"]} for o in st["opcoes"]]
    st["opcoes"] = central_ai.com_aviso(meaning.CENTRAL_ARQ, st["opcoes"])
    st["escolha"] = escolha or ""
    return st


def voz_texto(pcm):
    if not options.ia_ligada():
        raise settings.ErroBusca(options.IA_DESLIGADA)
    VOZ.token = home_assistant.token_ha()
    inicio = time.time()
    try:
        r = VOZ.texto(pcm, str((config.ler_config().get("ia") or {}).get("voz") or "").strip() or None)
    except voice_input.ErroVoz as e:
        settings.log(f"Falar: {e}")
        raise settings.ErroBusca(VOZ_COMO if str(e).startswith(VOZ_SEM_MOTOR) else str(e)) from e
    settings.log(f"Falar: {len(pcm) / 32000:.1f} s de áudio, texto em {time.time() - inicio:.1f} s ({r.get('nome') or 'fala para texto'})")
    return r
