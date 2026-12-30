"""Falar nas caixas da casa, para quem está sem o celular na mão: o remédio que passou da hora e as rondas. Desligado de início, e só nas
caixas que a pessoa escolher. Quais servem, o próprio Home Assistant diz, pelo que cada aparelho sabe fazer, nunca pelo nome da integração:

- a caixa que recebe o recado por entidades notify (os Echo): a que só fala e a que também leva um título, que toca o sininho antes. O grupo
de caixas só tem a segunda, e fica nas «outras»: um recado só sai em todas as Alexas de uma vez se a pessoa escolher;
- as outras (media_player que toca um arquivo), pela Texto para fala (tts.speak). A TV e a conta de música (um serviço, não um aparelho) ficam de fora.

A que não diz que é uma caixa de som vai para as «outras»: a pessoa decide.

O nome do remédio e os valores em dinheiro nunca são falados, porque a casa toda ouve; o nome do remédio também não vai para o registro.
No horário de silêncio, nada; o remédio atrasado mais de 2 horas já não é falado (melhor calar que mandar tomar a dose da noite de
manhã)."""
import hashlib
import re
import threading
import time
from datetime import datetime, timedelta

from ai import central as C
from integrations.house_assist import dobrar

TIPOS = ("remedio", "ronda", "ronda_atrasada")
BASICO = ("remedio", "ronda")
EM_PALAVRAS = {"remedio": "o remédio atrasado", "ronda": "a ronda concluída", "ronda_atrasada": "a ronda atrasada"}
DE, ATE = "22:00", "07:00"
HORA = re.compile(r"(?:[01]\d|2[0-3]):[0-5]\d")
ID = re.compile(r"(?:notify|media_player)\.[a-z0-9_]{1,200}")
TOCA_ARQUIVO, ANUNCIA = 512, 1 << 20    # MediaPlayerEntityFeature: PLAY_MEDIA e MEDIA_ANNOUNCE
COM_TITULO = 1    # NotifyEntityFeature.TITLE
SININHO = re.compile(r"announce|anuncio|anúncio|sino|chime", re.I)  # num Home Assistant que ainda não diz o que a entidade aceita
ATRASADO = re.compile(r"atrasado (\d{1,4}) (min|h)(?: · (.{1,80}))?")
VELHO_MIN = 120
GUARDA_SEG = 300
TENTA_SEG = 2 * 3600  # a ronda atrasada que nenhuma caixa aceitou tenta de novo por duas horas
TESTE = "Teste do CorrerIA. É assim que o recado sai nesta caixa."


def em_silencio(agora, de, ate):
    """O horário de silêncio vai até a manhã do dia seguinte quando começa à noite. Os dois iguais ou vazios: sem silêncio."""
    h = agora.strftime("%H:%M")
    return False if not de or not ate or de == ate else de <= h < ate if de < ate else h >= de or h < ate


def _nome(estado, r):
    """O nome da caixa: o da entidade sem o «Speak» do fim, que é o nome que o Home Assistant dá à voz."""
    nome = " ".join(str((estado.get("attributes") or {}).get("friendly_name") or r["entity_id"].split(".")[1].replace("_", " ")).split())
    for fim in (r.get("name"), r.get("original_name"), "Speak", "Falar"):
        if fim and dobrar(nome).endswith(" " + dobrar(fim)):
            return nome[:-len(fim)].strip(" -·")
    return nome


def _toca_o_sino(estado, r):
    aceita = (estado.get("attributes") or {}).get("supported_features")
    return bool(aceita & COM_TITULO) if isinstance(aceita, int) and aceita else bool(SININHO.search(f"{r.get('translation_key') or ''} {str(r.get('unique_id') or '').rsplit('-', 1)[-1]}"))


