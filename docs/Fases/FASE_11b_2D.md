# Fase 11b — elementos 2D de estado plano (CPS/CPE)

Ponto salvo em 30/12/2026, branch local `fase11b`, base `fase11` `fcf236b` (dev `1cbf031`, F0–F10 e F11a). Sem push e sem merge. A árvore principal continua em `dev`.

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

CPS4R/CPE4R: o Q4 de 1 ponto sem estabilização diferia do CCX em cerca de 20% (CPS) e 180–197% (CPE). Foi reproduzida a expansão do CCX: hexaedro C3D8R de deformação média com hourglass de Flanagan–Belytschko (`shape8hr.f`, `hgstiffness.f`; ahr = elas(1)·a, a = 0,005·Σshp²·vol) e os MPCs de plano de `gen3dfrom2d.f`. Em tensão plana os 4 DOFs de espessura são condensados; em deformação plana uz = 0 nas duas faces. Massa e cargas do Q4R vêm do elemento nativo de 1 ponto; o hourglass não altera tração uniforme.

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

planestress3: Fenics nó 5 (0,05412659; 0,01724138) contra CCX (0,05288692; 0,01639336). Uma camada C3D8 equivalente sem os MPCs de plano, rodada no CCX, reproduz o resultado CPS4 do Fenics. A diferença é da expansão do CCX, não de erro de montagem, e fica dentro de 5%.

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

CPS8, CPS8R, CPE8 e CPE8R sintéticos: o gerador criou nós centrais de serendipidade não usados (11, 13, 15, 17, 29, 31, 33, 35) e o sistema fica singular (exit 2, mensagem explícita). Defeito do gerador, não do solver: os decks oficiais CPS8R (planestress) e CPE8 (planestrain2) foram aprovados, e o teste da fase cobre Q8/Q8R de um elemento contra a solução analítica.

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

Esta classificação é a dos 16 decks, feita antes do encerramento. O pacote oficial inteiro não foi reclassificado neste ponto salvo.

## Testes

`tests/test_phase11b_plane2d.py`, pela CLI: 28 passaram. Cobre os quatro decks oficiais com .dat.ref, S33 de CPE, tração uniaxial analítica (CLOAD e pressão) em CPS4, CPS4R, CPS8, CPS8R, CPE4, CPE4R, CPE8 e CPE8R, coordenada omitida, e recusas D1 (CAX, NLGEOM, FREQUENCY, DOF 3, contato, mistura plano+sólido) com exit 2, solver_run falso e sem VTU.

Regressão 0001–0008 contra `/home/valdir/mike-tmp/mdf24/reg`: os 8 exemplos saíram com exit 0 e arquivos VTU/VTK/CSV idênticos byte a byte.

Rodas (ALWHEEL-STATIC-02, DEMO-RODAGEN-STATIC-02) e suíte completa de testes não foram executadas neste ponto salvo.

## Fora do escopo, recusado com exit 2 (D1)

CAX (F11c); `*FREQUENCY` e `*BUCKLE` 2D; NLGEOM; contato e TIE; térmico, temperatura e expansão; `*EQUATION`, `*MPC`, `*RIGID BODY`, molas; material não isotrópico e hiperelástico; mistura de tipos; OFFSET ≠ 0 e NODAL THICKNESS; DSLOAD e cargas de face fora de P1–P4; DOF fora de 1–2; z não nulo; pré-tensão.

## Falta

- Reclassificar o pacote oficial inteiro e confirmar que nenhum deck antes aprovado regrediu.
- Rodas ALWHEEL-STATIC-02 e DEMO-RODAGEN-STATIC-02 e a suíte completa de testes.
- Corrigir o gerador sintético de Q8/Q8R (nós centrais não usados) e comparar esses tipos com o CCX em gravidade.
- `*FREQUENCY` e `*BUCKLE` 2D, se forem pedidos; material ortotrópico 2D.
