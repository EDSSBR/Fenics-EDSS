# Fase 11b — elementos 2D de estado plano (CPS/CPE)

Integração em 30/12/2026, branch local `fase11b`, rebaseada sobre `dev` `f8ee43c` (F0–F11a). Pronta para validação do Luiz. Sem push e sem merge. A árvore principal continua em `dev`.

## Escopo implementado

- Elementos nativos 2D, 2 graus de liberdade por nó (ux, uy): CPS3, CPS4, CPS4R, CPS6, CPS8, CPS8R e CPE3, CPE4, CPE4R, CPE6, CPE8, CPE8R.
- Somente `*STATIC` linear.
- `*SOLID SECTION`: espessura no 2º campo; ausência da linha de dados = espessura 1, como no CCX. `OFFSET=0` aceito; `OFFSET` diferente de zero e `NODAL THICKNESS` recusados. A espessura é convertida pelo fator de comprimento.
- Material elástico isotrópico. `*BOUNDARY` nos DOFs 1–2, `*CLOAD`, `*DLOAD` P1–P4 nas arestas e GRAV, `*DENSITY`.
- Pressão positiva empurra para dentro (tração = −p × normal externa), conferido com o CCX: `planestress` usa `P2,-100` e resulta sxx = +100.
- Saídas: `{base}_plane2d.vtu` (U, RF, S, E, von Mises), `{base}_nodal.csv` (node_id, ux, uy, uz) e `{base}_elements.csv`. Em CPE, S33 = ν·(S11+S22); em CPS, S33 = 0.
- Coordenadas omitidas em `*NODE` lidas como zero, como no CCX (planestress, planestress2, planestress3).
- `*NODE FILE, OUTPUT=3D` e o campo `NOE` aceitos somente em modelos puramente planos, por serem só de saída.

## Formulação

O CCX 2.23 expande o elemento 2D para um sólido 3D de uma camada (`gen3delem.f`): CPS3/CPE3 → C3D6, CPS4/CPE4 → C3D8, CPS4R/CPE4R → C3D8R, CPS6/CPE6 → C3D15, CPS8/CPE8 → C3D20, CPS8R/CPE8R → C3D20R. Aqui a formulação é 2D nativa:

- Tensão plana: D = E/(1−ν²) [[1, ν, 0], [ν, 1, 0], [0, 0, (1−ν)/2]].
- Deformação plana: λ = Eν/((1+ν)(1−2ν)), μ = E/(2(1+ν)).
- Quadratura: T3 1 ponto, T6 3 pontos, Q4 2×2, Q4R 1 ponto, Q8 3×3, Q8R 2×2.

CPS4R/CPE4R: o Q4 de 1 ponto sem estabilização diferia do CCX em cerca de 20% (CPS) e 180–197% (CPE). Foi reproduzida a expansão do CCX: hexaedro C3D8R de deformação média com hourglass de Flanagan–Belytschko (`shape8hr.f`, `hgstiffness.f`; ahr = elas(1)·a, a = 0,005·Σshp²·vol) e os MPCs de plano de `gen3dfrom2d.f`. Em tensão plana os 4 DOFs de espessura são condensados; em deformação plana uz = 0 nas duas faces. Massa e cargas do Q4R vêm do elemento nativo de 1 ponto; o hourglass não altera tração uniforme. Na F11c, elas(1) foi corrigido para E (antes usava λ+2μ); ver o fim deste memorial.

Critério D9: precisão de impressão quando a formulação coincide com o CCX; até 5% contra o CCX expandido quando difere. O classificador usa 5% para CPS/CPE, como já fazia para cascas e vigas nativas.

## Validação

Decks oficiais (classificação cls3, só os 16 decks CPS/CPE):

| Deck | Elemento | Referência | Erro relativo de U | Classe |
|---|---|---|---|---|
| planestrain | CPE4 | .dat.ref | 7,69e-8 | APROVADO |
| planestrain2 | CPE8 | .dat.ref | 9,05e-8 | APROVADO |
| planestress | CPS8R | .dat.ref | 8,75e-8 | APROVADO |
| planestress2 | CPS8R | CCX .frd (o .dat.ref só tem S) | 8,46e-6 | APROVADO |
| planestress3 | CPS4 | .dat.ref | 2,344% | APROVADO (D9 ≤ 5%) |