def listar(estados, registro, com_voz, aparelhos=(), escolhidas=()):
    """[{id, nome, tipo: alexa (fala por uma entidade notify) ou voz, sino?: a entidade que toca o sininho antes, fora?, outra?: não diz que é uma caixa de som}] pelo
    nome. com_voz: há Texto para fala. escolhidas: a que a pessoa já usa fica na lista, mesmo sem dizer que serve."""
    est = {s["entity_id"]: s for s in estados if isinstance(s, dict) and s.get("entity_id")}
    reg = {r["entity_id"]: r for r in registro if isinstance(r, dict) and r.get("entity_id")}
    servicos = {d.get("id") for d in aparelhos if isinstance(d, dict) and d.get("entry_type") == "service"}
    fora = lambda i: (est.get(i) or {}).get("state") == "unavailable"  # noqa: E731
    tem = {}  # o que há em cada aparelho: os domínios e, se há, a classe do media_player
    for i, r in reg.items():
        if r.get("device_id"):
            tem.setdefault(r["device_id"], {})[i.split(".")[0]] = ((est.get(i) or {}).get("attributes") or {}).get("device_class")
    vozes, out = {}, []
    for i, r in reg.items():
        do = tem.get(r.get("device_id")) or {}
        if i.startswith("notify.") and i in est and do and not r.get("hidden_by") and r["device_id"] not in servicos and "device_tracker" not in do and do.get("media_player") != "tv":
            vozes.setdefault(r["device_id"], {}).setdefault("sino" if _toca_o_sino(est[i], r) else "fala", r)
    for d, e in vozes.items():
        if "fala" in e:
            i, sino = e["fala"]["entity_id"], (e.get("sino") or {}).get("entity_id")
            out.append({"id": i, "nome": _nome(est[i], e["fala"]), "tipo": "alexa", **({"sino": sino} if sino and not fora(sino) else {}), **({"fora": True} if fora(i) else {}),
                        **({} if sino or "media_player" in tem[d] else {"outra": True})})
        elif "media_player" in tem[d]:
            i = e["sino"]["entity_id"]
            out.append({"id": i, "nome": _nome(est[i], e["sino"]), "tipo": "alexa", "outra": True, **({"fora": True} if fora(i) else {})})
    ja = {d for d, e in vozes.items() if "fala" in e or "media_player" in tem[d]}
    for i, s in est.items():
        a, r = s.get("attributes") or {}, reg.get(i) or {}
        toca = a.get("supported_features")
        serve = isinstance(toca, int) and toca & TOCA_ARQUIVO and a.get("device_class") != "tv" and r.get("device_id") not in servicos | ja and not r.get("hidden_by")
        if com_voz and i.startswith("media_player.") and (serve or i in escolhidas):
            caixa = i in escolhidas or a.get("device_class") == "speaker" or toca & ANUNCIA
            out.append({"id": i, "nome": _nome(s, {"entity_id": i}), "tipo": "voz", **({"fora": True} if fora(i) else {}), **({} if caixa else {"outra": True})})
    return sorted(out, key=lambda x: (dobrar(x["nome"]), x["id"]))


def voz(motores):
    """(a Texto para fala que fala português, o código do idioma dela) ou None. A que o Home Assistant diz que vai sair fica por último."""
    boas = [m for m in motores if isinstance(m, dict) and m.get("engine_id") and m.get("supported_languages")]
    m = next(iter(sorted(boas, key=lambda x: (x.get("deprecated") is True, not str(x["engine_id"]).startswith("tts.")))), None)
    return (m["engine_id"], m["supported_languages"][0]) if m else None


# ---- o que é falado

def junta(nomes):
    return nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + " e " + nomes[-1]


def limpo(texto):
    """Só o que dá para falar: sem os sinais que a caixa leria como código."""
    return " ".join(re.sub(r"[<>&*_`#]+", " ", str(texto or "")).split())


def periodo(t):
    return "manhã" if 4 <= t.hour < 12 else "tarde" if 12 <= t.hour < 18 else "noite"


def atrasados(linhas, agora):
    """[{chave, de, periodo}] dos remédios que passaram da hora, das linhas do «agora» do CronologIA. O nome do remédio só entra na
    chave, embaralhado."""
    out = []
    for l in linhas or []:
        m = ATRASADO.fullmatch(str(l.get("detalhe") or "")) if l.get("tipo") == "remedio" and l.get("tom") == "atrasado" else None
        minutos = int(m.group(1)) * (60 if m.group(2) == "h" else 1) if m else None
        if m and minutos < VELHO_MIN:
            de = limpo(m.group(3))
            de = "" if dobrar(de) in ("todos", "casa", "a casa") else de
            out.append({"chave": hashlib.sha256(f"{l.get('texto')}|{de}".encode()).hexdigest()[:16], "de": de, "periodo": periodo(agora - timedelta(minutes=minutos))})
    return out


def frase_remedios(itens):
    """«Está na hora do remédio da manhã de Ana e Beto.» Um remédio ou vários, a casa ouve a mesma coisa: nunca quais são."""
    grupos = {}
    for x in itens:
        grupos.setdefault(x["periodo"], []).append(x["de"])
    frases = []
    for p, de in grupos.items():
        nomes = list(dict.fromkeys(n for n in de if n))
        varios = len(de) > max(1, len(nomes))
        frases.append(f"Está na hora {'dos remédios' if varios else 'do remédio'} da {p}" + (f" de {junta(nomes)}" if nomes and all(de) else "") + ".")
    return " ".join(frases)


def frase_ronda(nome, onde, pessoa, faltam):
    """«Ronda da casa concluída por Ana: Cozinha. Ainda atrasadas: Sala e Quarto.»"""
    feita = f"{nome} concluída" + (f" por {pessoa}" if pessoa else "") + (f": {onde}" if onde else "")
    mais = len(faltam) - 5
    return limpo(feita + "." + (f" Ainda atrasadas: {junta([*faltam[:5], *([f'mais {mais}'] if mais > 0 else [])])}." if faltam else ""))


