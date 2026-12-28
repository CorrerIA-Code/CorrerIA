# A entrada do site: só o Node, sem nenhum pacote a mais. O compose.yml monta esta imagem aqui mesmo.
FROM node:22-alpine
# os programas de base em dia, com as correções de segurança; e sem o npm, que o site não usa e traz as falhas dele
RUN apk upgrade --no-cache && rm -rf /usr/local/lib/node_modules /usr/local/bin/npm /usr/local/bin/npx /usr/local/bin/corepack /opt/yarn* /usr/local/bin/yarn*
ENV NODE_ENV=production
WORKDIR /site
COPY package.json ./
COPY app ./app
# a casa demo (páginas prontas, com dados inventados), que a ação Demonstração publica; sem ela, o site liga do mesmo jeito, sem o demo
RUN mkdir demonstracao && (wget -qO /tmp/d.tgz https://github.com/CorrerIA-Code/CorrerIA/releases/download/demonstracao/demonstracao.tar.gz && tar -xzf /tmp/d.tgz -C demonstracao || echo "Sem a casa demo."); rm -f /tmp/d.tgz
CMD ["node", "app/servidor.js"]
