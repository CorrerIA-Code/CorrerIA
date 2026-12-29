---
paths:
  - "apps/*/app/**/*.py"
  - "apps/*/rootfs/app/server.js"
  - "apps/*/rootfs/app/{lib,routes,services,data,integrations,ai,helpers}/**"
  - "apps/*/apparmor.txt"
  - "apps/*/Dockerfile*"
  - "shared/python/**"
  - "shared/node/**"
  - "site/**"
---

# Regras do servidor (as que mais escapam)

O detalhe: as skills `security`, `data` e `self-hosted`.

1. O servidor decide, a tela só mostra: importar, restaurar, apagar tudo, baixar o banco e mexer numa chave são de quem administra.
2. Rota nova da tela passa pela função que confere quem abre o app, sem exceção.
3. Tudo o que vem de fora tem limite: o corpo, o que um arquivo compactado vira ao abrir, e o tempo.
4. Endereço escrito por alguém só abre pela função do app que barra a rede de casa, também nos redirecionamentos.
5. Chave, senha e sessão: arquivo próprio em `/data` (600), fora do banco, do Exportar e do registro.
6. Dado da casa: no banco SQLite, pelas funções do app. O que não se conseguiu ler nunca é gravado por cima.
7. Campo novo: quem lê aceita o registro antigo; o Exportar, o Backup, o Importar, as Versões e o Começar do zero cuidam dele.
8. Funciona com e sem o Home Assistant: um serviço ou estado novo dele também precisa existir no site (`site/app/lib/requests.js`).
9. Pasta, programa ou conexão nova entra no `apparmor.txt` na mesma versão.
