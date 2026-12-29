"""O que a pessoa manda do celular para a casa."""
from shared import access_control
import contextlib
import json
import os
import re
import threading
import time
from datetime import datetime

from integrations import apps
from services import approvals
from integrations import notify_correria as avisos
from integrations import phone_share
from shared import ws_ha
from ai import mcp_server
import context
from data import store
from integrations import home_assistant
from services import access, config, home_alerts, notices, state
import settings
from board import now

# Mandar do celular para a casa (as regras são do phone_share.py). O Home Assistant avisa o que um celular compartilhou; o CorrerIA pergunta
# «Onde guardar?» no celular de quem mandou e guarda pela ferramenta do app escolhido, em nome dessa pessoa e só nos apps que ela abre.
# Nenhuma IA lê o que chegou.
CELULAR_ARQ = os.path.join(settings.DATA_DIR, "do_celular.json")  # fora do backup: vale por poucos dias
MANDADOS = phone_share.Mandados(lambda: store.ler_json(CELULAR_ARQ).get("itens"), lambda L: store.gravar_arquivo(CELULAR_ARQ, json.dumps({"itens": L}, ensure_ascii=False)))
GUARDAR_EM = {"compras": ("economia", "Lista de compras"), "memoria": ("memoria", "MemorIA"), "quero": ("odisseia", "Quero ver")}  # na ordem dos botões
BLOCO_DO_CELULAR = "Do celular"
_ouve_celular = {"linha": None}


@contextlib.contextmanager
def como_login(login):
    """Fora de um pedido da tela: só os apps que esse login abre."""
    apps.sem_abrir(k for k, _, _ in apps.FAMILIA if not access_control.abre(settings.SHARE_DIR, k, login))
    apps.quem_pede(login)
    try:
        yield
    finally:
        apps.sem_abrir(())
        apps.quem_pede("")


def onde_guardar():
    """Os lugares que valem para quem pede, na ordem: [{id, app, nome}]."""
    ligados = {a["app"] for a in context.APPS.lista() if a.get("ferramentas")}
    return [{"id": k, "app": app, "nome": nome} for k, (app, nome) in GUARDAR_EM.items() if app in ligados]


def janelas_do_celular():
    """Os apps cuja janela de cadastro abre com o nome já escrito (o janela_com do integracao.json deles): [{v, app, nome}]."""
    tipos, out = {"cronologia": "evento", "resolvia": "item"}, []
    for a in home_assistant.adicionar_com_tela():
        t = tipos.get(a["app"])
        if t and a["ligado"] and a["tela"] and "nome" in (store.ler_json(os.path.join(settings.SHARE_DIR, a["app"], "integracao.json")).get("janela_com") or []):
            out += [{"v": f"{a['app']}:{t}", "app": a["app"], "nome": n["nome"]} for n in a["novos"] if n["tipo"] == t]
    return out


def celular_tela(login):
    """Mais › Do celular."""
    with contextlib.suppress(OSError):
        ouvir_celular()
    return {"itens": [{"id": x["id"], "nome": x["nome"], "url": x["url"], "site": phone_share.site(x["url"]), "texto": x["texto"], "em": datetime.fromtimestamp(x["em"]).isoformat(timespec="seconds")}
                      for x in MANDADOS.esperando(login)], "onde": onde_guardar(), "janelas": janelas_do_celular()}


def _gente_do_login(login):
    """A pessoa desse login, com os celulares dela; None sem ela."""
    return next((p for p in notices.pessoas_com_celular(True) if login and p["usuario"] == login), None)


def _aviso_do_celular(x, titulo, texto, botoes_=None, assunto="celular"):
    """Manda, ou troca, o aviso em cada celular de quem mandou. Algum foi?"""
    eu, url, foi = _gente_do_login(x["login"]), state.atalho(), False
    for cel in (eu or {}).get("celulares") or []:
        corpo = avisos.corpo(titulo, texto, f"correria-celular-{x['id']}", url and access.ACESSO.pode(x["login"]) and f"{url}/celular/{x['id']}" or None, grupo="correria-celular", canal=phone_share.TITULO)
        if botoes_:
            corpo["data"].update(importance="high", priority="high", ttl=0, actions=home_alerts.BOTOES.novos(assunto, x["id"], botoes_, {x["login"]: {"id": eu["id"], "nome": eu["nome"]}},
                                                  time.time() + (phone_share.GUARDA_DIAS * 86400 if assunto == "celular" else phone_share.DESFAZ_ATE)))
        foi = mcp_server.mandar_aprovar(cel, corpo, phone_share.TITULO) or foi
    return foi


def chegou_do_celular(evento):
    """O evento do Home Assistant: guarda, acha o nome e pergunta onde guardar."""
    veio = phone_share.ler(evento)
    if not veio or not config.ler_config()["mandar_on"]:
        return None
    if not _gente_do_login(veio["login"]):
        settings.log(f"{phone_share.TITULO}: o login que mandou não é de uma pessoa da casa no Home Assistant.")
        return None
    x = MANDADOS.por({**veio, "nome": phone_share.nome(veio)})
    if not x:
        return None
    if x["url"]:  # o título da página diz melhor o que é; se ela não abre, fica o nome que veio do celular
        pag = phone_share.abrir(x["url"])
        x = MANDADOS.mudar(x["id"], nome=phone_share.nome(veio, pag), receita=pag.get("receita", False)) or x
    with como_login(x["login"]):
        onde = onde_guardar()
    _aviso_do_celular(x, "📥 Onde guardar?", x["nome"], {o["id"]: o["nome"] for o in onde})
    return x


