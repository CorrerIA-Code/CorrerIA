"""Os anexos de um item: guardar, ler com IA e a faxina dos que sobraram."""
from shared import central_ia
import os
import re
import secrets
import time
from datetime import date

from ai import conversation, requests, usage
from data import clean, files as files_mod, restore, store
from helpers import dates, text
from services import enabled, news
import settings

# ---------------------------------------------------------------------------
# HTTP


# ---- Anexos: a nota fiscal, a garantia e o manual de um
# item da casa ou de um bem; a escritura, o IPVA, o seguro e o CRLV de um bem; o recibo de um vendido. Até 6 por item, de
# até 15 MB cada, PDF ou foto (JPG, PNG, WebP), conferidos pelos primeiros bytes. O arquivo fica em /data/anexos com um
# nome sorteado (600); o item guarda {file, nome, tipo, tam, em} (e nb: quando foi mandado ao Gemini Notebook). Com a opção
# Anexos (Opções), desligada de início. O app não lê o número de série do arquivo nem o guarda (o AGENTS.md).


def anexos_enabled() -> bool:
    """A opção Anexos (Mais › Configurações › Opções), desligada de início; só vale com os itens da casa ou os bens."""
    return store.STORE.settings.get("anexos") is True and (enabled.itens_enabled() or enabled.bens_enabled())


def anexos_soltos(it, files=None) -> None:
    """Os arquivos que ficaram sem item: a data deles vira hoje, e a varredura os tira depois de ANEXO_SOLTO_DIAS. Nunca
    derruba o pedido."""
    nomes = set(files or ()) | {a["file"] for a in clean.clean_anexos((it or {}).get("anexos"))}
    if not nomes:
        return
    uso = store.STORE.anexos_em_uso()
    for f in nomes - uso:
        try:
            os.utime(os.path.join(settings.ANEXOS_DIR, f))
        except OSError:
            pass


def anexos_varrer(agora=None) -> int:
    """Tira os anexos que nenhum item usa há mais de ANEXO_SOLTO_DIAS (como o sweepPhotos do ResolvIA). Devolve quantos."""
    if store.STORE.ruim:  # Sem os dados, nenhum anexo parece ter dono
        return 0
    try:
        nomes = os.listdir(settings.ANEXOS_DIR)
    except OSError:
        return 0
    with store.STORE.lock:
        uso = store.STORE.anexos_em_uso() | store.STORE.apagados.anexos(agora)
    limite = (agora or time.time()) - settings.ANEXO_SOLTO_DIAS * 86400
    n = 0
    for f in nomes:
        p = os.path.join(settings.ANEXOS_DIR, f)
        try:
            if (settings.ANEXO_FILE.fullmatch(f) and f not in uso or f.endswith(".tmp")) and os.path.getmtime(p) < limite:
                os.unlink(p)
                n += 1
        except OSError:
            pass
    notas_menores_varrer()
    return n


# IN-R43: a cópia menor de uma nota anexada em imagem, a que entra no Relatório para o seguro (seguro.py). Quem faz é a tela (o segMenor do app.js),
# antes de baixar o PDF: o servidor não mexe em imagem. Fica no tmp, fora do backup, porque dá para refazer
NOTA_MENOR = re.compile(r"nota-([a-f0-9]{24})\.jpg")
NOTA_MENOR_MAX, NOTA_MENOR_LADO = 1536 * 1024, 4000


def nota_menor(file: str) -> str:
    return os.path.join(settings.TMP_DIR, f"nota-{file.split('.')[0]}.jpg")


def notas_menores_varrer() -> None:
    """As cópias das notas cujo anexo já saiu."""
    try:
        vivos = {f.split(".")[0] for f in os.listdir(settings.ANEXOS_DIR)}
        for n in os.listdir(settings.TMP_DIR):
            m = NOTA_MENOR.fullmatch(n)
            if m and m[1] not in vivos:
                files_mod.apagar_arquivo(os.path.join(settings.TMP_DIR, n))
    except OSError:
        pass


