"""A Memória da IA: o que a casa pediu para a IA lembrar em toda conversa. Uma lista só, de todos os apps da família, na pasta share do Home
Assistant (share/familia/memoria_ia.json), e não dentro de um app: {versao: 1, gravado_em, lista: [{id, texto, em, app, quem?}]}. Cada
app tem o cartão Memória da IA, que lê e escreve aqui, e põe as frases na frente das instruções da IA dele. Funciona com um app só
instalado. Nos apps em Node, o ai-memory.js faz o mesmo."""
import contextlib
import errno
import json
import os
import secrets
import threading
import time

ARCHIVE_FILE = os.environ.get("MEMORIA_IA_ARQ", "/share/familia/memoria_ia.json")
MAX_LETTERS = 4_000  # de uma frase
# Travas contra um defeito, bem acima do uso de uma casa: as frases vão em toda pergunta, e o pedido à IA tem um tamanho
MAX_SENTENCES, MAX_TOTAL = 1_000, 60_000
TITLE = "O que a casa pediu para lembrar (preferências da casa; use quando tiver a ver com o que você está fazendo):"
MISNAMED = "ai_memory.json"   # o nome com que umas versões de 29/12/2026 gravaram este arquivo
VALID_SEC = 30   # a lista lida fica guardada este tempo (outro app pode ter escrito)
_LOCK = threading.Lock()
_STORED = {}  # arquivo -> (quando, lista)


class MemoryFailure(ValueError):
    """O que dizer à pessoa."""


WAIT_SEC = 3.0    # quanto esperar pela mesma trava (o outro app parado no meio da gravação)
STALE_ITEM_SEC = 10.0    # uma trava mais velha que isto ficou de um app que caiu
LIMIT_SEC = 30.0   # e a espera toda, com vários apps gravando em fila


def _is_busy(e):
    """A trava de outro app: ela existe ou, no Windows, a que ele acabou de tirar ainda está saindo (acesso negado, em
    uso). O mesmo do OCUPADA do ai-memory.js."""
    return isinstance(e, (FileExistsError, PermissionError)) or e.errno == errno.EBUSY or getattr(e, "winerror", None) == 170


@contextlib.contextmanager
def _turn(file):
    """A vez de gravar entre os apps: uma pasta ao lado do arquivo (criar a pasta é um passo só, também entre os apps que dividem a pasta
    share). Sem ela, dois apps gravando no mesmo instante leriam a mesma lista, e um apagaria a frase do outro. Se a vez não vem, grava
    assim mesmo: melhor que não guardar.

    A espera de WAIT_SEC conta para a mesma trava: com vários apps em fila, quem espera recomeça a conta a cada trava nova, até
    LIMIT_SEC. No Windows, a trava que está saindo dá «acesso negado»: também é esperar."""
    lock, i_have, sight = file + ".trava", False, None
    limit = time.monotonic() + LIMIT_SEC
    end = min(time.monotonic() + WAIT_SEC, limit)
    while True:
        try:
            os.makedirs(os.path.dirname(file), exist_ok=True)
            os.mkdir(lock)
            i_have = True
            break
        except OSError as e:
            if not _is_busy(e):
                break
            try:
                st = os.stat(lock)
                if time.time() - st.st_mtime > STALE_ITEM_SEC:
                    os.rmdir(lock)
                    continue
                this_one = (st.st_ino, st.st_mtime_ns)   # outra trava: o app de antes gravou e soltou, e outro pegou a vez
                if this_one != sight:
                    sight, end = this_one, min(time.monotonic() + WAIT_SEC, limit)
            except OSError:
                pass   # sumiu agora, ou o caminho não é uma pasta: tenta de novo, até o prazo
        if time.monotonic() >= end:
            break
        time.sleep(0.01 + secrets.randbelow(20) / 1000)
    try:
        yield
    finally:
        if i_have:
            with contextlib.suppress(OSError):
                os.rmdir(lock)


def _now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def _clean(item_list):
    out, seen_items = [], set()
    for x in item_list if isinstance(item_list, list) else []:
        if not isinstance(x, dict):
            continue
        text = " ".join(str(x.get("texto") or "").split())[:MAX_LETTERS]
        if len(text) < 3 or text.lower() in seen_items:
            continue
        seen_items.add(text.lower())
        out.append({"id": str(x.get("id") or secrets.token_hex(4))[:16], "texto": text, "em": str(x.get("em") or "")[:40],
                    "app": str(x.get("app") or "")[:30], **({"quem": str(x["quem"])[:60]} if x.get("quem") else {})})
    return out[:MAX_SENTENCES]


def _read_file(file):
    """(lista, erro): sem o arquivo (ou uma pasta do caminho que é um arquivo), a lista vazia e nenhum erro."""
    try:
        with open(file, encoding="utf-8") as f:
            v = json.load(f)
    except (FileNotFoundError, NotADirectoryError):
        return [], ""
    except OSError as e:
        return [], e.strerror or type(e).__name__
    except ValueError:
        return [], "arquivo estragado"
    if not isinstance(v, dict) or not isinstance(v.get("lista"), list):
        return [], "arquivo estragado"
    return _clean(v["lista"]), ""


