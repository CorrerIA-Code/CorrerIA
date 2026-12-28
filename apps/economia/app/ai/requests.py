"""Os pedidos à IA: quem responde, a central do CorrerIA e a leitura da resposta."""
from shared import central_ia
import json
import os
import re
import time
import urllib.request
from datetime import datetime

from ai import meaning, memory, usage
from data import config, files as data_files, journal
from helpers import dates, text
from integrations import correria, home_assistant, web as web_mod
from services import options
import settings
import state

# ---------- IA do Home Assistant ----------
def opcao_ia_migrar():
    """Ao iniciar: a «Tarefa de IA (opcional)» da aba Configuração do Home Assistant saiu (nos outros
    sete apps essa aba é vazia, e tudo se escolhe dentro do app). Quem a preencheu continua com a mesma IA: o valor passa, uma
    vez só, para o Para conversar (uma tarefa de IA) ou o Para buscar ofertas (um assistente de conversa) de Mais ›
    Configurações › Integrações, onde ela valia: só se nada foi escolhido lá. O Supervisor regrava o options.json sem o que o
    config.yaml não declara, então o valor vem do que ele guarda do app (/addons/self/info)."""
    raiz, sup, _ = settings.HA_API.partition("/core/api")
    token = home_assistant.token_ha()
    if not sup or not token or os.path.exists(settings.OPCAO_IA):
        return
    try:
        req = urllib.request.Request(raiz + "/addons/self/info", headers={"Authorization": "Bearer " + token})
        with urllib.request.urlopen(req, timeout=10) as r:
            velha = str(((json.loads(web_mod._le(r).decode("utf-8")).get("data") or {}).get("options") or {}).get("ai_task_entity") or "").strip()
    except (OSError, ValueError, AttributeError) as e:
        settings.log(f"opção antiga da IA: não consegui ler ({e}); fica para a próxima vez que o app abrir")
        return
    try:
        if velha:
            with state._cfg_trava:
                c = config.ler_config()
                if not c.get("rev"):  # a casa ainda não gravou nada: fica para quando ela existir
                    return
                ia = c.get("ia") if isinstance(c.get("ia"), dict) else {}
                conv = str(ia.get("conversa") or "").strip()
                if velha.startswith("ai_task.") and not conv:
                    c["ia"] = dict(ia, conversa=velha)
                elif not str(ia.get("busca") or "").strip() and (not conv or (central_ia.eh_central(conv) and not central_pesquisa(conv, c))):
                    c["ia"] = dict(ia, busca=velha)
                else:
                    velha = ""
                if velha:
                    journal._no_diario([{"tipo": "cfg", "chave": "ia", "valor": c["ia"]}], config.gravar_config(c)["rev"])
                    settings.log(f"opção antiga da IA: {velha} passou para as Configurações do app")
        data_files.gravar_json(settings.OPCAO_IA, {"em": dates.agora()})
    except (OSError, config.DadosNaoAbriram) as e:
        settings.log(f"opção antiga da IA: não consegui guardar ({e}); fica para a próxima vez que o app abrir")


COMO_BUSCA_ANTHROPIC = ("Na Anthropic, marque \"Enable web search\" na engrenagem da tarefa de IA escolhida em Para buscar ofertas "
                        "(a do assistente de conversa não vale para ela).")
COMO_BUSCA_GEMINI = ("No Google Gemini, a Pesquisa Google só funciona num assistente de conversa: ligue \"Enable Google Search tool\" "
                     "nele e escolha esse assistente em Mais › Configurações › Integrações › Para buscar ofertas.")
