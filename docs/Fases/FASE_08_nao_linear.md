# Fase 8 — Não Linear (NLGEOM Estático e `*PLASTIC` Isotrópico J2)

**Branch:** `fase8` (base original `9aa0a1f`, F4.1; rebase sobre `dev` `6fc71e3`, com F0–F7 e F4.1)  
**Data:** 30/12/2026  
**Referência numérica:** CalculiX 2.23 (`ubuntu-calculix:condaforge-2.23`)  
**Status:** Concluída e aprovada pelo Luiz em 30/12/2026.

---

## 1. Escopo implementado

### Parte 1 — NLGEOM estático (`src/fc_nonlinear.py`, commit `c9706b9`)
- Formulação Lagrangiana total (St. Venant–Kirchhoff para `*ELASTIC` e Neo-Hooke para `*HYPERELASTIC, NEO HOOKE`) em todos os 6 sólidos 3D (`C3D4`, `C3D6`, `C3D8`, `C3D10`, `C3D20`, `C3D20R`).
- Controle incremental do `*STATIC`:
  - `*STATIC, DIRECT` (incrementos fixos);
  - Incrementos automáticos com *cutback* (`0.25`) em falha de convergência e crescimento (`1.5`) após dois incrementos consecutivos fáceis (`<= 4` iterações de Newton);
  - Limite `*STEP, INC=N` (falha explícita ao atingir o limite ou `dt < dtmin`).
- `*AMPLITUDE` (`TIME=STEP TIME` e `TIME=TOTAL TIME`, `SHIFTX`, `SHIFTY`) em `*CLOAD` e `*BOUNDARY` sob `NLGEOM=YES`.
- `*TRANSFORM` e `*ORIENTATION` (saída local F4.1) sob `NLGEOM=YES`.
- O exemplo oficial `0029 - TRANSFORM_beamptrans/beamptrans.inp` (original, sem modificação) agora executa com sucesso.

### Parte 2 — `*PLASTIC` isotrópico J2 em pequenas deformações (`src/fc_plastic.py`, commit `232b4de`)
- Retorno radial J2 (von Mises) em pequenas deformações com **tangente algorítmica consistente** (Simo & Taylor; verificada por diferenças finitas em `9,5e-12` relativo, e jacobiano montado verificado contra resíduo em `2,7e-11` a `3,8e-11`).
- Encruamento isotrópico linear por partes (tabela tensão de escoamento × deformação plástica equivalente do `*PLASTIC`), com resolução fechada exata segmento a segmento e platô perfeitamente plástico após o último ponto (idêntico ao CalculiX 2.23).
- Estado nos pontos de integração (`eps_p` e `PEEQ`) mantido via `basix.ufl.quadrature_element` na regra de quadratura do CalculiX para cada elemento (`C3D4`, `C3D6`, `C3D8`, `C3D10`, `C3D20`, `C3D20R`).
- Preditor elástico no início de cada incremento para acompanhar deslocamentos prescritos suavemente em elementos quadráticos (`C3D10`, `C3D20`), garantindo convergência quadrática em 0–3 iterações.
- Suporte a múltiplos materiais (elásticos e elastoplásticos no mesmo modelo), múltiplos passos (carga, descarga e ciclos preservando `u`, `eps_p` e `PEEQ`), `*STATIC, DIRECT` e automático, `*STEP, INC=N`, `*AMPLITUDE`, `*TRANSFORM`, `*ORIENTATION` (F4.1) e cargas `*CLOAD`/`*DLOAD`/`*DSLOAD`.
- Saída de `PEEQ` (campo escalar DG0, média nos pontos de integração) no VTK de células (`_fields.pvd`), no histórico por incremento e no `run_manifest.json` (`honored_fields`, `peeq_max`, `yielded_integration_points`).

---

## 2. Recusas explícitas (D1 — exit 2 antes do solve)

Todas citam linha, carta e parâmetro:
- `*PLASTIC, HARDENING=...` diferente de `ISOTROPIC` (`KINEMATIC`, `COMBINED`, ou desconhecido).
- `*PLASTIC` com dependência de temperatura (3ª coluna na tabela ou deformação plástica não crescente indicando múltiplas curvas).
- `*PLASTIC` com tabela vazia, deformação plástica inicial `!= 0.0`, tensão de escoamento inicial `<= 0.0` ou amolecimento (tensão decrescente).
- `*PLASTIC` sem `*ELASTIC`, com `*ELASTIC` não isotrópico (`ORTHO`, `ENGINEERING CONSTANTS`, `ANISO`), ou combinado com `*HYPERELASTIC`.
- `*PLASTIC` combinado com `NLGEOM=YES`.
- Vínculos F2 (`*EQUATION`, `*MPC`, `*RIGID BODY`, `*SPRING`) combinados com `*PLASTIC` ou `NLGEOM`.
- Cargas seguidoras (`*DLOAD` pressão/corpo e `*DSLOAD`) combinadas com `NLGEOM=YES`.
- `*BOUNDARY` parcial em nó com `*TRANSFORM` sob `NLGEOM=YES`.
- Perfil `--profile fc`: continua bloqueando `*PLASTIC` e `NLGEOM`.
- Carga térmica com NLGEOM ou *PLASTIC não implementada (*TEMPERATURE com *EXPANSION, ou *ELASTIC dependente de temperatura); usar estática linear.
- *PLASTIC em passos *FREQUENCY, *BUCKLE, *DYNAMIC, *MODAL DYNAMIC e *STEADY STATE DYNAMICS.

---

## 3. Validação contra o CalculiX 2.23

Critério D9: erro relativo `<= 1%` com mesma malha e formulação (alvo interno: precisão de impressão do CCX).

