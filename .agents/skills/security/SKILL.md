---
name: security
description: Use antes de criar ou mudar num app CorrerIA uma rota, um importar, um leitor de arquivo, um download, uma integração com chave ou senha, um login, o apparmor.txt, o Dockerfile, o compose.yml ou uma ação do GitHub; e quando pedirem uma revisão de segurança. Diz como tratar o que vem de fora (arquivo, PDF, ZIP, link, foto, e-mail, outro app), quem pode o quê, as chaves e os limites.
---

# Segurança

Os apps abrem na internet pelo site do CorrerIA, e um arquivo de fora chega por qualquer pessoa da casa. A regra: **desconfie
do que entra, limite o que gasta, e quem decide é o servidor.**

## Antes de criar uma rota

1. **Quem é a pessoa** vem do cabeçalho que o Home Assistant ou o site põem (`X-Remote-User-Id`), nunca do corpo do pedido.
2. **Quem abre o app** é conferido a cada pedido (`shared/python/access_control.py`, `shared/node/access.js`). Uma rota nova da tela passa por essa porta, sem
   exceção: o nome da função em cada app está no `AGENTS.md` dele.
3. **Quem pode**: importar, restaurar, apagar tudo, baixar o banco e gravar, trocar ou apagar uma chave são só de quem
   administra (`shared/python/admin_only.py`, `shared/node/admin-only.js`). Ação nova desse tamanho entra na lista do app (o `ADMIN_ONLY` ou o
   `admins_only` nos apps em Python, o `ADMINS_ONLY` nos em Node). Esconder o botão não basta.
4. **O que é de uma pessoa só** (bloco privado, lançamento privado) não sai em lista, busca, ferramenta, relatório nem
   exportação de outra: procure como o app já filtra e use a mesma função.
5. **GET não muda nada.** O que muda é POST, PUT ou DELETE.
6. **O erro** diz o que fazer; o texto do programa, o caminho e a chave não vão para a tela nem para o registro.

## O que vem de fora

| O que | A regra |
|---|---|
| Corpo do pedido | tem tamanho máximo (`MAX_BODY`), conferido antes de ler |
| ZIP, gzip, planilha, PDF | limite do que **abre**, não só do que chega: um arquivo de poucos KB cresce mil vezes. PDF: também objetos e tempo (`locked_pdf.py` do GerencIA) |
| Nome de arquivo | nunca vira caminho: o app dá o nome ou confere com uma expressão fechada |
| Endereço escrito por alguém | só pela função que barra a rede de casa e confere cada redirecionamento: `internet.open_` e `internet.opener` (`shared/python/internet.py`), `integrations/web-page.js` (MemorIA) e a de cada app (procure `is_global`) |
| Texto na tela | sempre escapado (`esc()`; no Lit, `html`), também no relatório e no PDF. `innerHTML` e `unsafeHTML` nunca com texto de gente |
| SQL | os valores entram por `?`; nome de tabela só da lista do app |
| Expressão regular em texto grande | sem repetição dentro de repetição: teste com 1 MB |
| Texto que vai para a IA | depois da guarda (`MATERIAL_ONLY`); a mudança que a IA pede só vale com o **Sim** guardado no servidor |

## Chaves e senhas

- Só em `/data`, com permissão 600, fora do banco, do Exportar, do Backup e das Versões. Na tela, só o fim (`••••1234`).
- A exceção é o Exportar do CorrerIA, por decisão do projeto: `apps/correria/docs/rules/ui.md`.
- Compare com `hmac.compare_digest` ou `timingSafeEqual`. Gere com `secrets` ou `crypto.randomBytes`.
- Nunca num teste, exemplo, captura, commit ou registro. No GitHub, só em *secrets*.
- **Para onde uma chave pode ir** está numa lista só, `shared/keys/key-domains.json`, no código e nunca numa tabela viva. Todo pedido a um serviço de fora com chave, senha ou
  login passa por ela antes de sair, também no redirecionamento: `key_domains.open_with_key` ou `to` no Python, `fetchWithKey` ou `to` no Node. Serviço novo: uma linha na
  lista, com o domínio mais exato que der. O `checkAddresses` do módulo lê os domínios de `addresses(…)`, sem repetir nenhum.
- Fora da lista, só a casa, o endereço que a própria pessoa escreveu e o link que ela só abre. O `tools/key_exits.py` reprova o resto; uma exceção entra no `EXEMPT` dele, com o motivo.

## Contêiner e GitHub

- **A proteção do app** (`apps/<app>/apparmor.txt`): o Home Assistant só deixa o app abrir as pastas e rodar os programas que estão
  nesse arquivo. Pasta nova, arquivo de outro app na pasta share, programa novo ou conexão de outro tipo entra nele na mesma
  versão. Um arquivo errado impede o app de abrir: a publicação liga a imagem com ele e reprova o que ele barrar. No seu
  computador, sem o Home Assistant, nada é barrado: o teste local não vê isso.
- No `site/compose.yml`: `cap_drop: ALL` e só o que faltar, versões presas (nunca `latest` nos de terceiros).
- Ação do GitHub: `permissions` no mínimo, ação de terceiros presa numa versão, nada de `pull_request_target`.

## Provar

- Um teste para o caso ruim: o arquivo que cresce, a pessoa comum numa rota de quem administra, o endereço `127.0.0.1`,
  o nome `<img onerror=…>`. Ele falha antes do conserto e passa depois.
- Nada contra a casa de verdade: só dados inventados, neste computador.
- Achou uma falha? Diga a gravidade, quem conseguiria usar e o conserto. O que é grave, conserte na hora.

O que se guarda e onde: a skill `data`. Ao terminar: `testing` e `release`.