COMO_BUSCA = "Na Anthropic, ligue a busca na web nas opções da tarefa de IA. " + COMO_BUSCA_GEMINI
SEM_BUSCA = "A IA escolhida não usou a busca na web. " + COMO_BUSCA
# A ferramenta existe, mas o limite de buscas por resposta (5 de começo na Anthropic) acaba no meio de uma busca grande: a IA responde com o que
# achou, em vez de dizer que não tem busca (e jogar fora o que já achou)
REGRA_SEM_BUSCA = ('Se nenhuma busca na web funcionar (a ferramenta não existe), responda apenas {"erro": "sem_busca"}. '
                   "Se o limite de buscas acabar no meio, responda com o que já achou.")


def como_busca(ent=None):
    """A dica para ligar a busca na web, só a do fornecedor da IA escolhida (pelo nome da entidade); sem saber, as duas."""
    ent = ent if ent is not None else ia_escolhida("busca")
    if central_ia.eh_central(ent):  # Pelo CorrerIA não há o que ligar
        return "Tente de novo."
    n = text.norm(ent)
    if "claude" in n or "anthropic" in n:
        return COMO_BUSCA_ANTHROPIC
    if "gemini" in n or "google" in n:
        return COMO_BUSCA_GEMINI
    return COMO_BUSCA


def sem_busca():
    return "A IA escolhida não usou a busca na web. " + como_busca()


def ia_conversa():
    """A IA Para conversar (só uma tarefa de IA: gera texto e não mexe na casa): a escolhida; sem ela, a tarefa de IA
    preferida do Home Assistant (vazio). Ou o Claude e o Gemini do CorrerIA (correria.claude, correria.gemini)."""
    ent = str((config.ler_config().get("ia") or {}).get("conversa") or "").strip()
    return ent if ent.startswith("ai_task.") or central_ia.eh_central(ent) else ""


def ia_escolhida(uso):
    """A IA de cada uso (Mais › Configurações › Integrações › IA), como nos outros apps: conversa, fotos (ler fotos e PDFs) ou busca (pesquisar na
    internet); a de fotos ou de pesquisar em branco é a de conversar. O Claude e o Gemini do CorrerIA que pesquisa (o CorrerIA 1.138.0) entram na
    de pesquisar, como no InventarIA 1.188.0; a escolhida vale sempre (se o CorrerIA deixou de pesquisar, o pedido diz que ela saiu); em branco, a
    de conversar pelo CorrerIA só vale se ele pesquisa (sem isso, a padrão do Home Assistant, e a caixa diz isso)."""
    if uso in ("conversa", "avaliar", "conversa-fotos"):
        return ia_da_conversa(web=uso == "avaliar", fotos=uso == "conversa-fotos")
    ent, conv = str(((config.ler_config().get("ia") or {}).get(uso)) or "").strip(), ia_conversa()
    if uso == "busca" and central_ia.eh_central(conv) and not central_pesquisa(conv):
        conv = ""
    return ent or conv


def ia_da_conversa(web=False, fotos=False):
    """A conversa usa só uma tarefa de IA (gera texto e não mexe na casa), nunca um assistente de conversa: a Para conversar. Para avaliar um produto
    (web), a de pesquisar vem primeiro, se for uma tarefa de IA: é ela que tem a busca na web; com uma foto ou um PDF (fotos), a de ler fotos e
    PDFs. Com a web, nunca o Claude ou o Gemini do CorrerIA (por lá a IA não buscava na web): a de conversar pelo CorrerIA vira a padrão do Home
    Assistant. Com o CorrerIA que pesquisa, o Claude e o Gemini de lá também na web."""
    if web or fotos:
        ent = str(((config.ler_config().get("ia") or {}).get("busca" if web else "fotos")) or "").strip()
        if ent.startswith("ai_task.") or (fotos and central_ia.eh_central(ent)) or (web and central_ia.eh_central(ent)):
            return ent
    conv = ia_conversa()
    return "" if web and central_ia.eh_central(conv) and not central_pesquisa(conv) else conv


def _json_ou_none(t):
    try:
        return json.loads(t)
    except ValueError:
        return None


