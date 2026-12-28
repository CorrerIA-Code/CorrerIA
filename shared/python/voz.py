"""Falar: o que você diz vai para a fala para texto do Home Assistant e volta como texto, que a IA lê como uma mensagem colada. O mesmo arquivo no
GerencIA e no EconomIA (tools/iguais.py: ao mudar, copie para o outro); no CronologIA, no ResolvIA e no MemorIA, o lib/voice.js faz o mesmo em
Node.

O motor é o escolhido no app (uma lista, como a da IA: uma linha por motor de fala para texto) ou, sem escolha, o do assistente de voz preferido
(Configurações › Assistentes de voz; com o Home Assistant Cloud, stt.home_assistant_cloud), com o idioma dele; sem assistente, a primeira entidade
stt.*. Uma escolha de antes, de um assistente ("pipeline:<id>"), vale como o motor dele. O Gemini do CorrerIA (GerencIA 1.197.0) e o ChatGPT são mais
dois motores da lista, só para quem os escolhe. O áudio chega do app como PCM cru, 16 kHz, 16 bits, mono (o mesmo que o Assist manda)."""
import http.client
import json
import time
from urllib.parse import quote, urlparse

from shared.ws_ha import ErroWS as ErroVoz, perguntar as _ws_comando

TAXA = 16000
MIN_BYTES = int(TAXA * 2 * 0.4)    # menos de 0,4 s: não falou nada
MAX_BYTES = TAXA * 2 * 125         # pouco mais de 2 minutos
NAO_ENTENDI = "Não entendi. Tente de novo, mais perto do microfone."


SEM_RESPOSTA = "O Home Assistant não respondeu. Espere um pouco e tente de novo."