FOTOS_SOLTAS = os.path.join(settings.DATA_DIR, "fotos-soltas.json")
FOTO_NO_JSON = re.compile('"(' + settings.SAFE_FILE.pattern + ')"')


def fotos_varrer(agora=None) -> int:
    """As fotos que ninguém usa saem depois de ANEXO_SOLTO_DIAS, como os anexos (os
    backups do Home Assistant cresciam com elas). Em uso: a que aparece em qualquer .json da pasta de dados e do history (os
    itens, os cômodos, os vendidos, as versões anteriores, a cópia de um arquivo estragado) ou no banco. Os dias contam de quando ela foi
    vista solta (o fotos-soltas.json): a data do arquivo é a da foto. A de quem está nos Apagados conta de quando
    ele saiu, e fica até ele fazer 30 dias. Devolve quantas saíram."""
    if store.STORE.ruim:
        return 0
    agora = agora or time.time()
    usadas, soltas = set(), files_mod.read_json_ok(FOTOS_SOLTAS) or {}
    apagadas = store.STORE.apagados.fotos(FOTO_NO_JSON)
    try:
        for doc in store.DOCS:  # Os Apagados, à parte
            if doc != "apagados" and store.BANCO.existe(doc):
                usadas.update(FOTO_NO_JSON.findall(store.BANCO.texto(doc)))
        for pasta in (settings.DATA_DIR, settings.HISTORY_DIR):
            for n in os.listdir(pasta):
                if (".json" in n or ".db.corrompido-" in n) and n not in (os.path.basename(FOTOS_SOLTAS), os.path.basename(settings.APAGADOS_ARQ)):
                    with open(os.path.join(pasta, n), encoding="utf-8", errors="replace") as f:
                        usadas.update(FOTO_NO_JSON.findall(f.read()))
        nomes = {n for d in (settings.PHOTOS_DIR, settings.THUMBS_DIR) for n in os.listdir(d) if settings.SAFE_FILE.fullmatch(n)}
    except (OSError, ValueError) as e:  # sem ler tudo, não dá para dizer que ninguém usa
        settings.log.warning("Fotos soltas: não conferi agora: %s", e)
        return 0
    desde, sairam = {}, 0
    for n in nomes - usadas:
        visto = apagadas.get(n) or (soltas.get(n) if isinstance(soltas, dict) else None)
        desde[n] = min(int(visto), int(agora)) if isinstance(visto, (int, float)) and visto > 0 else int(agora)
        if agora - desde[n] > settings.ANEXO_SOLTO_DIAS * 86400:
            for d in (settings.PHOTOS_DIR, settings.THUMBS_DIR):
                files_mod.apagar_arquivo(os.path.join(d, n))
            del desde[n]
            sairam += 1
    if desde != soltas:
        try:
            files_mod.write_json_atomic(FOTOS_SOLTAS, desde)
        except OSError as e:
            settings.log.warning("Fotos soltas: não gravei a lista: %s", e)
    return sairam


FAXINA_TICK = 3600


def faxina(agora=None) -> None:
    """As fotos e os anexos que ninguém usa há 30 dias saem do disco, e os Apagados que fizeram 30 dias, da lista. Um importar
    em andamento espera: as fotos dele chegam antes do inventário que as usa."""
    with restore.MIDIA_LOCK:
        anexos_varrer(agora)
        fotos_varrer(agora)
        store.STORE.apagados.limpa(agora)


def faxina_loop():
    """Uma vez por dia (antes, só ao abrir o app, e um que ficava meses aberto guardava tudo). E a cópia do dia do banco."""
    dia = date.today()
    while True:
        try:
            store.BANCO.copia_do_dia()
        except Exception:  # noqa: BLE001
            settings.log.exception("A cópia do dia do banco")
        time.sleep(FAXINA_TICK)
        if date.today() == dia:
            continue
        dia = date.today()
        try:
            faxina()
        except Exception:  # noqa: BLE001
            settings.log.exception("As fotos e os anexos soltos")