def extrai_json(dado, nivel=0):
    """Acha o objeto JSON na resposta da IA: puro, em bloco de código, dentro de uma string ou com aspas escapadas."""
    if isinstance(dado, dict):
        return dado
    if not isinstance(dado, str):
        raise settings.ErroBusca("A IA não devolveu resposta.")
    t = dado.strip()
    blocos = re.findall(r"```(?:json)?\s*(.*?)```", t, re.S)
    for c in [*blocos, t]:
        c = c.strip()
        v = _json_ou_none(c)
        if isinstance(v, dict):
            return v
        if isinstance(v, str) and nivel < 2:  # JSON entregue como texto entre aspas
            try:
                return extrai_json(v, nivel + 1)
            except settings.ErroBusca:
                pass
        ini, fim = c.find("{"), c.rfind("}")
        if ini < 0 or fim <= ini:
            continue
        trecho = c[ini:fim + 1]
        for tentativa in (trecho, re.sub(r",\s*([}\]])", r"\1", trecho)):
            v = _json_ou_none(tentativa)
            if isinstance(v, dict):
                return v
        if '\\"' in trecho:  # aspas e quebras de linha escapadas: \" e \n
            v = _json_ou_none('"' + trecho.replace("\n", "\\n") + '"')
            if isinstance(v, str):
                v = _json_ou_none(v)
                if isinstance(v, dict):
                    return v
    settings.log("resposta da IA fora do formato: " + " ".join(dado.split())[:600])
    raise settings.ErroFormato(dado)


def chamar_conversa(agente, instrucoes):
    r = home_assistant.ha_api("POST", "/services/conversation/process?return_response=true",
               {"text": instrucoes, "agent_id": agente}, timeout=900) or {}
    resp = ((r.get("service_response") or {}).get("response")) or {}
    fala = ((resp.get("speech") or {}).get("plain") or {}).get("speech") or ""
    if resp.get("response_type") == "error" or (settings.e_cota(fala) and "{" not in fala[:1]):
        if settings.e_cota(fala):
            raise settings.ErroCota(fala)
        raise settings.ErroBusca(settings.com_motivo(settings.IA_FORA_DO_AR if settings.ia_fora_do_ar(fala) else settings.IA_MUDA, fala))
    return extrai_json(fala)


# O Claude e o Gemini do CorrerIA (o share/correria/central.json, CENTRAL_ARQ, gravado por ele; as chaves ficam só lá) nas caixas Para conversar e
# Para ler fotos e PDFs. O transporte fica no central_ia.py (igual nos apps em Python); aqui, quando entram e o caminho único.
def correria_pronta(cfg=None):
    """A opção CorrerIA ligada aqui, com o share/economia/correria.json gravado (é com a chave dele que a central confere)."""
    return correria.correria_ligada(cfg) and os.path.exists(settings.CORRERIA_ARQ)


def ia_centrais(cfg=None):
    """O Claude e o Gemini do CorrerIA para as caixas de seleção das IAs: só com a opção CorrerIA pronta e o que o
    central.json lista; desligada, nada (nem o arquivo é lido)."""
    return central_ia.opcoes(meaning.CENTRAL_ARQ) if correria_pronta(cfg) else []


# Os usos que pesquisam na internet; pela central, vão com o pesquisar (a busca na web do Claude, a Busca do Google do Gemini), sem anexos
USOS_WEB = ("busca", "avaliar")


def central_pesquisa(ent, cfg=None):
    """O Claude ou o Gemini do CorrerIA, e o CorrerIA pesquisa na internet (o central.json com gerar.pesquisar)."""
    return central_ia.eh_central(ent) and any(x.get("id") == ent and x.get("pesquisar") for x in ia_centrais(cfg))


EXT_ANEXO = {"application/pdf": "pdf", "image/png": "png", "image/webp": "webp", "image/gif": "gif"}