class Voz:
    def __init__(self, rest, ws, token, log, simulada=False, texto_simulado="Um texto de teste", centrais=None):
        """simulada: sem o Home Assistant (testes e prévia), duas falas de mentira; texto_simulado é o que elas "ouvem".
        centrais: as IAs do CorrerIA que passam a fala para texto, {id: (o nome na lista, ou "" sem ela; o áudio em texto por
        ela)}, duas funções do app para cada uma (o id é o das caixas das IAs)."""
        self.centrais = centrais or {}
        self.rest, self.ws, self.token, self.log, self.simulada = rest, ws, token, log, simulada
        self.texto_simulado = texto_simulado
        self.cache = None
        self.fora = False  # a última leitura ficou sem a resposta do Home Assistant (ele está reiniciando)

    def _ler(self):
        """Assistentes de voz e entidades stt.* do Home Assistant. Guardado por um minuto; sem a resposta dele, por 30 s."""
        if self.cache and time.time() - self.cache[0] < (30 if self.fora else 60):
            return self.cache[1]
        pipes, pref, ents, mudo = [], None, [], False
        if self.token:
            try:
                r = _ws_comando(self.ws, self.token, {"type": "assist_pipeline/pipeline/list"}) or {}
                pipes = [x for x in (r.get("pipelines") or []) if x.get("stt_engine")]
                pref = r.get("preferred_pipeline")
            except Exception as e:  # noqa: BLE001
                mudo = not getattr(e, "recusou", False)
                self.log("Assistentes de voz:", e)
            try:
                u = urlparse(self.rest)
                c = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=15)
                c.request("GET", u.path.rstrip("/") + "/states", headers={"Authorization": f"Bearer {self.token}"})
                r = c.getresponse()
                corpo = r.read()
                if r.status != 200:  # um 502 do Supervisor não é um Home Assistant sem fala para texto
                    raise ValueError(f"resposta {r.status}")
                ents = [x for x in json.loads(corpo or b"[]") if str(x.get("entity_id", "")).startswith("stt.")]
            except Exception as e:  # noqa: BLE001
                mudo = True
                self.log("Fala para texto:", e)
        self.fora = mudo and not pipes and not ents
        valor = (pipes, pref, ents)
        self.cache = (time.time(), valor)
        return valor

    def _centrais(self):
        """O Gemini e o ChatGPT do CorrerIA, quando dá para usar: só entram pela escolha da pessoa, nunca no automático."""
        nomes = [(i, nome()) for i, (nome, _) in self.centrais.items()]
        return [{"id": i, "nome": n, "idioma": "pt-BR", "assistentes": [], "preferido": False} for i, n in nomes if n]

    def opcoes(self):
        """Lista para escolher, como a IA usada pelo app: [{id, nome, idioma, assistentes, preferido}].
        Uma por motor de fala para texto (entidade stt.* ou o motor de um assistente de voz)."""
        if self.simulada:
            return [{"id": "stt.simulada", "nome": "Fala simulada (teste)", "idioma": "pt-BR", "assistentes": ["Home Assistant"], "preferido": True},
                    {"id": "stt.outra_simulada", "nome": "Outra fala simulada (teste)", "idioma": "pt-BR", "assistentes": [], "preferido": False}]
        pipes, pref, ents = self._ler()
        lista = {}
        for p in pipes:
            o = lista.setdefault(p["stt_engine"], {"id": p["stt_engine"], "nome": "", "idioma": "", "assistentes": [], "preferido": False})
            o["assistentes"].append(p.get("name") or "")
            if p.get("id") == pref:
                o["preferido"] = True
                o["idioma"] = p.get("stt_language") or p.get("language") or o["idioma"]
            elif not o["idioma"]:
                o["idioma"] = p.get("stt_language") or p.get("language") or ""
        for e in ents:
            o = lista.setdefault(e["entity_id"], {"id": e["entity_id"], "nome": "", "idioma": "", "assistentes": [], "preferido": False})
            o["nome"] = (e.get("attributes") or {}).get("friendly_name") or ""
        for o in lista.values():
            o["nome"] = o["nome"] or (o["assistentes"][0] if o["assistentes"] else o["id"])
            o["idioma"] = o["idioma"] or "pt-BR"
            o["assistentes"] = [a for a in o["assistentes"] if a]
        return sorted(lista.values(), key=lambda o: (not o["preferido"], o["nome"].lower()))

    def _resolver(self, escolha):
        """A escolha guardada no app como o id de um motor: "pipeline:<id>" (um assistente, como se guardava antes)
        vira o motor dele; "" se não houver escolha."""
        escolha = str(escolha or "").strip()
        if escolha.startswith("pipeline:"):
            pid = escolha.split(":", 1)[1]
            pipes = [{"id": "simulado", "stt_engine": "stt.simulada"}] if self.simulada else self._ler()[0]
            return next((p["stt_engine"] for p in pipes if str(p.get("id")) == pid), escolha)
        return escolha

    def motor(self, escolha=""):
        """{engine, language, name} da fala para texto a usar, ou None: a escolhida no app ou, sem escolha
        (ou se ela sumiu do Home Assistant), a do assistente de voz preferido."""
        ops, escolha = self.opcoes(), self._resolver(escolha)
        o = next((x for x in ops + (self._centrais() if escolha in self.centrais else []) if escolha and x["id"] == escolha), None) \
            or next((x for x in ops if x["preferido"]), None) or (ops[0] if ops else None)
        return {"engine": o["id"], "language": o["idioma"], "name": o["nome"]} if o else None

    def status(self, escolha=""):
        """Pronta ou o motivo; com o motor que vai ser usado, a lista para escolher, a escolhida (se ainda existe) e se
        a escolhida sumiu do Home Assistant (escolha_sumiu: o app avisa que está usando outra). fora: o Home Assistant não
        respondeu; a tela não mostra o Como configurar, que não ajuda."""
        ops = self.opcoes() + self._centrais()
        m = self.motor(escolha)
        if not m and self.fora:
            return {"pronta": False, "fora": True, "opcoes": ops, "motivo": SEM_RESPOSTA}
        if not m:
            return {"pronta": False, "opcoes": ops, "motivo": "Para falar, o Home Assistant precisa de um assistente de voz com fala para texto "
                                                              "(Configurações › Assistentes de voz; com o Home Assistant Cloud ele já vem pronto)."}
        resolvida = self._resolver(escolha)
        existe = any(o["id"] == resolvida for o in ops)
        return {"pronta": True, "motor": m["engine"], "idioma": m["language"], "nome": m["name"], "opcoes": ops, "usando": m["engine"],
                "selecionada": resolvida if existe else "", "escolha_sumiu": bool(resolvida) and not existe}

    def texto(self, pcm, escolha=""):
        """PCM cru (16 kHz, 16 bits, mono) para texto."""
        if not pcm or len(pcm) < MIN_BYTES:
            raise ErroVoz("Não ouvi nada. Toque no microfone e fale.")
        if len(pcm) > MAX_BYTES:
            raise ErroVoz("Fale até 2 minutos de cada vez.")
        m = self.motor(escolha)
        if not m:
            raise ErroVoz(self.status(escolha)["motivo"])
        if m["engine"] in self.centrais:
            txt = self.centrais[m["engine"]][1](pcm)
            if not txt:
                raise ErroVoz(NAO_ENTENDI)
            return {"texto": txt, "nome": m["name"]}
        if self.simulada:
            time.sleep(0.8)
            return {"texto": self.texto_simulado, "nome": m["name"]}
        u = urlparse(self.rest)
        # nomes dos cabeçalhos escritos exatamente assim: o proxy do Supervisor só repassa "X-Speech-Content" desse jeito
        c = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=90)
        try:
            c.putrequest("POST", u.path.rstrip("/") + "/stt/" + quote(m["engine"]), skip_accept_encoding=True)
            c.putheader("Authorization", f"Bearer {self.token}")
            c.putheader("Content-Type", "application/octet-stream")
            c.putheader("X-Speech-Content", f"format=wav; codec=pcm; sample_rate={TAXA}; bit_rate=16; channel=1; language={m['language']}")
            c.putheader("Content-Length", str(len(pcm)))
            c.endheaders()
            c.send(pcm)
            r = c.getresponse()
            corpo = r.read().decode("utf-8", "replace")
        except (OSError, http.client.HTTPException) as e:  # o motivo técnico fica no Registro; na tela, o que fazer
            self.log(f"Fala para texto ({m['engine']}): sem resposta: {e}")
            raise ErroVoz(SEM_RESPOSTA) from None
        finally:
            c.close()
        if not 200 <= r.status < 300:
            self.cache = None
            self.log(f"Fala para texto ({m['engine']}): {r.status} {corpo[:200]}")
            raise ErroVoz("A fala para texto não aceitou o áudio. Tente de novo." if r.status in (400, 415)
                          else "A fala para texto do Home Assistant falhou. Tente de novo.")
        try:
            j = json.loads(corpo)
        except ValueError:
            j = {}
        txt = str(j.get("text") or "").strip()
        if j.get("result") != "success" or not txt:
            raise ErroVoz(NAO_ENTENDI)
        return {"texto": txt, "nome": m["name"]}
