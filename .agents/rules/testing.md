---
paths:
  - "**/tests/**"
  - "shared/testing/**"
---

# Regras dos testes

O detalhe, os comandos de cada app e o que só falha no Windows: a skill `testing`.

1. `python3 tools/test.py <app> [unit|visual] [filtro …]`, só do que mudou, mostrando só o fim: `2>&1 | tail -n 60`.
2. Num trabalho de vários passos, os testes rodam uma vez, no fim. Nunca duas baterias ao mesmo tempo.
3. Erro corrigido vem com o teste que falhava antes. Cobertura mínima de 95%.
4. Só a casa inventada (Ana, Beto). Nada de internet, de relógio de verdade nem de versão escrita no teste.
5. Nunca mude o esperado só para passar. Tela nova entra na régua; janela nova, no pé.
6. O teste do que é de `shared/` mora em `shared/testing`: a cópia dentro do app não se edita.