def guardar_do_celular(mid, login, onde, nome=""):
    """Guarda no app escolhido, em nome de quem mandou. Devolve o item com o feito: {onde, nome, dito, desfaz?}. ValueError com o motivo."""
    with MANDADOS.so_um(mid):
        x = MANDADOS.item(mid, login)
        if not x or x.get("feito"):
            raise ValueError("Isso já foi guardado ou saiu da lista.")
        app = next((a for a in context.APPS.lista() if a.get("ferramentas") and a["app"] == GUARDAR_EM.get(onde, ("",))[0]), None)
        if not app:
            raise ValueError("Esse módulo não está ligado ao CorrerIA.")
        x = {**x, "nome": phone_share.limpa_nome(nome) or x["nome"]}
        eu = next((p for p in home_assistant.pessoas_ha() if p.get("usuario") == login), None)

        def usar(ferramenta, args):
            return context.APPS.usar(app, ferramenta, args, {"id": eu["id"], "nome": eu["nome"]} if eu else {}, "CorrerIA", 40)
        try:
            feito = {"compras": _na_lista, "memoria": _numa_folha, "quero": _no_quero_ver}[onde](x, app, usar)
        except apps.ErroFerramenta as e:  # «Falta a chave…» é das Configurações de lá
            raise ValueError(f"{app['nome']}: {e}") from e
        except apps.ErroApp as e:
            raise ValueError(f"O {app['nome']} não respondeu. Tente de novo.") from e
        feito = {"onde": onde, "nome": x["nome"], **feito, "em": time.time()}
        if feito.get("desfaz"):
            feito["desfaz"] = [app["app"], *feito["desfaz"]]
        home_alerts.BOTOES.tirar("celular", mid)
        return MANDADOS.mudar(mid, feito=feito) or {**x, "feito": feito}


def _na_lista(x, app, usar):
    ja = "já está na lista" in usar("por_na_lista", {"produto": x["nome"]})
    return {"dito": "Já estava na lista de compras" if ja else "Foi para a lista de compras", **({} if ja else {"desfaz": ["tirar_da_lista", {"produto": x["nome"]}]})}


def _numa_folha(x, app, usar):
    """Uma folha nova com o nome, o link e o texto; de uma receita, com a Receita da internet ligada no MemorIA, a receita inteira."""
    def cria(bloco):
        if x.get("receita") and (app.get("recursos") or {}).get("receita"):
            try:
                return usar("receita_do_link", {"url": x["url"], "bloco": bloco}), "A receita foi para o MemorIA"
            except apps.ErroFerramenta as e:  # o site não deixou ler: vai a folha com o link
                if "Bloco não encontrado" in str(e):
                    raise
        return usar("nova_folha", {"bloco": bloco, "texto": phone_share.folha(x)}), "Foi para o MemorIA"
    for bloco in dict.fromkeys((config.ler_config()["mandar_bloco"] or BLOCO_DO_CELULAR, BLOCO_DO_CELULAR)):  # o escolhido pode ter saído do MemorIA
        try:
            txt, dito = cria(bloco)
            break
        except apps.ErroFerramenta as e:
            if "Bloco não encontrado" not in str(e):
                raise
    else:  # a primeira vez
        usar("novo_bloco", {"nome": BLOCO_DO_CELULAR})
        txt, dito = cria(BLOCO_DO_CELULAR)
    m = re.search(r"\bid: (\w+)\s*$", txt)
    return {"dito": dito, **({"desfaz": ["apagar_folha", {"folha": m[1]}]} if m else {})}


def _no_quero_ver(x, app, usar):
    nome, ano = phone_share.titulo_e_ano(x["nome"])
    txt = usar("adicionar", {"nome": nome, "situacao": "quero", **({"ano": ano} if ano else {})})
    m = re.search(r"- (t\w+) \| (.+?)(?: · |$)", txt)
    achado = {"nome": m[2][:120]} if m else {}  # o nome certo, com o ano, como está no OdisseIA
    ja = txt.startswith("Já está")
    return {**achado, "dito": "Já estava no OdisseIA" if ja else "Foi para o Quero ver", **({} if ja or not m else {"desfaz": ["apagar", {"titulo": m[1]}]})}