def anexo_guardar(iid: str, dado: bytes, nome: str) -> dict:
    """POST /api/items/<id>/anexos (o arquivo cru no corpo; o nome na ?nome=): confere e guarda. Devolve o item."""
    if not anexos_enabled():
        raise settings.ApiError(409, "Os anexos estão desligados. Para usar, ligue Anexos em Mais › Configurações › Opções.")
    tipo = clean.tipo_do_arquivo(dado)
    if not tipo:
        raise settings.ApiError(400, "Use um PDF ou uma foto em JPG, PNG ou WebP.")
    if len(dado) > settings.ANEXO_MAX:
        raise settings.ApiError(413, "Cada anexo vai até 15 MB.")
    with store.STORE.lock:
        it = store.STORE.anexo_dono(iid)
        if len(clean.clean_anexos(it.get("anexos"))) >= settings.ANEXOS_MAX:
            raise settings.ApiError(400, f"Cada item tem até {settings.ANEXOS_MAX} anexos. Apague um antes.")
    os.makedirs(settings.ANEXOS_DIR, exist_ok=True)
    f = f"{secrets.token_hex(12)}.{settings.ANEXO_EXT[tipo]}"
    p = os.path.join(settings.ANEXOS_DIR, f)
    try:
        fd = os.open(p + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as out:
            out.write(dado)
        os.replace(p + ".tmp", p)
    except OSError as e:
        files_mod.apagar_arquivo(p + ".tmp")
        raise settings.nao_gravou(e) from e
    meta = {"file": f, "nome": clean.anexo_nome(nome, tipo), "tipo": tipo, "tam": len(dado), "em": dates.now_iso()}
    try:
        return store.STORE.add_anexo(iid, meta)
    except BaseException:
        try:
            os.unlink(p)
        except OSError:
            pass
        raise


def anexo_achar(iid: str, file: str) -> tuple:
    """(o item, o anexo) de um pedido; 404 se não há."""
    if not settings.ANEXO_FILE.fullmatch(file or ""):
        raise settings.ApiError(404, "Este anexo não existe mais. Atualize a página.")
    with store.STORE.lock:
        it = store.STORE.anexo_dono(iid)
        a = next((x for x in clean.clean_anexos(it.get("anexos")) if x["file"] == file), None)
    if not a or not os.path.isfile(os.path.join(settings.ANEXOS_DIR, file)):
        raise settings.ApiError(404, "Este anexo não existe mais. Atualize a página.")
    return it, a


def anexo_apagar(iid: str, file: str) -> dict:
    with store.STORE.lock:
        it = store.STORE.del_anexo(iid, file)
        usado = file in store.STORE.anexos_em_uso()
    if not usado:  # o Apagar do anexo pede a confirmação antes: o arquivo sai na hora
        try:
            os.unlink(os.path.join(settings.ANEXOS_DIR, file))
        except OSError:
            pass
        files_mod.apagar_arquivo(nota_menor(file))
    return it


# -- Ler com a IA: sugestões (a data da compra, o valor, a loja e o fim da garantia) que a pessoa confere campo a campo
ANEXO_SUG = ("comprado_em", "valor", "loja", "garantia_ate")
NUM_LONGO = re.compile(r"\d(?:[\s.\-/]?\d){6,}")  # 7 dígitos ou mais (série, IMEI, telefone, CPF, CNPJ, conta, boleto): saem
PALAVRA_PROIBIDA = re.compile(r"\b(?:imei|s[eé]rie|serial|sn|cpf|cnpj|tel(?:efone)?|fone|celular|cart[aã]o|conta|ag[eê]ncia|boleto)\b", re.I)
MOCK_ANEXO = {"comprado_em": "2026-03-14", "valor": "1.899,90", "loja": "Loja Exemplo CNPJ 12.345.678/0001-90",
              "garantia_ate": "14/03/2027", "numero_serie": "SN4455667788", "imei": "111111111111111",
              "observacao": "Série ABC123456789"}


def anexo_prompt(it: dict, room: dict | None) -> str:
    bem = bool(room and room.get("kind") == "bens")
    return "\n".join([
        f"Leia o arquivo anexado ao {'bem' if bem else 'item'} «{it.get('name', '')}» do inventário da casa (uma nota fiscal, "
        "um cupom, um certificado de garantia, um manual, um recibo ou um documento do bem).",
        "Devolva só um JSON, com o que estiver escrito no arquivo:",
        '{"comprado_em": "AAAA-MM-DD", "valor": 0, "loja": "", "garantia_ate": "AAAA-MM-DD"}',
        "- comprado_em: a data da compra (a da emissão da nota).",
        "- valor: o valor pago por este item, em reais (só o número).",
        "- loja: só o nome da loja, sem CNPJ, endereço ou telefone.",
        "- garantia_ate: o último dia da garantia, se o arquivo disser (a data, ou a da compra mais o prazo, como 12 meses).",
        "O que não estiver no arquivo fica vazio (ou 0): não invente.",
        "Nunca extraia nem devolva número de série, IMEI, telefone, CPF, CNPJ, número de cartão ou de conta, nem a linha "
        "digitável de um boleto. Só as quatro chaves acima.",
    ])


def anexo_sugestoes(obj) -> dict:
    """Só as quatro chaves, limpas: o resto (série, IMEI, observações) sai; números longos saem da loja."""
    obj = obj if isinstance(obj, dict) else {}
    out = {}
    hoje = news.news_today().isoformat()
    d = clean.anexo_dia(obj.get("comprado_em"))
    if d and d <= hoje:
        out["comprado_em"] = d
    d = clean.anexo_dia(obj.get("garantia_ate"))
    if d:
        out["garantia_ate"] = d
    v = obj.get("valor")
    try:
        v = 0 if isinstance(v, bool) else text.parse_value(v) if isinstance(v, str) else float(v or 0)
    except (settings.ApiError, TypeError, ValueError):
        v = 0
    if 0 < v <= 1e9:
        out["valor"] = round(v, 2)
    loja = PALAVRA_PROIBIDA.split(NUM_LONGO.sub(" ", str(obj.get("loja") or "")))[0]
    loja = " ".join(re.sub(r"[\x00-\x1f]+", " ", loja).split()).strip(" -–—,.;:/")[:60]
    if loja and re.search(r"[A-Za-zÀ-ÿ]", loja):
        out["loja"] = loja
    return out


def ai_ler_anexo(iid: str, file: str) -> dict:
    """POST /api/items/<id>/anexos/<file>/ler: a IA lê o anexo e devolve {sugestoes}; nada é gravado (a pessoa confere)."""
    requests.need_ai_on()
    if not anexos_enabled():
        raise settings.ApiError(409, "Os anexos estão desligados. Para usar, ligue Anexos em Mais › Configurações › Opções.")
    it, a = anexo_achar(iid, file)
    room = store.STORE.room(it.get("room"))
    prompt = anexo_prompt(it, room)
    entity = requests.photo_entity()
    kind = "anexo_bem" if (room or {}).get("kind") == "bens" else "anexo"  # «Anexos de bens» e «Anexos de itens»
    if requests.simulado(entity):
        with usage.AiCall(kind, "ai_task.simulado", prompt, images=1) as call:
            time.sleep(0.4)
            call.answer(MOCK_ANEXO)
        return {"sugestoes": anexo_sugestoes(MOCK_ANEXO), "entity": "ai_task.simulado", "example": True}
    if not settings.SUPERVISOR_TOKEN and not central_ia.eh_central(entity):
        raise settings.ApiError(503, restore.NO_API)
    with open(os.path.join(settings.ANEXOS_DIR, file), "rb") as fh:
        dado = fh.read()
    with usage.AiCall(kind, entity, prompt, images=1) as call:
        res = conversation.chat_com_arquivos(prompt, entity, [(dado, a["tipo"], a["nome"])], tarefa="InventarIA: ler anexo")
        if res is None:
            call.result = "formato"
            raise settings.ApiError(502, "A IA não devolveu resposta. Tente de novo.")
        call.answer(res)
        try:
            parsed = requests.extract_json(res)
        except settings.ApiError:
            call.result = "formato"
            raise
    return {"sugestoes": anexo_sugestoes(parsed), "entity": entity or "padrão do Home Assistant"}
