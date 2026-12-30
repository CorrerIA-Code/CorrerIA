"""mcp_protocol.py: as duas eras do MCP, os valores nos cabeçalhos e os campos que uma ferramenta manda também num cabeçalho (os exemplos são os da especificação)."""
import unittest

from integrations import mcp_protocol as P


class TheHeaders(unittest.TestCase):
    def test_the_values(self):
        for text, sent in (("us-west1", "us-west1"), ("Hello, 世界", "=?base64?SGVsbG8sIOS4lueVjA==?="), (" padded ", "=?base64?IHBhZGRlZCA=?="), ("line1\nline2", "=?base64?bGluZTEKbGluZTI=?="),
                           ("=?base64?literal?=", "=?base64?PT9iYXNlNjQ/bGl0ZXJhbD89?="), ("", "=?base64??="), ("a b\tc", "a b\tc")):
            with self.subTest(text):
                self.assertEqual((P.encode_header(text), P.decode_header(sent)), (sent, text))
        self.assertEqual([P.decode_header(x) for x in (None, "=?base64?%%?=", "=?base64?/w==?=", "=?base64?=")], [None, None, None, "=?base64?="])

    def test_the_eras(self):
        self.assertEqual([P.is_modern(v) for v in (*P.MODERN, "2099-01-01", *P.LEGACY, "", None, "nova")], [True] * (len(P.MODERN) + 1) + [False] * (len(P.LEGACY) + 3))

    def test_the_fields_of_a_tool(self):
        def tool(**fields):
            return {"type": "object", "properties": fields}
        marked = {"type": "string", "x-mcp-header": "Region"}
        self.assertEqual(P.header_fields(tool(region=marked, where=tool(zone={"type": "integer", "x-mcp-header": "Zone"}), query={"type": "string"})), {"Region": ("region",), "Zone": ("where", "zone")})
        self.assertEqual([P.header_fields(x) for x in (None, {}, tool(a={"type": "string", "default": {"x-mcp-header": "é só um valor"}}))], [{}, {}, {}])
        self.assertEqual(P.header_fields(tool(**{"x-mcp-header": {"type": "string"}})), {}, "um campo com esse nome não é a marca")
        for bad in ({"x-mcp-header": "Root"}, tool(a={**marked, "x-mcp-header": ""}), tool(a={**marked, "x-mcp-header": "Com espaço"}), tool(a={**marked, "x-mcp-header": "a\r\nb"}), tool(a={**marked, "type": "number"}),
                    tool(a=marked, b={**marked, "x-mcp-header": "region"}), tool(a={"type": "array", "items": marked}), tool(a={"anyOf": [marked]}), {"$defs": {"a": tool(b=marked)}}):
            with self.subTest(bad), self.assertRaises(ValueError):
                P.header_fields(bad)

    def test_the_headers_of_a_call(self):
        fields = {"Region": ("region",), "Zone": ("where", "zone"), "Now": ("now",), "Missing": ("where", "a", "b")}
        self.assertEqual(P.field_headers(fields, {"region": "São Paulo", "where": {"zone": 42.0, "a": None}, "now": False}),
                         {"Mcp-Param-Region": P.encode_header("São Paulo"), "Mcp-Param-Zone": "42", "Mcp-Param-Now": "false"})
        self.assertEqual(P.field_headers(fields, {"region": None, "where": 3, "now": [1]}), {})


if __name__ == "__main__":
    unittest.main()
