"""O Falar: a fala vira texto."""
from shared import central_ai
import functools
import os
import time
from shared import voice_input

from ai import requests_gerencia as requests, usage
from data import store
from integrations import apps
import settings

# ---------------------------------------------------------------- Falar (fala para texto do Home Assistant)

def central_fala(ia):
    """O nome do Gemini ou
    do ChatGPT do CorrerIA na Fala para texto, ou "" sem ele (a opção CorrerIA desligada aqui, ou o CorrerIA sem a chave)."""
    return central_ai.fala(requests.CENTRAL_ARQ if apps.correria_ligada() else None, ia)


def central_texto(ia, pcm):
    """O que foi dito, pelo Gemini ou pelo ChatGPT do CorrerIA, com os tokens e o custo no Uso da IA."""
    t0, uso, resultado, erro = time.time(), None, "ok", ""
    try:
        r = central_ai.transcrever(requests.CENTRAL_ARQ if apps.correria_ligada() else None, apps.CORRERIA.chave(), "gerencia", pcm, ia, log=settings.log)
        uso = r["uso"]
        return r["texto"]
    except central_ai.Erro as e:
        resultado, erro = "cota" if e.codigo == "cota" else "erro", str(e)
        raise voice_input.ErroVoz(erro) from None
    finally:
        try:
            usage.registrar_uso("voz", ia, 0, 0, 0, time.time() - t0, resultado, erro, uso=uso)
        except Exception as e:  # noqa: BLE001
            settings.log("Uso da IA:", e)


VOZ = voice_input.Voz(settings.HA_API, settings.HA_WS, settings.TOKEN, settings.log, simulada=settings.IA_MOCK and not os.environ.get("GERENCIA_HA_WS"),
              texto_simulado="Gastei 45 reais no mercado hoje no cartão e recebi 150 do João pelo Pix", centrais={ia: (functools.partial(central_fala, ia), functools.partial(central_texto, ia)) for ia in central_ai.FALAS})


def voz_status():
    if not usage.ia_ligada():
        return {"pronta": False, "motivo": "A IA está desligada em Mais › Configurações › Integrações."}
    if not settings.TOKEN and not settings.IA_MOCK:
        return {"pronta": False, "motivo": "Fora do Home Assistant não dá para falar."}
    st = VOZ.status(store.ler()["ajustes"].get("voz_motor") or "")
    if str(st.get("motivo") or "").startswith(settings.VOZ_SEM_MOTOR):
        st["motivo"] = settings.VOZ_COMO
    st["opcoes"] = central_ai.com_aviso(requests.CENTRAL_ARQ, st["opcoes"])
    return st


def voz_texto(pcm):
    if not usage.ia_ligada():
        raise ValueError("A IA está desligada. Para usar, ligue em Mais › Configurações › Integrações.")
    t0 = time.time()
    try:
        r = VOZ.texto(pcm, store.ler()["ajustes"].get("voz_motor") or "")
    except voice_input.ErroVoz as e:
        settings.log("Falar:", e)
        raise ValueError(settings.VOZ_COMO if str(e).startswith(settings.VOZ_SEM_MOTOR) else str(e)) from None
    settings.log(f"Falar: {len(pcm) / 32000:.1f}s de áudio, texto em {time.time() - t0:.1f}s ({r.get('nome') or 'fala para texto'})")
    return r