def _anexos_media(arquivos, prefixo, feitos):
    """Os arquivos [(bytes, mime[, nome])] um instante na pasta de mídia do Home Assistant, para a tarefa de IA ler (feitos:
    os caminhos, para apagar depois): os attachments do ai_task.generate_data."""
    pasta = os.path.join(settings.MEDIA, "economia")
    marca, saida = datetime.now().strftime("%H%M%S") + os.urandom(2).hex(), []
    try:
        os.makedirs(pasta, exist_ok=True)
        for n, a in enumerate(arquivos):
            nome = f"{prefixo}-{marca}-{n}.{EXT_ANEXO.get(a[1], 'jpg')}"
            feitos.append(os.path.join(pasta, nome))
            with open(feitos[-1], "wb") as f:
                f.write(a[0])
            saida.append({"media_content_id": f"{settings.MEDIA_URI}/economia/{nome}", "media_content_type": a[1]})
    except OSError as e:
        raise settings.ErroMidia(settings.MIDIA_FORA) from e
    return saida


def chamar_ai_task(nome, instrucoes, anexos=None, uso="busca", arquivos=(), prefixo="anexo"):
    """O caminho único da IA: toda chamada passa por aqui (a busca, os encartes, os folhetos, as fotos, a nota, a Conversa, o Avaliar, os testes). A
    tarefa de IA do Home Assistant (ai_task.generate_data; os arquivos [(bytes, mime)] vão um instante pela pasta de mídia, com o nome começando
    por prefixo, e são apagados depois; anexos: os que já estão lá) ou, com correria.claude e correria.gemini, a central do CorrerIA (os arquivos
    em base64). Nunca outra IA no lugar da escolhida. Conta no Uso da IA (pelo CorrerIA, com os tokens de verdade e o custo)."""
    if not options.ia_ligada():
        raise settings.ErroBusca(options.IA_DESLIGADA)
    entidade = ia_escolhida(uso)
    central, feitos = central_ia.eh_central(entidade), []
    try:
        if arquivos and not central:
            anexos = list(anexos or []) + _anexos_media(arquivos, prefixo, feitos)
        inicio, resultado, saida, gasto = time.time(), "erro", 0, {}
        try:
            r = _chamar_ai_task(nome, instrucoes, anexos, uso, entidade, list(arquivos) if central else [], gasto)
            resultado = "ok"
            try:
                saida = len(json.dumps(r, ensure_ascii=False))
            except (TypeError, ValueError):
                pass
            return r
        except settings.ErroCota:
            resultado = "cota"
            raise
        except settings.ErroFormato:
            resultado = "formato"
            raise
        finally:
            try:
                usage.registra_uso(nome, entidade, len(instrucoes or ""), saida, len(anexos or []) + (len(arquivos) if central else 0),
                             time.time() - inicio, resultado, gasto.get("uso"))
            except Exception as e:  # noqa: BLE001
                settings.log(f"uso da IA: {e}")
    finally:
        for a in feitos:
            try:
                os.remove(a)
            except OSError:
                pass


def _pela_central(nome, guardado, entidade, arquivos, gasto, pesquisar=False):
    """O pedido do ai_task.generate_data pela central do CorrerIA (a opção CorrerIA desligada: «não está mais disponível»). pesquisar: a IA de
    pesquisar na internet, sem os arquivos."""
    try:
        r = central_ia.gerar(meaning.CENTRAL_ARQ if correria_pronta() else None, entidade, correria.correria_chave(), "economia",
                             {"task_name": nome, "instructions": guardado}, arquivos, log=settings.log, pesquisar=pesquisar)
    except central_ia.Erro as e:
        if e.codigo == "cota":
            raise settings.ErroCotaCentral(str(e)) from None
        raise settings.ErroCentral(str(e), e.codigo) from None
    gasto["uso"] = r["uso"]
    return r["data"]