### Parte 1 (NLGEOM)
| Caso | Grandeza | Erro relativo máx. vs CCX 2.23 |
|---|---|---|
| `0029` original (`beamptrans.inp`, `*TRANSFORM` + `*AMPLITUDE` + `NLGEOM`) | `U` nodal | `3,9e-7` |
| Viga em balanço com grande rotação (`NLGEOM`, `DIRECT` / automático) | `U` nodal | `2,9e-6` |

### Parte 2 (`*PLASTIC`, material `E=210000 MPa`, `nu=0,3`, curva `(250, 0)`, `(300, 0,01)`, `(320, 0,03)`)
Comparação incremento a incremento em `*STATIC, DIRECT` (tração + descarga: 2 passos, 6 incrementos; cisalhamento cíclico `+u_x -> -u_x -> 0`: 3 passos, 10 incrementos):

| Caso | Elemento | Passos / Incr. | Erro rel. máx. `U` | Erro rel. máx. `RF` | Erro rel. máx. `S` | Erro rel. máx. `PEEQ` |
|---|---|---:|---:|---:|---:|---:|
| Tração + descarga | `C3D8` | 2 / 6 | `1,47e-7` | `5,85e-8` | `5,85e-8` | `1,75e-7` |
| Tração + descarga | `C3D10` | 2 / 6 | `1,85e-7` | `5,85e-8` | `5,85e-8` | `1,75e-7` |
| Tração + descarga | `C3D20` | 2 / 6 | `1,85e-7` | `5,85e-8` | `5,85e-8` | `1,75e-7` |
| Cisalhamento cíclico | `C3D8` | 3 / 10 | `0,00e+0` | `3,04e-7` | `3,04e-7` | `1,35e-7` |
| Cisalhamento cíclico | `C3D10` | 3 / 10 | `0,00e+0` | `3,35e-7` | `3,25e-8` | `2,75e-7` |
| Cisalhamento cíclico | `C3D20` | 3 / 10 | `0,00e+0` | `3,25e-8` | `2,99e-7` | `1,01e-6` |

Todos os 6 casos bateram com o CCX 2.23 na precisão de impressão do `.dat` (ordem `10^-8` a `10^-6`), com convergência de Newton em 0 a 3 iterações por incremento.

### Validação independente do Luiz (30/12/2026)
Fase 8 aprovada pelo Luiz no commit original `c0666c7`, sem itens bloqueantes. Comparação com o CCX 2.23:
- **NLGEOM:** rotação de 46° em `C3D8` e de 71° em `C3D20R`; erro de `uz` final de 2,8e-6 e 7,3e-6, respectivamente. A diferença vem da tolerância padrão do CCX; com `*CONTROLS` apertado, cai para 1e-7.
- **Cauchy local com `*ORIENTATION`:** erro de 2,9e-6.
- **Plasticidade em 4 passos** (C3D8 e C3D10; tração, descarga, compressão e recarga até o platô): erro de `PEEQ` ≤ 5,7e-8.
- **Flexão plástica multiaxial:** `PEEQ` máximo de 0,011532 nos dois solvers.
- Material Saint Venant–Kirchhoff confirmado; recusas e regressão 0001–0008 OK.

### Integração após o rebase
- Preservados o roteamento de `*STATIC` linear, `NLGEOM` e `*PLASTIC`, os passos `*FREQUENCY`, `*BUCKLE`, dinâmicos e térmicos, `*AMPLITUDE`, `*INITIAL CONDITIONS` de temperatura, deslocamento e velocidade, e a sanitização dos nomes de saída.
- O teste de `tests/fixtures/t2_patch_tracao.inp` passou a comparar as forças de `*CLOAD` pela precisão de impressão do gerador (`.15e`, 16 algarismos significativos), aceitando até 2 unidades na última casa decimal. A geração é idêntica ao arquivo na Nitro, mas diferia em 1 a 2 unidades no box do Luiz. Todo o restante do deck continua exigindo igualdade exata.

- Verificação após o rebase no Docker edss/fenicsx:dev: suíte completa com **348 testes aprovados**.
- Regressão 0001–0008 e rodas comparadas às saídas do dev 6fc71e3: todos os arquivos VTK e de reações idênticos byte a byte. No manifesto do 0003, a única diferença é a inclusão dos novos campos informativos dos incrementos NLGEOM; os campos anteriores são iguais.
- Rodas (--profile fc --units mm-N-MPa-t-s --solver cg-gamg --rtol 1e-10): ALWHEEL 1.5246356158785555 e RODAGEN 0.35310747627628364, iguais às referências.

---

## 4. Pendências e backlog (fora do escopo desta entrega)
- PE e PEEQ por ponto de integração, como o *EL PRINT do CCX (hoje sai só a média em célula DG0).
- Saída VTK com os incrementos internos.
- Aceitar *CONTROLS em vez de recusar.
- Encruamento cinemático e combinado (`HARDENING=KINEMATIC|COMBINED`), `*CYCLIC HARDENING`.
- `*PLASTIC` com `NLGEOM=YES` (plasticidade em grandes deformações, `F = F_e F_p`).
- `*PLASTIC` dependente de temperatura e `*ELASTIC` anisotrópico com plasticidade.
- Pressão seguidora (`*DLOAD`/`*DSLOAD`) com `NLGEOM=YES`.
- Outros modelos hiperelásticos (`OGDEN`, `MOONEY-RIVLIN`, `HYPERFOAM`), `*CREEP`, `*RATE DEPENDENT`, `*DEFORMATION PLASTICITY`, `*MOHR COULOMB`, `*CONTROLS`, `*TIME POINTS`.
