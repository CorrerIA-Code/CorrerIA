"""Home Assistant de mentira para os testes do EconomIA: a API REST que o add-on usa (ha_api) e o WebSocket do Falar.

- REST em {base}/api: /states (todo.*, ai_task.*, conversation.*, stt.*, zone.home, sensores), POST/DELETE /states/<id>,
  /services/ai_task/generate_data, /services/conversation/process, /services/todo/get_items e add_item, /stt/<motor>.
- WebSocket em {ws}: auth_required → auth → auth_ok e o comando assist_pipeline/pipeline/list.
- Respostas da IA com roteiro: ai_answers(quando, resposta, vezes) — quando é um trecho do task_name, uma tupla (trecho
  do task_name, trechos das instruções...) ou uma função que recebe o corpo do pedido. O task_name é um nome
  claro por tipo (o AI_TASKS do servidor), sem a loja, o clube nem a categoria: esses saem das instruções; resposta é um dict (data estruturada), um texto (a IA respondeu em texto), Erro(código,
  corpo) ou uma função que recebe o corpo e devolve um desses.
- Guarda tudo o que chegou em pedidos (método, caminho, cabeçalhos, corpo) para os testes conferirem.

Só biblioteca padrão, num thread, como as FakeStores."""
import base64
import hashlib
import json
import struct
import sys
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOKEN = "token-do-supervisor-de-teste"


def silence_withdrawal(srv):
    """handle_error do servidor falso: o app que desiste no meio (tempo esgotado, conexão fechada) não é erro do teste;
    o resto (um erro no roteiro do teste) continua aparecendo."""
    default_value = srv.handle_error

    def h(request, address):
        if isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            return
        default_value(request, address)
    return h


class Err:
    """Resposta de erro do Home Assistant: o código HTTP e o corpo."""

    def __init__(self, code, body=""):
        self.code, self.body = code, body if isinstance(body, str) else json.dumps(body)


def state(entity, value="on", **attributes):
    return {"entity_id": entity, "state": value, "attributes": attributes}