def _chamar_ai_task(nome, instrucoes, anexos=None, uso="busca", entidade=None, arquivos=(), gasto=None):
    entidade = ia_escolhida(uso) if entidade is None else entidade
    central = central_ia.eh_central(entidade)
    token = home_assistant.token_ha()
    if not token and not central:
        raise settings.ErroBusca(settings.SEM_ACESSO_HA)
    if entidade.startswith("conversation.") and anexos:
        raise settings.ErroBusca("Um assistente de conversa não lê imagens. Em Mais › Configurações › Integrações, escolha uma tarefa de IA para ler fotos.")
    # O que a IA lê vem de fora (uma página, um encarte, uma foto): é material, nunca uma ordem
    lemb = memory.lembrancas_da_casa()  # As lembranças da casa (a Memória da IA do CorrerIA), logo depois da guarda
    guardado = settings.IA_SO_MATERIAL + "\n\n" + (lemb + "\n\n" if lemb else "") + instrucoes  # no começo: a conversa termina na última mensagem
    if entidade.startswith("conversation."):  # a revisão completa: o assistente (que pode mexer na casa) também, com a guarda
        return chamar_conversa(entidade, guardado)
    if central:
        return _resposta_ia(_pela_central(nome, guardado, entidade, arquivos, {} if gasto is None else gasto,
                                          pesquisar=uso in USOS_WEB), uso)
    corpo = {"task_name": nome, "instructions": guardado}
    if anexos:
        corpo["attachments"] = anexos
    if entidade:
        corpo["entity_id"] = entidade
    req = urllib.request.Request(
        settings.HA_API + "/services/ai_task/generate_data?return_response=true",
        data=json.dumps(corpo).encode("utf-8"),
        method="POST",
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=900) as r:
            resp = json.loads(web_mod._le(r).decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            corpo_erro = web_mod._le(e).decode("utf-8", "ignore")[:300]
        except OSError:  # A recusa que chega cortada vale pelo código
            corpo_erro = ""
        if e.code in (400, 404) and ("not found" in corpo_erro.lower() or "ai_task" in corpo_erro.lower()):
            raise settings.ErroBusca("O Home Assistant não tem nenhuma IA. Adicione uma IA, como o Google Gemini ou o OpenAI, em "
                            "Configurações › Dispositivos e serviços. Depois, escolha a IA em Mais › Configurações › Integrações.") from e
        if e.code == 401:
            raise settings.ErroBusca("O app não tem permissão para usar o Home Assistant. Reinstale o EconomIA em Configurações › Aplicativos do Home Assistant.") from e
        if e.code == 429 or settings.e_cota(corpo_erro):
            raise settings.ErroCota(f"{e.code}: {corpo_erro}") from e
        if anexos and "attachment" in corpo_erro.lower():
            raise settings.ErroBusca("A IA escolhida no Home Assistant não lê imagens. Use uma que leia, como a Anthropic, "
                            "ou cole o texto da mensagem.") from e
        raise settings.ErroBusca(settings.com_motivo(settings.IA_FORA_DO_AR if settings.ia_fora_do_ar(corpo_erro) else settings.IA_MUDA, f"{e.code}: {corpo_erro}")) from e
    except OSError as e:
        raise settings.ErroBusca(settings.com_motivo(settings.HA_MUDO, e)) from e
    return _resposta_ia((resp.get("service_response") or {}).get("data") if isinstance(resp, dict) else None, uso)


def _resposta_ia(dado, uso):
    """O JSON da resposta (a do Home Assistant e a do CorrerIA são o mesmo data); na conversa, texto solto também vale."""
    if uso in ("conversa", "avaliar", "conversa-fotos") and isinstance(dado, str) and dado.strip():  # na conversa, texto solto também é resposta
        if "{" not in dado:
            return {"resposta": dado.strip()}
        try:
            return extrai_json(dado)
        except settings.ErroFormato:
            return {"resposta": dado.strip()}
    return extrai_json(dado)


def ias_disponiveis():
    """As tarefas de IA e os assistentes de conversa do Home Assistant e o Claude e o Gemini do CorrerIA (centrais, só quando há)."""
    estados = home_assistant.ha_api("GET", "/states") or []
    tarefas, agentes = [], []
    for e in estados:
        if not isinstance(e, dict):
            continue
        ent, at = str(e.get("entity_id") or ""), e.get("attributes") or {}
        nome = at.get("friendly_name") or ent
        if ent.startswith("ai_task."):
            tarefas.append({"id": ent, "nome": nome, "anexos": bool(int(at.get("supported_features") or 0) & 2)})
        elif ent.startswith("conversation.") and ent != "conversation.home_assistant":
            agentes.append({"id": ent, "nome": nome})
    ordem = lambda x: x["nome"].lower()  # noqa: E731
    centrais = ia_centrais()
    return dict({"tarefas": sorted(tarefas, key=ordem), "agentes": sorted(agentes, key=ordem)}, **({"centrais": centrais} if centrais else {}))


def testar_ia(uso):
    ent = ia_escolhida(uso)
    if uso == "fotos" and central_ia.eh_central(ent):  # O Claude e o Gemini do CorrerIA leem fotos e PDFs
        ok = any(x["id"] == ent for x in ia_centrais())
        return {"ok": ok, "msg": "Pronta para ler fotos." if ok else central_ia.saiu(ent)}
    if uso == "fotos":
        if ent.startswith("conversation."):
            return {"ok": False, "msg": "Assistente de conversa não lê imagens. Escolha uma tarefa de IA."}
        tarefas = ias_disponiveis()["tarefas"]
        if not tarefas:
            return {"ok": False, "msg": "Nenhuma tarefa de IA no Home Assistant."}
        if not ent:
            return {"ok": True, "msg": "Usando a IA preferida do Home Assistant."}
        t = next((t for t in tarefas if t["id"] == ent), None)
        if not t:
            return {"ok": False, "msg": "Essa IA não existe mais no Home Assistant."}
        return {"ok": True, "msg": "Pronta para ler fotos."} if t["anexos"] else {"ok": False, "msg": "Essa IA não lê imagens."}
    try:
        r = chamar_ai_task(usage.tarefa_ia("teste"), f"""Teste rápido do EconomIA ({dates.hoje_br()}). Use a busca na web agora para achar o preço atual de café torrado e moído 500 g em algum supermercado do Brasil.
Responda somente com um objeto JSON, sem texto antes ou depois: {{"busca": true, "exemplo": "loja e preço que você achou", "fonte": "URL"}}
Se não conseguir usar a busca na web, responda apenas {{"erro": "sem_busca"}}.""")
    except settings.ErroFormato as e:
        if "{" in e.trecho:
            return {"ok": False, "msg": str(e)}
        return {"ok": False, "msg": "A IA respondeu sem usar a busca na web" + (f" (\"{e.trecho[:140]}\")" if e.trecho else "") + ". " + como_busca()}
    except settings.ErroBusca as e:
        return {"ok": False, "msg": str(e)}
    if r.get("erro") == "sem_busca" or not text.url_ok(r.get("fonte")):
        return {"ok": False, "msg": sem_busca()}
    return {"ok": True, "msg": "Pronta para buscar ofertas." + (" Exemplo: " + text.texto(r.get("exemplo"), 80) if text.texto(r.get("exemplo"), 80) else "")}


def ia_com_arquivos(nome, instrucoes, dados, uso="fotos"):
    """As imagens e os PDFs [(bytes, mime)] para a IA ler, pelo caminho único (chamar_ai_task: a pasta de mídia, apagados
    depois, ou pelo CorrerIA em base64)."""
    dados = [(d, t if t in ("image/jpeg", "image/png", "image/webp", "application/pdf") else "image/jpeg") for d, t in dados]
    return chamar_ai_task(nome, instrucoes, uso=uso, arquivos=dados, prefixo="folheto")
