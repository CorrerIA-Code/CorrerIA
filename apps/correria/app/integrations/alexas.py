"""As Alexas da
casa, sem o Home Assistant. A conta e os pedidos à Amazon são do alexa.py; aqui ficam o áudio gravado, as listas iguais dos dois lados e
o que a tela e a Conversa mostram.

O áudio: a Amazon busca o arquivo num endereço da internet. Ele fica só na memória, por 10 minutos, com um nome sorteado (/alexa/<nome>.mp3, na porta
pública), e o lame passa a gravação para o formato que a Alexa toca.

As listas: a de compras anda com a do EconomIA e a de tarefas com uma lista do ResolvIA. O comparar olha o que mudou de cada lado desde a volta
anterior; na primeira, o que falta num lado entra no outro."""
import io
import json
import os
import re
import secrets
import subprocess
import threading
import time
import wave

from integrations import alexa
from integrations.apps import ErroFerramenta
from integrations.casa import dobrar

ErroAlexa = alexa.ErroAlexa
TAXA = 16000                  # a gravação da tela: 16 bits, mono
MAX_PCM = TAXA * 2 * 121      # 2 minutos (a Alexa toca até 4)
AUDIO_VALE, AUDIOS = 600, 10
ESPERA_BUSCAR = 8             # quanto esperar a Amazon buscar o arquivo antes de dizer que ela não veio
VOLTA, CADA, DEPOIS_DO_ERRO = 60, 300, 900
POR_VOLTA = 25                # mudanças na Amazon em cada volta: muitas de uma vez, e ela recusa
LISTA_ID = re.compile(r"todo\.[a-z0-9_]{1,200}")
HORA = re.compile(r"([01]?\d|2[0-3])[:h]([0-5]\d)?")
DIAS = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")
SEM_ENDERECO = "Para mandar um áudio, escreva o Endereço da casa na internet em Configurações › MCP e ligue o conector."
NAO_BUSCOU = "A Amazon não buscou o áudio. Confira se o endereço da casa abre fora do Wi-Fi."
NAO_CONVERTEU = "Não consegui preparar o áudio. Grave de novo."
NAO_OUVI = "Não ouvi nada. Toque em Gravar e fale."