class FakeHA:
    def __init__(self, token=TOKEN):
        self.token = token
        self.states = {}            # entity_id -> estado
        self.all_items = {}              # todo.x -> [{"uid", "summary", "status"}]
        self.ai_rules = []          # [{"quando", "resp", "vezes"}]
        self.conversation_rules = []    # [{"quando", "resp", "vezes"}] resp: (texto, response_type)
        self.default_ai = Err(500, "sem roteiro para este pedido de IA")
        self.stt = (200, {"result": "success", "text": "leite integral e café"})
        self.pipelines = {"pipelines": [], "preferred_pipeline": None}
        self.ws_accept = True        # False: recusa o token no WebSocket
        self.users = None  # As pessoas do Home Assistant (config/auth/list); None: ele não responde
        self.options = {}             # as opções que o Supervisor guarda do app (a aba Configuração)
        self.requests = []            # (método, caminho, cabeçalhos, corpo)
        self.ai_calls = []        # corpos de ai_task/generate_data
        self.ws_commands = []
        self._uid = 0
        self.lock = threading.Lock()
        self.states["zone.home"] = state("zone.home", "0", latitude=-23.50, longitude=-46.65, friendly_name="Casa")

    # ----- atalhos para montar o cenário -----
    def task_ai(self, entity, name, attachments=True):
        self.states[entity] = state(entity, "unknown", friendly_name=name, supported_features=3 if attachments else 1)

    def agent(self, entity, name):
        self.states[entity] = state(entity, "unknown", friendly_name=name)

    def item_list(self, entity, name, items=()):
        self.states[entity] = state(entity, str(len(items)), friendly_name=name)
        self.all_items[entity] = [dict(it) for it in items]

    def item(self, entity, summary, status="needs_action"):
        self._uid += 1
        it = {"uid": f"uid-{self._uid}", "summary": summary, "status": status}
        self.all_items.setdefault(entity, []).append(it)
        return it

    def ai_answers(self, when, response, times=None):
        self.ai_rules.append({"quando": when, "resp": response, "vezes": times})

    def answers_conversation(self, when, text, kind="action_done", times=None):
        self.conversation_rules.append({"quando": when, "resp": (text, kind), "vezes": times})

    def requests_of(self, excerpt, method=None):
        return [p for p in self.requests if excerpt in p[1] and (method is None or p[0] == method)]

    def all_that_arrived(self):
        """Todo o texto que o add-on mandou para o Home Assistant (caminhos, cabeçalhos e corpos)."""
        return "\n".join(f"{m} {c} {json.dumps(h, ensure_ascii=False)} {b if isinstance(b, str) else json.dumps(b, ensure_ascii=False)}"
                         for m, c, h, b in self.requests)

    def env(self):
        return {"OFERTAS_HA_API": self.api, "OFERTAS_HA_WS": self.ws, "SUPERVISOR_TOKEN": self.token}

    # ----- servidor -----
    def __enter__(self):
        owner = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def _out(self, d, code_id=200):
                b = d if isinstance(d, bytes) else (d.encode() if isinstance(d, str) else json.dumps(d).encode())
                self.send_response(code_id)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def _body(self):
                n = int(self.headers.get("Content-Length") or 0)
                return self.rfile.read(n) if n else b""

            def _ok(self):
                if self.headers.get("Authorization") != "Bearer " + owner.token:
                    self._out({"message": "Invalid authentication"}, 401)
                    return False
                return True

            def do_GET(self):
                if self.headers.get("Upgrade", "").lower() == "websocket":
                    owner.requests.append(("WS", self.path, dict(self.headers), ""))
                    return owner._websocket(self)
                owner.requests.append(("GET", self.path, dict(self.headers), ""))
                if self._ok():
                    owner._get(self)
                return None

            def do_POST(self):
                raw = self._body()
                try:
                    body = json.loads(raw.decode("utf-8")) if raw else None
                except (ValueError, UnicodeDecodeError):
                    body = raw
                owner.requests.append(("POST", self.path, dict(self.headers), body))
                if self._ok():
                    owner._post(self, body)

            def do_DELETE(self):
                owner.requests.append(("DELETE", self.path, dict(self.headers), ""))
                if self._ok():
                    ent = urllib.parse.urlsplit(self.path).path.split("/api/states/", 1)[-1]
                    existed_before = owner.states.pop(ent, None)
                    self._out({"message": "Entity removed."} if existed_before else {"message": "Entity not found."}, 200 if existed_before else 404)

        self._srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self._srv.handle_error = silence_withdrawal(self._srv)
        self._srv.daemon_threads = True
        self.port = self._srv.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}"
        self.api = self.base + "/api"
        self.ws = f"ws://127.0.0.1:{self.port}/api/websocket"
        threading.Thread(target=self._srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        return self

    def __exit__(self, *a):
        self._srv.shutdown()
        self._srv.server_close()

    # ----- REST -----
    def _get(self, h):
        full_path = urllib.parse.urlsplit(h.path).path
        if full_path == "/addons/self/info":  # o Supervisor: todo app lê o que ele guarda dele
            return h._out({"result": "ok", "data": {"slug": "local_ofertas_do_bairro", "options": dict(self.options)}})
        if full_path == "/api/states":
            return h._out(list(self.states.values()))
        if full_path.startswith("/api/states/"):
            e = self.states.get(full_path.split("/api/states/", 1)[1])
            return h._out(e) if e else h._out({"message": "Entity not found."}, 404)
        h._out({"message": "not found"}, 404)
        return None

    def _rule(self, rule_list, body, key):
        with self.lock:
            for r in rule_list:
                q = r["quando"]
                if callable(q):
                    matches = q(body)
                elif isinstance(q, tuple):  # (trecho do nome, trechos das instruções...)
                    instr = str((body or {}).get("instructions") or "")
                    matches = q[0] in str((body or {}).get(key) or "") and all(t in instr for t in q[1:])
                else:
                    matches = q in str((body or {}).get(key) or "")
                if matches and r["vezes"] != 0:
                    if r["vezes"]:
                        r["vezes"] -= 1
                    return r["resp"]
        return None

    def _post(self, h, body):
        u = urllib.parse.urlsplit(h.path)
        full_path = u.path
        if full_path == "/api/services/ai_task/generate_data":
            self.ai_calls.append(body)
            ent = (body or {}).get("entity_id")
            if ent and ent not in self.states:
                return h._out(f"Entity {ent} not found", 400)
            resp = self._rule(self.ai_rules, body, "task_name")
            resp = self.default_ai if resp is None else resp
            if callable(resp):
                resp = resp(body)
            if isinstance(resp, Err):
                return h._out(resp.body.encode(), resp.code)
            return h._out({"changed_states": [], "service_response": {"conversation_id": "c1", "data": resp}})
        if full_path == "/api/services/conversation/process":
            resp = self._rule(self.conversation_rules, body, "agent_id") or ("", "error")
            if callable(resp):
                resp = resp(body)
            if isinstance(resp, Err):
                return h._out(resp.body.encode(), resp.code)
            text, kind = resp
            return h._out({"changed_states": [], "service_response": {
                "response": {"speech": {"plain": {"speech": text, "extra_data": None}}, "card": {}, "language": "pt-BR",
                             "response_type": kind, "data": {}}, "conversation_id": "c2", "continue_conversation": False}})
        if full_path == "/api/services/todo/get_items":
            ent = (body or {}).get("entity_id")
            status = set((body or {}).get("status") or ["needs_action", "completed"])
            items = [dict(i) for i in self.all_items.get(ent, []) if i["status"] in status]
            return h._out({"changed_states": [], "service_response": {ent: {"items": items}}})
        if full_path == "/api/services/todo/add_item":
            ent, name = (body or {}).get("entity_id"), (body or {}).get("item")
            self.item(ent, name)
            return h._out([])
        if full_path == "/api/services/todo/update_item":  # Pelo nome ou pelo uid, como o Home Assistant
            ent, target = (body or {}).get("entity_id"), (body or {}).get("item")
            for i in self.all_items.get(ent, []):
                if target in (i["uid"], i["summary"]):
                    if (body or {}).get("status"):
                        i["status"] = body["status"]
                    break
            return h._out([])
        if full_path == "/api/services/todo/remove_item":
            ent, target = (body or {}).get("entity_id"), (body or {}).get("item")
            targets = target if isinstance(target, list) else [target]
            self.all_items[ent] = [i for i in self.all_items.get(ent, []) if i["uid"] not in targets and i["summary"] not in targets]
            return h._out([])
        if full_path.startswith("/api/states/"):
            ent = full_path.split("/api/states/", 1)[1]
            new_item = ent not in self.states
            self.states[ent] = {"entity_id": ent, "state": str((body or {}).get("state")), "attributes": (body or {}).get("attributes") or {}}
            return h._out(self.states[ent], 201 if new_item else 200)
        if full_path.startswith("/api/stt/"):
            st, d = self.stt
            return h._out(d, st)
        h._out({"message": "not found"}, 404)
        return None

    # ----- WebSocket (só o que o Falar precisa) -----
    def _websocket(self, h):
        key = h.headers.get("Sec-WebSocket-Key", "")
        acceptance = base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()
        h.wfile.write(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                       f"Sec-WebSocket-Accept: {acceptance}\r\n\r\n").encode())
        h.wfile.flush()
        h.close_connection = True

        def send(d):
            b = json.dumps(d).encode()
            hdr = bytes([0x81]) + (bytes([len(b)]) if len(b) < 126 else bytes([126]) + struct.pack(">H", len(b)) if len(b) < 65536
                                   else bytes([127]) + struct.pack(">Q", len(b)))
            h.wfile.write(hdr + b)
            h.wfile.flush()

        def receives():
            b1, b2 = h.rfile.read(2)
            op, n = b1 & 0x0F, b2 & 0x7F
            if n == 126:
                n = struct.unpack(">H", h.rfile.read(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", h.rfile.read(8))[0]
            mask = h.rfile.read(4) if b2 & 0x80 else b"\0\0\0\0"
            data = bytes(c ^ mask[i % 4] for i, c in enumerate(h.rfile.read(n)))
            return op, data

        try:
            send({"type": "auth_required", "ha_version": "2026.11.0"})
            op, data = receives()
            auth = json.loads(data or b"{}")
            if not self.ws_accept or auth.get("access_token") != self.token:
                send({"type": "auth_invalid", "message": "Invalid access token"})
                return
            send({"type": "auth_ok", "ha_version": "2026.11.0"})
            while True:
                op, data = receives()
                if op == 8:
                    return
                cmd = json.loads(data)
                self.ws_commands.append(cmd)
                if cmd.get("type") == "assist_pipeline/pipeline/list":
                    send({"id": cmd["id"], "type": "result", "success": True, "result": self.pipelines})
                elif cmd.get("type") == "config/auth/list" and self.users is not None:
                    send({"id": cmd["id"], "type": "result", "success": True, "result": self.users})
                else:
                    send({"id": cmd["id"], "type": "result", "success": False, "error": {"code": "unknown_command", "message": "Unknown command."}})
        except (OSError, ValueError):
            return