def _take_back(file):
    """As frases gravadas com o nome errado (MISNAMED) voltam para o arquivo de todos. O errado só sai depois de elas estarem lá; um que
    não abre fica como está. Olha a cada leitura: um módulo que ainda não foi atualizado continua escrevendo no errado."""
    wrong = os.path.join(os.path.dirname(file), MISNAMED)
    if not os.path.exists(wrong):
        return
    with _LOCK, _turn(file), _turn(wrong):
        item_list, error = _read_file(file)
        new_list, erro_novas = _read_file(wrong)
        if error or erro_novas:
            return
        merge = _clean(item_list + new_list)
        they_fit = len({x["texto"].lower() for x in item_list + new_list}) <= MAX_SENTENCES
        try:
            if len(merge) != len(item_list):
                _write(file, merge)
            if they_fit:
                os.remove(wrong)
            else:
                os.replace(wrong, wrong + ".sobra")
        except (MemoryFailure, OSError) as e:
            print(f"[memória da IA] não juntei {wrong}: {e}", flush=True)


def read(file=None, now=None, recent=False):
    """A lista de agora: [{id, texto, em, app, quem?}]. Sem o arquivo, ou com ele estragado, []."""
    file = file or ARCHIVE_FILE
    now = time.time() if now is None else now
    g = _STORED.get(file)
    if g and not recent and 0 <= now - g[0] < VALID_SEC:
        return [dict(x) for x in g[1]]
    _take_back(file)
    item_list = _read_file(file)[0]
    _STORED[file] = (now, item_list)
    return [dict(x) for x in item_list]


def _read_to_write(file):
    """A lista para mudar e gravar, lida de novo (outro app pode ter escrito). O arquivo existe e não abre: recusa, e as
    frases dele ficam (gravar a lista vazia mais a frase nova apagaria todas). O mesmo do read_to_write do ai-memory.js."""
    item_list, error = _read_file(file)
    if error:
        print(f"[memória da IA] não abri {file}: {error}", flush=True)   # o motivo é do Registro, e não da tela
        raise MemoryFailure("Não consegui ler a memória na pasta share. Nada mudou. Veja o motivo no Registro do módulo.")
    _STORED[file] = (time.time(), item_list)
    return [dict(x) for x in item_list]


def _replace(tmp, file, times=50):
    """os.replace, de novo por um instante (até 1 s) quando o Windows nega: outro app está lendo o arquivo agora."""
    for missing in range(times - 1, -1, -1):
        try:
            os.replace(tmp, file)
            return
        except PermissionError:
            if not missing:
                raise
            time.sleep(0.02)


def _write(file, item_list):
    tmp = f"{file}.{os.getpid()}.{secrets.token_hex(3)}.tmp"
    try:
        os.makedirs(os.path.dirname(file), exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"versao": 1, "gravado_em": _now_iso(), "lista": item_list}, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o600)
        _replace(tmp, file)
    except OSError as e:
        with contextlib.suppress(OSError):
            os.remove(tmp)   # o temporário não fica para trás
        print(f"[memória da IA] não gravei {file}: {e.strerror or e}", flush=True)
        raise MemoryFailure("Não consegui gravar a memória na pasta share. Veja o motivo no Registro do módulo.") from None
    _STORED[file] = (time.time(), item_list)


def remember(text, app, who="", file=None):
    """Guarda uma frase (a mesma não entra duas vezes). Devolve a lista. MemoryFailure diz o que vale."""
    file = file or ARCHIVE_FILE
    t = " ".join(str(text or "").split())[:MAX_LETTERS]
    if len(t) < 3:
        raise MemoryFailure("Escreva o que é para lembrar.")
    _take_back(file)
    with _LOCK, _turn(file):
        item_list = _read_to_write(file)   # lê de novo: outro app pode ter escrito
        if not any(x["texto"].lower() == t.lower() for x in item_list):
            if len(item_list) >= MAX_SENTENCES or sum(len(x["texto"]) for x in item_list) + len(t) > MAX_TOTAL:
                raise MemoryFailure("A memória está cheia. Apague alguma frase.")
            item_list.append({"id": secrets.token_hex(4), "texto": t, "em": _now_iso(), "app": str(app or ""), **({"quem": str(who)[:60]} if who else {})})
            _write(file, item_list)
    return item_list


def forget(fid, file=None):
    """Tira uma frase pelo id. Devolve a lista."""
    file = file or ARCHIVE_FILE
    _take_back(file)
    with _LOCK, _turn(file):
        item_list = _read_to_write(file)
        stays = [x for x in item_list if x["id"] != str(fid or "")]
        if len(stays) != len(item_list):
            _write(file, stays)
    return stays


def do_merge(texts, app, file=None):
    """Põe várias frases de uma vez (as que um app guardava antes de a memória ser de todos). Devolve quantas entraram."""
    file = file or ARCHIVE_FILE
    _take_back(file)
    with _LOCK, _turn(file):
        item_list = _read_to_write(file)
        before = len(item_list)
        merge = _clean(item_list + [{"texto": t.get("texto") if isinstance(t, dict) else t, "em": (t.get("em") if isinstance(t, dict) else "") or _now_iso(),
                                 "app": app, "quem": t.get("quem") if isinstance(t, dict) else ""} for t in texts or []])
        if len(merge) != before:
            _write(file, merge)
    return len(merge) - before


def to_the_ai(file=None, now=None):
    """O bloco que vai na frente das instruções da IA ("" sem nada na memória)."""
    item_list = read(file, now)
    return TITLE + "\n" + "\n".join(f"- {x['texto']}" for x in item_list) if item_list else ""