def em_mp3(pcm):
    """A gravação da tela no MP3 que a Alexa toca (48 kbps, 24 kHz)."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TAXA)
        w.writeframes(pcm)
    try:
        r = subprocess.run(["lame", "-S", "-t", "--cbr", "-b", "48", "--resample", "24", "-m", "m", "-", "-"], input=buf.getvalue(), capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        raise ErroAlexa(NAO_CONVERTEU) from None
    if r.returncode or not r.stdout:
        raise ErroAlexa(NAO_CONVERTEU)
    return r.stdout


def _k(texto):
    return " ".join(dobrar(texto).split())


def comparar(pares, A, B):
    """O que mudou de cada lado. A e B: {id: (texto, feito)}, da Alexa e do app; pares: [{a, b, na, nb, fa, fb}], o que cada lado dizia na
    volta anterior. Devolve (os pares que ficam, [(lado, verbo, par, valor)]), com o lado onde a mudança tem de ser feita."""
    fica, faz = [], []
    for p in map(dict, pares):
        a, b = A.get(p["a"]), B.get(p["b"])
        if a is None and b is None:
            continue
        if not p["b"]:  # foi para o app, e ele guardou com outro nome: fica quieto até sair da Alexa
            fica.append(p)
            continue
        if a is None or b is None:
            if p["fa"] or p["fb"] or (a or b)[1]:  # já estava feito: sair de um lado não apaga do outro
                continue
            fica.append(p)
            faz.append(("app" if a is None else "alexa", "apagar", p, None))
            continue
        fica.append(p)
        if _k(a[0]) == _k(b[0]):
            p["na"] = p["nb"] = _k(a[0])
        if a[1] == b[1]:
            p["fa"] = p["fb"] = a[1]
        if _k(a[0]) != p["na"]:
            faz.append(("app", "renomear", p, a[0]))
        elif _k(b[0]) != p["nb"]:
            faz.append(("alexa", "renomear", p, b[0]))
        if a[1] != p["fa"]:
            faz.append(("app", "marcar", p, a[1]))
        elif b[1] != p["fb"]:
            faz.append(("alexa", "marcar", p, b[1]))
    ja_a, ja_b = {p["a"] for p in fica}, {p["b"] for p in fica}
    nomes = {p[c] for p in fica for c in ("na", "nb")}  # o repetido de um lado só não vira outro no outro lado
    soltos = {}
    for i, (t, feito) in B.items():
        if i not in ja_b:
            soltos.setdefault(_k(t), (i, t, feito))
    da_alexa = {}
    for i, (t, feito) in A.items():
        if i not in ja_a and _k(t) and _k(t) not in nomes:
            antes = da_alexa.get(_k(t))
            if antes is None or antes[2] and not feito:
                da_alexa[_k(t)] = (i, t, feito)
    for n, (i, t, feito) in da_alexa.items():
        b = soltos.pop(n, None)
        if b is None:
            if not feito:
                faz.append(("app", "por", {"a": i, "b": "", "na": n, "nb": n, "fa": False, "fb": False}, t))
        elif feito and b[2]:
            continue
        else:
            p = {"a": i, "b": b[0], "na": n, "nb": n, "fa": feito, "fb": b[2]}
            fica.append(p)
            if b[2]:
                faz.append(("app", "por", p, t))      # a casa quer de novo o que já tinha comprado
            elif feito:
                faz.append(("alexa", "marcar", p, False))
    for n, (i, t, feito) in soltos.items():
        if not feito and n and n not in nomes:
            faz.append(("alexa", "por", {"a": "", "b": i, "na": n, "nb": n, "fa": False, "fb": False}, t))
    return fica, faz


class Compras:
    """A lista de compras do EconomIA: o item é o nome dele."""
    da_alexa, app = "compras", "economia"

    def __init__(self, usar, ler):
        self.usar, self.ler = usar, ler  # ler(o texto do economia_lista) → [(nome, comprado)]

    def itens(self):
        return {_k(n): (n, feito) for n, feito in self.ler(self.usar(self.app, "lista", {})) if _k(n)}

    def por(self, texto):
        self.usar(self.app, "por_na_lista", {"produto": texto})

    def marcar(self, i, texto, feito):
        try:
            self.usar(self.app, "comprei", {"produto": texto} if feito else {"produto": texto, "desfazer": True})
        except ErroFerramenta:
            if feito:
                raise
            self.por(texto)  # a compra é de outro dia: ela fica, e o item volta a faltar

    def renomear(self, i, texto, novo):
        self.apagar(i, texto)
        self.por(novo)

    def apagar(self, i, texto):
        self.usar(self.app, "tirar_da_lista", {"produto": texto})


class Tarefas:
    """Uma lista do ResolvIA."""
    da_alexa, app = "tarefas", "resolvia"

    def __init__(self, usar, lista):
        self.usar, self.lista = usar, lista

    def itens(self):
        r = json.loads(self.usar(self.app, "tarefas", {"lista": self.lista, "situacao": "todas", "limite": 500}))
        return {t["id"]: (t["texto"], t["situacao"] != "pendente") for t in r["tarefas"]}

    def por(self, texto):
        self.usar(self.app, "criar_tarefa", {"lista": self.lista, "texto": texto})

    def marcar(self, i, texto, feito):
        self.usar(self.app, "concluir_tarefa", {"id": i, "quem": "ninguém", "concluida": feito})  # quem falou com a Alexa, ela não diz

    def renomear(self, i, texto, novo):
        self.usar(self.app, "editar_tarefa", {"id": i, "texto": novo})

    def apagar(self, i, texto):
        self.usar(self.app, "apagar_tarefa", {"id": i})


class Casa:
    """opcoes: {compras, tarefas (a lista do ResolvIA)}; usar(app, ferramenta, argumentos) → o texto; publico: o endereço da casa na internet, ou "";
    ler_compras(texto) → [(nome, comprado)]."""

    def __init__(self, pasta, opcoes, usar, publico, ler_compras, log, conta=None, converter=em_mp3, relogio=time.time):
        self.conta = conta or alexa.Alexa(os.path.join(pasta, "alexa.json"), log)
        self.arq = os.path.join(pasta, "alexa_listas.json")
        self.opcoes, self.usar, self.publico, self.ler_compras, self.log, self.converter, self.relogio = opcoes, usar, publico, ler_compras, log, converter, relogio
        self.acorda = threading.Event()
        self._trava, self._audios, self._vistos, self._erros, self._hora = threading.Lock(), {}, {}, {}, 0
        try:
            with open(self.arq, encoding="utf-8") as f:
                self._est = json.load(f)
        except (OSError, ValueError):
            self._est = {}

    def ligada(self):
        return self.conta.estado()["ligada"]

    # ---------- o que a tela mostra
    def resumo(self):
        """No estado do app: sem falar com a Amazon."""
        e = self.conta.estado()
        return {"ligada": e["ligada"], "conta": e["conta"], "erro": e["erro"], "listas": dict(self._erros)}

    def tela(self):
        """As Alexas e o que está marcado nelas (os alarmes, os lembretes e os timers)."""
        nomes = {}
        aps = self.conta.aparelhos()
        for x in aps:
            nomes[x["id"]] = x["nome"]
        return {"aparelhos": [{k: x[k] for k in ("id", "nome", "tipo", "online")} for x in aps], "audio": bool(self.publico()),
                "avisos": [dict(a, onde=nomes.get(a["aparelho"], "Alexa"), quando_txt=quando(a)) for a in self.conta.avisos() if a["ligado"] or a["tipo"] == "alarme"]}

    def nomes(self, ids):
        aps = {x["id"]: x["nome"] for x in self.conta._caixas().values()}
        return [aps.get(i, "Alexa") for i in ids]

    def por_nome(self, nomes):
        """Os ids das Alexas pelos nomes que a pessoa disse; None quando é a casa toda."""
        nomes = [nomes] if isinstance(nomes, str) else nomes
        if not nomes:
            return None
        aps, out = self.conta.aparelhos(), []
        for n in nomes:
            if _k(n) in ("todas", "todos", "casa toda", "casa inteira", "toda a casa"):
                return None
            serve = [x for x in aps if _k(x["nome"]) == _k(n)] or [x for x in aps if _k(n) and _k(n) in _k(x["nome"])]
            if len(serve) != 1:
                raise ErroAlexa(f"Não achei a Alexa «{n}». As da casa: {', '.join(x['nome'] for x in aps) or 'nenhuma'}.")
            out.append(serve[0]["id"])
        return out

    # ---------- falar e tocar
    def dizer(self, texto, ids=None, sino=False):
        """O texto na voz da Alexa. Devolve a frase do que aconteceu."""
        return self._foi((self.conta.anunciar if sino else self.conta.falar)(texto, ids))

    def _foi(self, r):
        fora = self.nomes(r["fora"])
        return "Enviado: " + junta(self.nomes(r["para"])) + (f". Sem internet: {junta(fora)}." if fora else "")

    def gravado(self, pcm, ids=None):
        """A gravação da tela nas Alexas."""
        base = self.publico()
        if not base:
            raise ErroAlexa(SEM_ENDERECO)
        if len(pcm) < TAXA * 2 * 0.4:
            raise ErroAlexa(NAO_OUVI)
        mp3, nome, veio = self.converter(pcm[:MAX_PCM - MAX_PCM % 2]), secrets.token_urlsafe(12), threading.Event()
        with self._trava:
            agora = self.relogio()
            vivos = [(n, x) for n, x in self._audios.items() if x[1] > agora][-(AUDIOS - 1):]
            self._audios = dict(vivos, **{nome: (mp3, agora + AUDIO_VALE, veio)})
        r = self.conta.tocar(f"{base}/alexa/{nome}.mp3", ids)
        if not veio.wait(ESPERA_BUSCAR):
            raise ErroAlexa(NAO_BUSCOU)
        return self._foi(r)

    def audio(self, nome):
        """O MP3 deste nome, para a porta pública; None quando não há ou venceu."""
        x = self._audios.get(nome)
        if not x or x[1] <= self.relogio():
            return None
        x[2].set()
        return x[0]

    # ---------- as listas
    def _lados(self):
        o, out = self.opcoes(), []
        if o["compras"]:
            out.append((Compras(self.usar, self.ler_compras), "economia"))
        if o["tarefas"]:
            out.append((Tarefas(self.usar, o["tarefas"]), o["tarefas"]))
        return out

    def _gravar(self):
        tmp = self.arq + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._est, f, ensure_ascii=False)
            os.replace(tmp, self.arq)
        except OSError as e:
            self.log("Alexa: não gravei as listas:", type(e).__name__)

    def conferir(self, forcar=False):
        """Uma volta: o app é lido a cada minuto; a Amazon, a cada 5, ou na hora em que a lista do app mudou."""
        lados = self._lados() if self.ligada() else []
        for nome in [n for n in self._erros if n not in {x.da_alexa for x, _ in lados}]:
            self._erros.pop(nome)
        agora = self.relogio()
        vence = forcar or agora - self._hora >= (DEPOIS_DO_ERRO if any(self._erros.values()) else CADA)
        for lado, com in lados:
            try:
                B = lado.itens()
                if vence or (B != self._vistos.get(lado.da_alexa) and not self._erros.get(lado.da_alexa)):
                    self._igualar(lado, com, B)
                self._erros[lado.da_alexa] = ""
            except ErroAlexa as e:
                self._deu_erro(lado, str(e))
            except Exception as e:  # noqa: BLE001  (o app fora do ar ou uma resposta de outra versão: tenta na próxima)
                self._deu_erro(lado, f"O {'EconomIA' if lado.app == 'economia' else 'ResolvIA'} não respondeu.", type(e).__name__)
        if vence:
            self._hora = agora

    def _deu_erro(self, lado, frase, detalhe=""):
        if self._erros.get(lado.da_alexa) != frase:
            self.log(f"Alexa, lista de {lado.da_alexa}: {frase}", detalhe)
        self._erros[lado.da_alexa] = frase

    def _igualar(self, lado, com, B):
        A = {i["id"]: (i["texto"], i["feito"]) for i in self.conta.itens(lado.da_alexa)}
        est = self._est.get(lado.da_alexa)
        if not est or est.get("com") != com:
            est = {"com": com, "pares": [], "sumiu": 0}
        pares, faz = comparar(est["pares"], A, B)
        # sumiu quase tudo de um lado: pode ser uma resposta pela metade. Só apaga do outro se continuar assim na terceira volta
        some = [x for x in faz if x[1] == "apagar"]
        muito = len(some) > 3 and len(some) * 2 > len(pares)
        est["sumiu"] = est.get("sumiu", 0) + 1 if muito else 0
        if muito and est["sumiu"] < 3:
            faz = [x for x in faz if x[1] != "apagar"]
        novos, na_amazon = [], 0
        try:
            for onde, verbo, p, v in faz:
                if onde == "alexa":
                    if na_amazon >= POR_VOLTA:
                        continue
                    na_amazon += 1
                try:
                    if self._fazer(lado, onde, verbo, p, v, A, B, pares):
                        novos.append(p)
                except ErroFerramenta as e:  # o app não quis: fica como cada lado está, sem pedir de novo a cada volta
                    self.log(f"Alexa, lista de {lado.da_alexa}: o app não aceitou {verbo}:", str(e)[:200])
                    a, b = A.get(p["a"]), B.get(p["b"])
                    if a and b:
                        p.update(na=_k(a[0]), nb=_k(b[0]), fa=a[1], fb=b[1])
                    elif verbo == "apagar":
                        pares.remove(p)
                    else:
                        pares.append(p)
                except ErroAlexa as e:
                    if str(e) not in (alexa.SEM_ITEM, alexa.MUDOU, alexa.ITEM_LONGO):  # o deste item: os outros seguem
                        raise
            if novos:
                self._achar(lado, novos, {p["b"] for p in pares})
        finally:
            self._est[lado.da_alexa] = dict(est, pares=pares)
            self._gravar()
        self._vistos[lado.da_alexa] = lado.itens() if faz else B

    def _fazer(self, lado, onde, verbo, p, v, A, B, pares):
        """Uma mudança; o par só guarda o que deu certo, e o resto volta na próxima. True: entrou no app e falta saber com que id."""
        if onde == "app":
            texto = B.get(p["b"], ("",))[0]
            if verbo == "por":
                lado.por(v[:1].upper() + v[1:])  # a Alexa escreve tudo em minúsculas
                if p["b"]:
                    return False
                pares.append(p)
                return True
            if verbo == "apagar":
                lado.apagar(p["b"], texto)
                pares.remove(p)
            elif verbo == "renomear":
                lado.renomear(p["b"], texto, v)
                p["na"] = p["nb"] = _k(v)
                if lado.app == "economia":  # lá o id é o nome
                    p["b"] = _k(v)
            else:
                lado.marcar(p["b"], texto, v)
                p["fa"] = p["fb"] = v
            return False
        if verbo == "por":
            r = self.conta.por(lado.da_alexa, v)
            if r:
                pares.append(dict(p, a=r["id"], na=_k(r["texto"] or v)))
        elif verbo == "apagar":
            self.conta.apagar(lado.da_alexa, p["a"])
            pares.remove(p)
        elif verbo == "renomear":
            self.conta.renomear(lado.da_alexa, p["a"], v)
            p["na"] = p["nb"] = _k(v)
        else:
            self.conta.marcar(lado.da_alexa, p["a"], v)
            p["fa"] = p["fb"] = v
        return False

    def _achar(self, lado, novos, ja):
        """O id que o app deu ao que acabou de entrar, pelo nome."""
        por_nome = {_k(t): i for i, (t, feito) in lado.itens().items() if i not in ja and not feito}
        for p in novos:
            p["b"] = por_nome.pop(p["na"], "")

    def laco(self):
        while True:
            try:
                self.conferir(self.acorda.is_set())
            except Exception as e:  # noqa: BLE001
                self.log("Alexa: a volta das listas falhou:", type(e).__name__)
            self.acorda.clear()
            self.acorda.wait(VOLTA)


def junta(nomes):
    return nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + " e " + nomes[-1] if nomes else ""


def quando(a):
    """«07:00 · segunda e quarta», «amanhã às 07:00» fica com a tela; aqui, a hora e os dias."""
    d = a["repete"]
    dias = "" if d == [] else "repete" if d is None else "todos os dias" if len(d) == 7 else "dias úteis" if d == [0, 1, 2, 3, 4] else "fim de semana" if d == [5, 6] else junta([DIAS[x] for x in d])
    dia = f"{a['quando'][8:10]}/{a['quando'][5:7]}" if a["quando"] and not dias else ""
    return " · ".join(x for x in (a["hora"], dias or dia) if x)


def hora_de(texto):
    """«7:30», «7h», «07h30» → (7, 30); ErroAlexa no que não é hora."""
    m = HORA.fullmatch(str(texto or "").strip().lower())
    if not m:
        raise ErroAlexa(alexa.HORA_RUIM)
    return int(m.group(1)), int(m.group(2) or 0)