def voltar_do_celular(mid, login):
    """O Desfazer: tira do app e o item volta a esperar."""
    with MANDADOS.so_um(mid):
        f = (MANDADOS.item(mid, login) or {}).get("feito") or {}
        if f.get("onde") == "":  # saiu da lista pelo X
            return MANDADOS.mudar(mid, feito=None)
        app_id, ferramenta, args = f.get("desfaz") or (None, None, None)
        app = next((a for a in context.APPS.lista() if app_id and a.get("ferramentas") and a["app"] == app_id), None)
        if not app:
            raise ValueError("Não dá mais para desfazer por aqui.")
        try:
            context.APPS.usar(app, ferramenta, args, {}, "CorrerIA", 40)
        except apps.ErroFerramenta as e:
            raise ValueError(str(e)) from e
        except apps.ErroApp as e:
            raise ValueError(f"O {app['nome']} não respondeu. Tente de novo.") from e
        home_alerts.BOTOES.tirar("celular-desfazer", mid)
        return MANDADOS.mudar(mid, feito=None)


def responder_do_celular(mid, qual, pessoa):
    """O toque num dos botões do aviso: guarda e troca o aviso pelo que houve, com o Desfazer."""
    login = next((p["usuario"] for p in home_assistant.pessoas_ha() if p["id"] == pessoa["id"]), "")
    x = MANDADOS.item(mid, login)
    if not x:
        return
    with como_login(login):
        try:
            f = guardar_do_celular(mid, login, qual)["feito"]
        except ValueError as e:
            _aviso_do_celular(x, "📥 Não guardei", f"{x['nome']}\n{e}", {o["id"]: o["nome"] for o in onde_guardar()})
            return
    _aviso_do_celular(x, f"📥 {f['dito']}", f["nome"], {"desfazer": "Desfazer"} if f.get("desfaz") else None, "celular-desfazer")


def desfazer_do_celular(mid, qual, pessoa):
    login = next((p["usuario"] for p in home_assistant.pessoas_ha() if p["id"] == pessoa["id"]), "")
    with como_login(login):
        x = MANDADOS.item(mid, login)
        try:
            x = voltar_do_celular(mid, login) or x
        except ValueError as e:
            if x:
                _aviso_do_celular(x, "📥 Não desfiz", f"{x['nome']}\n{e}")
            return
        _aviso_do_celular(x, "📥 Desfeito. Onde guardar?", x["nome"], {o["id"]: o["nome"] for o in onde_guardar()})


def celular_post(p, c, login):
    """As rotas da tela Do celular; cada login só mexe no dele."""
    mid = str(c.get("id") or "")
    if p == "/api/celular/guardar":
        f = guardar_do_celular(mid, login, c.get("onde"), c.get("nome") if isinstance(c.get("nome"), str) else "")["feito"]
        fechar_do_celular(mid, login)
        return {**celular_tela(login), "dito": f["dito"], "desfaz": bool(f.get("desfaz"))}
    if p == "/api/celular/voltar":
        voltar_do_celular(mid, login)
        return celular_tela(login)
    if p == "/api/celular/tirar":  # o X; o que foi para a janela de outro app também sai por aqui
        x = MANDADOS.item(mid, login)
        if x and not x.get("feito"):
            MANDADOS.mudar(mid, feito={"onde": "", "nome": x["nome"], "em": time.time()})
            fechar_do_celular(mid, login)
        return celular_tela(login)
    return None


def fechar_do_celular(mid, login):
    """Resolvido na tela: a pergunta sai dos celulares, e os botões dela não valem mais."""
    home_alerts.BOTOES.tirar("celular", mid)
    for cel in (_gente_do_login(login) or {}).get("celulares") or []:
        mcp_server.mandar_aprovar(cel, approvals.tirar(f"correria-celular-{mid}"), phone_share.TITULO)


def blocos_do_memoria():
    """Os blocos para o «Onde vão as folhas»: [{id, nome}]."""
    a = next((x for x in context.APPS.lista() if x["app"] == "memoria" and x.get("ferramentas")), None)
    if not a:
        return []
    d = now._ler_json(context.APPS.usar(a, "resumo", {}, {}, "CorrerIA", 20, maximo=None))
    return [{"id": b["id"], "nome": b["nome"]} for b in (d.get("blocos") if isinstance(d, dict) else None) or [] if isinstance(b, dict) and b.get("id") and b.get("nome")]


def ouvir_celular():
    """De pé enquanto a chave está ligada; liga de novo quando a conexão cai."""
    if not settings.TOKEN or not config.ler_config()["mandar_on"]:
        return
    with settings.TRAVA:
        if _ouve_celular["linha"] and _ouve_celular["linha"].is_alive():
            return
        _ouve_celular["linha"] = threading.Thread(target=_laco_celular, daemon=True)
        _ouve_celular["linha"].start()


def _laco_celular(dormir=time.sleep):
    calado = False

    def segue():
        return config.ler_config()["mandar_on"]

    def chegou(ev):  # abrir a página demora: quem ouve segue ouvindo
        threading.Thread(target=lambda: mcp_server._tentar(lambda: chegou_do_celular(ev)), daemon=True).start()
    while segue():
        try:
            ws_ha.ouvir(settings.HA_WS, settings.TOKEN, phone_share.EVENTO, lambda: None, chegou, segue)
            calado = False
        except Exception as e:  # noqa: BLE001 (o Home Assistant reiniciou)
            if not calado:
                settings.log(f"{phone_share.TITULO}: a conexão com o Home Assistant caiu:", repr(e))
            calado = True
            dormir(5)