planestress3: Fenics nó 5 (0,05412659; 0,01724138) contra CCX (0,05288692; 0,01639336). Uma camada C3D8 equivalente sem os MPCs de plano, rodada no CCX, reproduz o resultado do próprio CCX: nó 5 (0,05288692; 0,01639336). A expansão acopla a deformação de espessura entre elementos vizinhos. O CPS4 nativo é igual a um C3D8 condensado (1e-6).

Conforme a verificação do Luiz, com o refino da malha:
- a diferença do planestress3 cai de 2,71% para 0,056%;
- a diferença do gravity CPS3 cai de 1,93% para 0,16%;
- os demais casos ficam abaixo de 0,02%;
- o ux da ponta fica entre 0,1% e 0,2% de ρgL²/2E.

Analítico: planestress, tração uniforme, ux = 4,761905e-4 em x = 1 e sxx = 100 (E = 210000). planestrain, syy = 100, uy = 4,333333e-4. No VTU de planestrain, S = (−2,4e-15; 100; 30; …), ou seja S33 = 0,3·(S11+S22).

Decks sintéticos (retângulo 10×4, espessura 0,5, E = 210000, ν = 0,3), erro relativo máximo de U contra o CCX 2.23 no mesmo deck:

| Elemento | Tração (CLOAD) | Pressão | Gravidade |
|---|---|---|---|
| CPS3 | 9e-6 % | 9e-6 % | 1,883 % |
| CPS4 | 9e-6 % | 9e-6 % | 0,314 % |
| CPS4R | ~1e-5 % | ~1e-5 % | 0,451 % |
| CPS6 | 5e-6 % | 1e-5 % | 0,0165 % |
| CPE3 | 7,7e-6 % | 7,7e-6 % | 2,7e-5 % |
| CPE4 | 7,7e-6 % | 7,7e-6 % | 1,3e-5 % |
| CPE4R | 7,7e-6 % | 7,7e-6 % | 0,552 % |
| CPE6 | 3,8e-6 % | 7,7e-6 % | 2,9e-5 % |

### Malha Q8/Q8R corrigida

O gerador de CPS8, CPS8R, CPE8 e CPE8R criava os nós centrais da grade (11, 13, 15, 17, 29, 31, 33, 35), não usados pelos elementos de serendipidade, tornando o sistema singular. Agora `tests/plane2d_synth.py` grava somente os nós usados: 8 elementos e 37 nós na malha 4 × 2. Também foi corrigida a integração de Simpson da tração por CLOAD: o coeficiente era o dobro do correto; a carga total agora é 100 × 0,5 × 4 = 200.

Erro relativo máximo de U nos 37 nós, pela CLI:

| Elemento | Tração: analítico | Tração: CCX | Pressão: analítico | Pressão: CCX | Gravidade: CCX |
|---|---:|---:|---:|---:|---:|
| CPS8 | 7,25e-13 | 1e-07 | 1,77e-14 | 1e-07 | — | 0,000112 |
| CPS8R | 7,49e-13 | 1e-07 | 5,46e-15 | 1e-07 | — | 0,000106 |
| CPE8 | 7,13e-13 | 7,69e-08 | 3,33e-15 | 7,69e-08 | — | 2,92e-07 |
| CPE8R | 7,44e-13 | 7,69e-08 | 1,28e-14 | 7,69e-08 | — | 2,5e-07 |

As referências do CCX 2.23 estão em `tests/fixtures/f11b/q8/`. Na tração e na pressão, a solução analítica é a de tração uniforme (CPS e CPE). Em gravidade, a maior diferença contra o CCX é 0,0112%, dentro dos 5% da D9 para formulações diferentes.

## Coordenadas omitidas em `*NODE`

A F11a recusava coordenadas omitidas até implementar a leitura correta. A F11b passou a lê-las como zero, como o CCX. Um nó sem identificador continua recusado com exit 2. O teste da F11a foi atualizado para verificar esses dois comportamentos.

## Classificação completa após o rebase

| Conjunto | Total | APROVADO | RECUSADO | FALHA | ACEITO SILENCIOSO |
|---|---:|---:|---:|---:|---:|
| Exemplos 0011–0087 | 77 | 15 | 62 | 0 | 0 |
| Pacote oficial, base F11a (`f8ee43c`) | 638 | 73 | 565 | 0 | 0 |
| Pacote oficial, F11b | 638 | 79 | 559 | 0 | 0 |

