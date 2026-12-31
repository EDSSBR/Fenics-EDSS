# 00 — Documentação do Fenics-EDSS

Mapa da documentação, na ordem de leitura. Revisão de 31/12/2026: planos, memoriais de fase e documentos obsoletos foram movidos para [historico/](historico/). Em `docs/` ficou só o necessário para entender, manter e melhorar o solver.

## Ordem de leitura

| Ordem | Documento | O que é | Quando ler |
|---|---|---|---|
| 00 | [00_README.md](00_README.md) | este mapa | primeiro |
| 01 | [01_ARQUITETURA.md](01_ARQUITETURA.md) | arquitetura e o porquê dela, fluxo de dados, código EDSS vs terceiros, maturidade (elementos, materiais, análises, BCs e cargas, gaps e riscos, testes), commits por fase, plataformas Nitro/Avell e licenças | para entender o solver e antes de alterá-lo |
| 02 | [02_INSTALACAO.md](02_INSTALACAO.md) | instalação em qualquer máquina: pré-requisitos, imagens Docker, clone, montagem em `/app`, CLI, validação e integração com a FemEDSS-app | para instalar, reinstalar ou implantar |
| 03 | [03_CONTRATO_INTEGRACAO_FEMEDSS.md](03_CONTRATO_INTEGRACAO_FEMEDSS.md) | contrato entre o solver e a FemEDSS-app: comando por job, diretórios de entrada e saída, arquivos gerados | ao mexer na integração com a app |
| 04 | [04_MATRIZ_COBERTURA_CARTAS_CCX.md](04_MATRIZ_COBERTURA_CARTAS_CCX.md) | as 143 cartas do CalculiX 2.23, com situação (suportada, parcial, recusada), fase e exemplo | para saber se uma carta é aceita e com que limites |
| 05 | [05_CATALOGO_EXEMPLOS_CARTAS.md](05_CATALOGO_EXEMPLOS_CARTAS.md) e [05_CATALOGO_EXEMPLOS_CARTAS.csv](05_CATALOGO_EXEMPLOS_CARTAS.csv) | catálogo dos exemplos por carta, tolerâncias de aceite (D9) e localização dos arquivos grandes | para achar o exemplo de uma carta; o CSV é lido por `tools/classify_ccx_suite.py` |
| 06 | [06_PERFIL_FC.md](06_PERFIL_FC.md) | perfil FC (`--profile fc`): whitelist, campos, solvers e histórico dos lotes de novembro | ao usar ou manter o perfil FC |
| 07 | [07_TESTES.md](07_TESTES.md) | anexo com os 517 testes, por categoria e por arquivo | ao rodar ou ampliar os testes |

## Licenças (na raiz do repositório)

| Documento | O que é | Quando ler |
|---|---|---|
| [LICENSE](../LICENSE) | licença proprietária da EDSS para o código próprio | para saber as condições de uso |
| [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md) | componentes de terceiros, origem dos exemplos do CalculiX e checklist de distribuição | antes de entregar o solver a um cliente |
| [licenses/](../licenses/) | textos oficiais da LGPL-3.0, GPL-3.0 e GPL-2.0 e o `COPYRIGHT` do MPICH | junto com os avisos de terceiros |
| [examples/LICENSE_CALCULIX_EXAMPLES.md](../examples/LICENSE_CALCULIX_EXAMPLES.md) | aviso GPL-2.0 dos exemplos provenientes do CalculiX | ao usar ou entregar os exemplos |

## Histórico

[historico/](historico/) guarda o que é plano, registro de fase ou documento superado, sem numeração:

- `historico/Fases/`: memoriais das fases 0 a 11d e as tabelas CSV de classificação da suíte oficial e dos exemplos;
- planos e roadmap: `PLANO_AGILE_CARTAS_CCX.md`, `Plano_Agile_Fenics-EDSS.md`, `ROADMAP-FENICS-CCX.md`;
- documentos iniciais superados: `README.md` (índice antigo), `Memoria_Projeto_Fenics-EDSS.md`, `Cards_INP_V1.md`, `Integracao_FemEDSS.md`, `DOCKER_COMPOSE.md`, `templates.md`, `Information_TBD.odt`;
- perfil FC, notas de execução: `nota-execucao-FC-noite-2026-11-11.md` e `fc/`.

Os memoriais registram as decisões e validações de cada fase; consulte-os para saber por que algo foi feito de certa forma.
