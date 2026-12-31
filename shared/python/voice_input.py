"""O Falar: o que você diz vai para a fala para texto do Home Assistant e volta como texto, que a IA lê como uma mensagem colada. Nos apps
em Node, o voice.js faz o mesmo.

O motor é o escolhido no app ou, sem escolha, o do assistente de voz preferido, com o idioma dele; sem assistente, a primeira entidade
stt.*. Uma escolha antiga, de um assistente ("pipeline:<id>"), vale como o motor dele. O Gemini e o ChatGPT do CorrerIA são mais dois
motores da lista, só para quem os escolhe. O áudio chega do app como PCM cru, 16 kHz, 16 bits, mono (o mesmo que o Assist manda)."""
import http.client
import json
import time
from urllib.parse import quote, urlparse

from shared.ws_ha import WsError as ErroVoz, ask as _ws_comando

RATE = 16000
MIN_BYTES = int(RATE * 2 * 0.4)    # menos de 0,4 s: não falou nada
MAX_BYTES = RATE * 2 * 305         # pouco mais de 5 minutos, o maior Falar por até
NOT_UNDERSTOOD = "Não entendi. Tente de novo, mais perto do microfone."


NO_ANSWER = "O Home Assistant não respondeu. Espere um pouco e tente de novo."


class VoiceInput:
    def __init__(self, rest, ws, token, log, simulated=False, simulated_text="Um texto de teste", hubs=None):
        """simulada: sem o Home Assistant (testes e prévia), duas falas de mentira; simulated_text é o que elas "ouvem".
        centrais: as IAs do CorrerIA que passam a fala para texto, {id: (o nome na lista, ou "" sem ela; o áudio em texto por
        ela)}, duas funções do app para cada uma (o id é o das caixas das IAs)."""
        self.hubs = hubs or {}
        self.rest, self.ws, self.token, self.log, self.simulated = rest, ws, token, log, simulated
        self.simulated_text = simulated_text
        self.cache = None
        self.outside = False  # a última leitura ficou sem a resposta do Home Assistant (ele está reiniciando)

    def _read(self):
        """Assistentes de voz e entidades stt.* do Home Assistant. Guardado por um minuto; sem a resposta dele, por 30 s."""
        if self.cache and time.time() - self.cache[0] < (30 if self.outside else 60):
            return self.cache[1]
        pipes, pref, ents, is_muted = [], None, [], False
        if self.token:
            try:
                r = _ws_comando(self.ws, self.token, {"type": "assist_pipeline/pipeline/list"}) or {}
                pipes = [x for x in (r.get("pipelines") or []) if x.get("stt_engine")]
                pref = r.get("preferred_pipeline")
            except Exception as e:  # noqa: BLE001
                is_muted = not getattr(e, "refused", False)
                self.log("Assistentes de voz:", e)
            try:
                u = urlparse(self.rest)
                c = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=15)
                c.request("GET", u.path.rstrip("/") + "/states", headers={"Authorization": f"Bearer {self.token}"})
                r = c.getresponse()
                body = r.read()
                if r.status != 200:  # um 502 do Supervisor não é um Home Assistant sem fala para texto
                    raise ValueError(f"resposta {r.status}")
                ents = [x for x in json.loads(body or b"[]") if str(x.get("entity_id", "")).startswith("stt.")]
            except Exception as e:  # noqa: BLE001
                is_muted = True
                self.log("Fala para texto:", e)
        self.outside = is_muted and not pipes and not ents
        value = (pipes, pref, ents)
        self.cache = (time.time(), value)
        return value

    def _hubs(self):
        """O Gemini e o ChatGPT do CorrerIA, quando dá para usar: só entram pela escolha da pessoa, nunca no automático."""
        names = [(i, name()) for i, (name, _) in self.hubs.items()]
        return [{"id": i, "nome": n, "idioma": "pt-BR", "assistentes": [], "preferido": False} for i, n in names if n]

    def options(self):
        """Lista para escolher, como a IA usada pelo app: [{id, nome, idioma, assistentes, preferido}].
        Uma por motor de fala para texto (entidade stt.* ou o motor de um assistente de voz)."""
        if self.simulated:
            return [{"id": "stt.simulada", "nome": "Fala simulada (teste)", "idioma": "pt-BR", "assistentes": ["Home Assistant"], "preferido": True},
                    {"id": "stt.outra_simulada", "nome": "Outra fala simulada (teste)", "idioma": "pt-BR", "assistentes": [], "preferido": False}]
        pipes, pref, ents = self._read()
        item_list = {}
        for p in pipes:
            o = item_list.setdefault(p["stt_engine"], {"id": p["stt_engine"], "nome": "", "idioma": "", "assistentes": [], "preferido": False})
            o["assistentes"].append(p.get("name") or "")
            if p.get("id") == pref:
                o["preferido"] = True
                o["idioma"] = p.get("stt_language") or p.get("language") or o["idioma"]
            elif not o["idioma"]:
                o["idioma"] = p.get("stt_language") or p.get("language") or ""
        for e in ents:
            o = item_list.setdefault(e["entity_id"], {"id": e["entity_id"], "nome": "", "idioma": "", "assistentes": [], "preferido": False})
            o["nome"] = (e.get("attributes") or {}).get("friendly_name") or ""
        for o in item_list.values():
            o["nome"] = o["nome"] or (o["assistentes"][0] if o["assistentes"] else o["id"])
            o["idioma"] = o["idioma"] or "pt-BR"
            o["assistentes"] = [a for a in o["assistentes"] if a]
        return sorted(item_list.values(), key=lambda o: (not o["preferido"], o["nome"].lower()))

    def _resolver(self, choice):
        """A escolha guardada no app como o id de um motor: "pipeline:<id>" (um assistente, como se guardava antes)
        vira o motor dele; "" se não houver escolha."""
        choice = str(choice or "").strip()
        if choice.startswith("pipeline:"):
            pid = choice.split(":", 1)[1]
            pipes = [{"id": "simulado", "stt_engine": "stt.simulada"}] if self.simulated else self._read()[0]
            return next((p["stt_engine"] for p in pipes if str(p.get("id")) == pid), choice)
        return choice

    def engine(self, choice=""):
        """{engine, language, name} da fala para texto a usar, ou None: a escolhida no app ou, sem escolha
        (ou se ela sumiu do Home Assistant), a do assistente de voz preferido."""
        ops, choice = self.options(), self._resolver(choice)
        o = next((x for x in ops + (self._hubs() if choice in self.hubs else []) if choice and x["id"] == choice), None) \
            or next((x for x in ops if x["preferido"]), None) or (ops[0] if ops else None)
        return {"engine": o["id"], "language": o["idioma"], "name": o["nome"]} if o else None

    def status(self, choice=""):
        """Pronta ou o motivo; com o motor que vai ser usado, a lista para escolher, a escolhida (se ainda existe) e se ela sumiu do Home
        Assistant (escolha_sumiu: o app avisa que está usando outra). fora: o Home Assistant não respondeu; a tela não mostra o Como
        configurar, que não ajuda."""
        ops = self.options() + self._hubs()
        m = self.engine(choice)
        if not m and self.outside:
            return {"pronta": False, "fora": True, "opcoes": ops, "motivo": NO_ANSWER}
        if not m:
            return {"pronta": False, "opcoes": ops, "motivo": "Para falar, o Home Assistant precisa de um assistente de voz com fala para texto "
                                                              "(Configurações › Assistentes de voz; com o Home Assistant Cloud ele já vem pronto)."}
        resolved = self._resolver(choice)
        exists = any(o["id"] == resolved for o in ops)
        return {"pronta": True, "motor": m["engine"], "idioma": m["language"], "nome": m["name"], "opcoes": ops, "usando": m["engine"],
                "selecionada": resolved if exists else "", "escolha_sumiu": bool(resolved) and not exists}

    def text(self, pcm, choice=""):
        """PCM cru (16 kHz, 16 bits, mono) para texto."""
        if not pcm or len(pcm) < MIN_BYTES:
            raise ErroVoz("Não ouvi nada. Toque no microfone e fale.")
        if len(pcm) > MAX_BYTES:
            raise ErroVoz("Fale até 5 minutos de cada vez.")
        m = self.engine(choice)
        if not m:
            raise ErroVoz(self.status(choice)["motivo"])
        if m["engine"] in self.hubs:
            txt = self.hubs[m["engine"]][1](pcm)
            if not txt:
                raise ErroVoz(NOT_UNDERSTOOD)
            return {"texto": txt, "nome": m["name"]}
        if self.simulated:
            time.sleep(0.8)
            return {"texto": self.simulated_text, "nome": m["name"]}
        u = urlparse(self.rest)
        # nomes dos cabeçalhos escritos exatamente assim: o proxy do Supervisor só repassa "X-Speech-Content" desse jeito
        c = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=90)
        try:
            c.putrequest("POST", u.path.rstrip("/") + "/stt/" + quote(m["engine"]), skip_accept_encoding=True)
            c.putheader("Authorization", f"Bearer {self.token}")
            c.putheader("Content-Type", "application/octet-stream")
            c.putheader("X-Speech-Content", f"format=wav; codec=pcm; sample_rate={RATE}; bit_rate=16; channel=1; language={m['language']}")
            c.putheader("Content-Length", str(len(pcm)))
            c.endheaders()
            c.send(pcm)
            r = c.getresponse()
            body = r.read().decode("utf-8", "replace")
        except (OSError, http.client.HTTPException) as e:  # o motivo técnico fica no Registro; na tela, o que fazer
            self.log(f"Fala para texto ({m['engine']}): sem resposta: {e}")
            raise ErroVoz(NO_ANSWER) from None
        finally:
            c.close()
        if not 200 <= r.status < 300:
            self.cache = None
            self.log(f"Fala para texto ({m['engine']}): {r.status} {body[:200]}")
            raise ErroVoz("A fala para texto não aceitou o áudio. Tente de novo." if r.status in (400, 415)
                          else "A fala para texto do Home Assistant falhou. Tente de novo.")
        try:
            j = json.loads(body)
        except ValueError:
            j = {}
        txt = str(j.get("text") or "").strip()
        if j.get("result") != "success" or not txt:
            raise ErroVoz(NOT_UNDERSTOOD)
        return {"texto": txt, "nome": m["name"]}
