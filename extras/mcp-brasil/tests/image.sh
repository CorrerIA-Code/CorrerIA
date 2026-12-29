#!/bin/bash
# O que só a imagem mostra (a ação CorrerIA - Release roda depois do start-image.sh): bash tests/image.sh <imagem>
# Ela liga com os limites do site/compose.yml, na rede dos módulos; outro contêiner dali pergunta o que ela oferece, e quem atende não é o root.
set -euo pipefail
image=$1; name=extra_in_test; share=$(mktemp -d); chmod 755 "$share"
clean() { docker rm -f "$name" >/dev/null 2>&1 || true; docker network rm "$name" >/dev/null 2>&1 || true; sudo rm -rf "$share"; }
trap clean EXIT
docker network create --subnet 172.30.32.0/23 "$name" >/dev/null
docker run -d --name "$name" --hostname mcp-brasil --network "$name" --init --read-only --tmpfs /tmp --security-opt no-new-privileges:true \
  --cap-drop ALL --cap-add CHOWN --cap-add SETUID --cap-add SETGID --cap-add KILL -v "$share:/share/mcp_brasil" "$image" >/dev/null
for _ in $(seq 90); do if [ -f "$share/integracao.json" ]; then break; fi; sleep 1; done
sleep 2
docker logs "$name" 2>&1 | tail -n 20
cat "$share/integracao.json"; echo
docker run --rm --network "$name" --entrypoint python3 "$image" -c '
import json, sys, urllib.request
sys.path.insert(0, "/app")
import catalog
ask = urllib.request.Request("http://mcp-brasil:8099/mcp", json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}).encode(),
                             {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"})
tools = json.load(urllib.request.urlopen(ask, timeout=20))["result"]["tools"]
print(len(tools), "ferramentas")
assert len(tools) == sum(map(len, catalog.OFFERED.values()))'
users=$(docker top "$name" -o pid,uid,args | grep run.py | grep -v -- '-- python3' | awk '{print $2}' | sort -u)
echo "quem roda: $users"; test "$users" = 1000
docker stop -t 10 "$name" >/dev/null
if [ -f "$share/integracao.json" ]; then echo "::error title=O arquivo ficou::parado, o MCP Brasil tem de tirar o integracao.json"; exit 1; fi
