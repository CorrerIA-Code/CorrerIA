"""Um PacoteVício de mentira, com as respostas no formato da documentação deles: a chave, a cota nos cabeçalhos, o crédito na frente dos eventos e
a J&T, que pede o CPF. Encomendas, códigos e pessoas inventados."""
import unittest.mock as mock

from tests.base import ServidorFalso
from integrations import pacotevicio
from shared import internet

KEY = "pv1_" + "a1b2c3d4" * 4
OTHER_KEY = "pv1_" + "f0f0f0f0" * 4
CPF = "52998224725"
SHOES, DOG_FOOD, LAMP = "AA123456785BR", "QB987654326BR", "NX203040503BR"  # dos Correios, com o dígito certo
JT_CODE, SHOPEE_CODE = "888000000000001", "BR240000000000X"
CREDIT = {"timestamp": "2027-01-10T11:59:59Z", "status": "unknown", "description": "Rastreio fornecido por PacoteVicio.dev", "location": None, "destination": None, "courier_status_code": None,
          "courier_status_label": None, "detail": None, "comment": None}


def event(status, text, stamp="2027-01-11T15:00:00Z", city="Curitiba", state="PR", facility="Unidade de Distribuição"):
    return {"timestamp": stamp, "status": status, "description": text, "location": {"country": "BR", "state": state, "city": city, "facility": facility} if city else None, "destination": None,
            "courier_status_code": "XX", "courier_status_label": text, "detail": None, "comment": None}


def package(code, status="in_transit", *events, courier="correios", free=True, **more):
    events = list(events) or [event("collected", "Objeto postado", "2027-01-10T12:00:00Z", "Franca", "SP"), event(status, "Objeto em trânsito")]
    return {"tracking_code": code, "courier": courier, "status": status, "status_updated_at": events[-1]["timestamp"], "service": None, "package_description": None, "origin": None, "destination": None,
            "estimated_delivery_date": None, "estimated_delivery": None, "delivered_at": None, "recipient": None, "events": [*([CREDIT] if free else []), *events], **more}


def error(status, code, headers=None, **more):
    return status, {"error": {"code": code, "message": "Texto deles.", "request_id": "r-1", **more}}, headers or {}


class FakeTracking(ServidorFalso):
    """packages: {código: a resposta, um error(…) ou uma função(handler)}; asked: [(caminho, o CPF que foi)] das consultas."""

    def __init__(self):
        super().__init__()
        self.packages, self.asked, self.left, self.limit, self.quota_header, self.down = {}, [], 1000, 1000, True, None
        self.couriers = [{"id": "correios", "name": "Correios", "required_headers": []}, {"id": "jtexpress", "name": "J&T Express", "required_headers": ["X-Tracking-Document"]},
                         {"id": "nova", "name": "Transportadora Nova", "required_headers": []}, {"id": "<b>", "name": "x"}]
        self.rotas = self

    def headers_now(self):
        if not self.quota_header:
            return {}
        return {"RateLimit-Policy": f'"burst";q=10;w=60, "quota";q={self.limit};w=2592000', "RateLimit": f'"burst";r=9;t=41, "quota";r={self.left};t=1209600'}

    def get(self, path):
        return lambda handler, body: self.answer(handler, path)

    def answer(self, handler, path):
        if self.down:
            return self.down
        if handler.headers.get("X-API-Key") != KEY:
            return error(401, "invalid_api_key")
        if path == "/v1/couriers":
            return 200, {"data": self.couriers}, self.headers_now()
        code, document = path.rsplit("/", 1)[-1], handler.headers.get("X-Tracking-Document")
        self.asked.append((path.removeprefix("/v1/track/"), document))
        if self.left <= 0:
            return error(429, "quota_exceeded", {**self.headers_now(), "Retry-After": "1209600"})
        if code == JT_CODE and not document:
            return error(422, "document_required", self.headers_now(), courier="jtexpress")
        found = self.packages.get(code)
        found = found(handler) if callable(found) else found
        if isinstance(found, tuple):
            return found
        self.left -= 1
        return (200, found, self.headers_now()) if found else error(404, "tracking_not_found", self.headers_now())


def serve(test):
    """O PacoteVício de mentira no lugar do de verdade, até o fim do teste."""
    fake = FakeTracking()
    test.addCleanup(fake.fechar)
    for where, name, value in ((pacotevicio, "API", fake.url + "/v1"), (internet, "REDE_LOCAL_TESTE", True)):
        p = mock.patch.object(where, name, value)
        p.start()
        test.addCleanup(p.stop)
    return fake