Nenhum deck aprovado anteriormente regrediu. Seis decks passaram de RECUSADO para APROVADO: `planestrain`, `planestrain2`, `planestress`, `planestress2`, `planestress3` e `beam10p` (C3D10, por causa da leitura de coordenadas omitidas; erro 5,67e-8). Dos 79 aprovados do pacote, 67 foram comparados com o `.dat.ref`; nos exemplos, 14 de 15. `rot1` e `rot2` continuam comparados com Euler-Bernoulli. Tabelas completas: `docs/historico/Fases/FASE_11b_suite_oficial.csv` e `docs/historico/Fases/FASE_11b_exemplos.csv`.

## Classificação dos 16 decks CPS/CPE

APROVADO 5, RECUSADO 11, FALHA 0, ACEITO SILENCIOSO 0.

| Deck | Classe | Motivo |
|---|---|---|
| planestrain, planestrain2, planestress, planestress2, planestress3 | APROVADO | ver tabela acima |
| axiplane | RECUSADO | CAX8 (F11c) |
| bolt | RECUSADO | CAX8R, contato, NLGEOM |
| dam | RECUSADO | térmico (*HEAT TRANSFER, condutividade ORTHO) |
| oneel | RECUSADO | *EQUATION |
| oneeltruss | RECUSADO | CPE8 + T2D2; OUTPUT de *NODE FILE |
| planestress4 | RECUSADO | NODAL THICKNESS |
| plate | RECUSADO | contato superfície-superfície, NLGEOM, temperatura |
| pret5, pret6 | RECUSADO | *PRE-TENSION SECTION |
| scheibe | RECUSADO | *SOLIDSECTION / *RIGIDBODY não reconhecidos, NLGEOM |
| spring4 | RECUSADO | *SPRING, *FREQUENCY, BOUNDARY DOF 3 |

Os mesmos 16 decks mantiveram essas classes na reclassificação do pacote oficial inteiro.

## Testes

`tests/test_phase11b_plane2d.py`, pela CLI: 40 passaram, incluindo 12 casos da malha Q8/Q8R. Cobre os quatro decks oficiais com .dat.ref, S33 de CPE, tração uniaxial analítica (CLOAD e pressão) em CPS4, CPS4R, CPS8, CPS8R, CPE4, CPE4R, CPE8 e CPE8R, coordenada omitida, e recusas D1 (CAX, NLGEOM, FREQUENCY, DOF 3, contato, mistura plano+sólido) com exit 2, solver_run falso e sem VTU.

Regressão 0001–0008 contra `/home/valdir/mike-tmp/mdf24/reg`: os 8 exemplos saíram com exit 0 e arquivos VTU/VTK/CSV idênticos byte a byte.

Suíte completa: **486 passed**, com o worktree montado em `/app` e `--basetemp=/home/valdir/mike-tmp/f11b-work/pytest-tmp`.

Rodas (`--profile fc --units mm-N-MPa-t-s --solver cg-gamg --rtol 1e-10`): ALWHEEL-STATIC-02 = **1.5246356158785555**; DEMO-RODAGEN-STATIC-02 = **0.35310747627628364**. Ambas exatamente iguais às referências.

## Fora do escopo, recusado com exit 2 (D1)

CAX (F11c); `*FREQUENCY` e `*BUCKLE` 2D; NLGEOM; contato e TIE; térmico, temperatura e expansão; `*EQUATION`, `*MPC`, `*RIGID BODY`, molas; material não isotrópico e hiperelástico; mistura de tipos; OFFSET ≠ 0 e NODAL THICKNESS; DSLOAD e cargas de face fora de P1–P4; DOF fora de 1–2; z não nulo; pré-tensão.

## Backlog

- `*FREQUENCY` e `*BUCKLE` 2D, se forem pedidos; material ortotrópico 2D.

## Correção posterior do hourglass 4R (Fase 11c)

Na Fase 11c, o coeficiente de hourglass comum a CPS4R, CPE4R e CAX4R (src/fc_plane2d.py) foi corrigido de λ+2μ para E, conforme hgstiffness.f do CCX 2.23. As tabelas acima registram a validação original da F11b.

Na viga em balanço 10×2, a diferença da flecha em relação ao CCX caiu de 21,22% (−0,3922007 contra −0,4978702 mm) para 0,080% (−0,4982675 mm) em CPS4R, e de 20,94% para menos de 0,001% em CPE4R. A flexão em CPS4R tem teste permanente em tests/test_phase11c_cax.py. Na reclassificação do pacote oficial, nenhum deck aprovado regrediu; o pacote não contém decks CPS4R/CPE4R. CAX estático linear foi implementado na F11c. Detalhes em docs/historico/Fases/FASE_11c_CAX.md.