class Caixas:
    """opcoes: a config; estados, registro, aparelhos, motores: do Home Assistant, e um erro neles sobe; chamar(servico, corpo)."""

    def __init__(self, arq, *, opcoes, estados, registro, motores, chamar, log, aparelhos=lambda: [], agora=datetime.now, relogio=time.time):
        self.arq, self.opcoes, self.estados, self.registro, self.motores, self.chamar = arq, opcoes, estados, registro, motores, chamar
        self.aparelhos = aparelhos
        self.log, self.agora, self.relogio = log, agora, relogio
        self.trava, self.guardado, self.falados, self.tentando = threading.RLock(), None, {}, None

    def ver(self, forcar=False):
        """{caixas, voz}: as da casa agora, guardadas por 5 minutos."""
        with self.trava:
            if not forcar and self.guardado and self.relogio() - self.guardado[0] < GUARDA_SEG:
                return self.guardado[1]
        v = voz(self.motores())
        r = {"caixas": listar(self.estados(), self.registro(), bool(v), self.aparelhos(), self.opcoes().get("falar_onde") or ()), "voz": v}
        with self.trava:
            self.guardado = (self.relogio(), r)
        return r

    def fala(self, tipo):
        """Dá para falar isto agora? A chave ligada, a caixa e o tipo escolhidos e fora do horário de silêncio."""
        c = self.opcoes()
        return bool(c["falar_on"] and c["falar_onde"] and tipo in c["falar_que"] and not em_silencio(self.agora(), c["falar_de"], c["falar_ate"]))

    def falar(self, texto):
        """Fala nas caixas escolhidas; devolve o nome das que receberam. Uma que falha não cala as outras."""
        c, v = self.opcoes(), self.ver()
        quais = [x for x in v["caixas"] if x["id"] in c["falar_onde"]]
        if len(quais) < len(c["falar_onde"]):  # a caixa que mudou de nome ou voltou agora: olha de novo antes de desistir
            v = self.ver(True)
            quais = [x for x in v["caixas"] if x["id"] in c["falar_onde"]]
        foram = []
        for tipo in ("alexa", "voz"):
            deste = [x for x in quais if x["tipo"] == tipo and not x.get("fora")]
            if not deste:
                continue
            try:
                if tipo == "alexa":
                    self.chamar("notify/send_message", {"entity_id": [x.get("sino") if c["falar_sino"] and x.get("sino") else x["id"] for x in deste], "message": texto})
                else:
                    self.chamar("tts/speak", {"entity_id": v["voz"][0], "media_player_entity_id": [x["id"] for x in deste], "message": texto, "language": v["voz"][1], "cache": False})
                foram += [x["nome"] for x in deste]
            except Exception as e:  # noqa: BLE001 (o Home Assistant fora do ar ou a caixa que não aceitou)
                self.log("Falar nas caixas:", e)
        return foram

    def dizer(self, tipo, texto):
        """Fala um aviso, se dá, e anota no registro sem o texto."""
        if not texto or not self.fala(tipo):
            return []
        try:
            foram = self.falar(texto)
        except Exception as e:  # noqa: BLE001 (sem a resposta do Home Assistant, fica para a volta seguinte)
            self.log("Falar nas caixas:", e)
            return []
        if foram:
            self.log(f"Falei {EM_PALAVRAS[tipo]} em: {', '.join(foram)}")
        return foram

    def remedios(self, linhas):
        """Cada remédio que passou da hora é falado uma vez, os do mesmo momento juntos. O que saiu da lista (tomado, pulado) e
        voltou a atrasar é outro. A caixa que não aceitou tenta na volta seguinte."""
        with self.trava:
            agora_, conta = atrasados(linhas, self.agora()), {}
            novos = []
            for x in agora_:
                conta[x["chave"]] = conta.get(x["chave"], 0) + 1
                if conta[x["chave"]] > self.falados.get(x["chave"], 0):
                    novos.append(x)
            self.falados = {k: min(n, self.falados.get(k, 0)) for k, n in conta.items()}
            if novos and self.dizer("remedio", frase_remedios(novos)):
                self.falados = conta
            return novos

    def ronda_atrasada(self, hora, texto):
        """Uma vez por dia, a partir do horário do aviso das rondas. texto: a frase, só pedida na hora; vazia, nada atrasado hoje."""
        agora_ = self.agora()
        hoje = agora_.strftime("%Y-%m-%d")
        if not self.fala("ronda_atrasada") or agora_.strftime("%H:%M") < hora or (C._ler_json(self.arq) or {}).get("ronda") == hoje:
            return []
        if not self.tentando or self.tentando[0] != hoje:
            self.tentando = (hoje, self.relogio())
        t = limpo(texto())
        foram = self.dizer("ronda_atrasada", t)
        if foram or not t or self.relogio() - self.tentando[1] >= TENTA_SEG:
            C._gravar_json(self.arq, {"ronda": hoje})
        return foram

    def testar(self):
        """O Testar da tela: fala agora, também no horário de silêncio, porque quem tocou está esperando ouvir."""
        if not self.opcoes()["falar_onde"]:
            raise ValueError("Escolha uma caixa.")
        try:
            self.ver(True)
            foram = self.falar(TESTE)
        except Exception as e:  # noqa: BLE001
            self.log("Falar nas caixas:", e)
            raise ValueError("O Home Assistant não respondeu. Espere um pouco e tente de novo.") from e
        if not foram:
            raise ValueError("A caixa não respondeu. Veja se ela está ligada e tente de novo.")
        return foram
