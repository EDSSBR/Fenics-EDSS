# Plano Agile — cartas do CalculiX no Fenics-EDSS

**Versão:** v1.0  
**Data:** 30/12/2026  
**Status:** consenso entre Mike e Luiz; aprovado pelo Valdir em 30/12/2026  
**Linha de base do código:** `4242805` (21/11/2026)

Este plano complementa o roadmap do Luiz (`docs/historico/ROADMAP-FENICS-CCX.md`). A ordem das fases desta versão foi definida por consenso entre Mike e Luiz (D5) e aprovada pelo Valdir. O validador estrito ainda não foi implementado.

Documentos de apoio: [matriz de cobertura](../04_MATRIZ_COBERTURA_CARTAS_CCX.md), [catálogo de exemplos](../05_CATALOGO_EXEMPLOS_CARTAS.md) e [catálogo em CSV](../05_CATALOGO_EXEMPLOS_CARTAS.csv). Os exemplos `examples/0011` a `examples/0087` vêm da suíte oficial do CCX 2.23 e foram preparados pelo Luiz.

## 1. Decisões do Valdir (30/12/2026)

| Decisão | Conteúdo |
|---|---|
| **D1** | Recusar com erro explícito tudo o que o solver não entende, incluindo cartas ignoradas com registro no manifesto e parâmetros ignorados sem erro, e abrir issue para o desenvolvimento. Issue: https://github.com/EDSSBR/Fenics-EDSS/issues/3. |
| **D2** | Critérios de aceite C4/C5/C6: as tolerâncias aprovadas estão na **D9**. Não foram definidas tolerâncias separadas para tensões e principais/von Mises. |
| **D3** | CFD e eletromagnetismo ficam para um plano posterior. Se aparecerem no deck, o Fenics-EDSS não roda e mostra erro. |
| **D4** | Cascas e vigas com **formulação nativa no FEniCS**, sem expansão para sólidos. O aceite dessa fase **não pode ser** bater com o CalculiX na precisão de impressão, porque o CalculiX expande esses elementos para sólidos (por exemplo, C3D20R). Vale a tolerância da D9 para formulações diferentes, soluções analíticas e benchmarks. |
| **D5** | A ordem das fases é fechada em consenso entre Mike e Luiz. **Concluída na v1.0.** |
| **D6** | Os caminhos novos em `001_EDSS` (no lugar de `000_VALDIR`) valem para todos. |
| **D7** | Se o material não tem `*DENSITY` e a análise precisa de densidade (GRAV, CENTRIF e futuras análises com massa), usar a densidade da água, fixa em **1,0e-9 t/mm³**, com aviso explícito no log e no manifesto (`density_source: default_agua`, com o valor). Se a análise não precisa de densidade, não aplicar nem avisar. |
| **D8** | O Fenics-EDSS roda **sempre** em mm–N–t (ton)–s. Sem indicação explícita, assume mm–N–t–s, sem heurística por magnitude. Com indicação explícita de outro sistema (comentário `**` de unidades, como o bloco "About units" do FreeCAD, ou texto do `*HEADING`), converte a entrada para mm–N–t, roda e gera os resultados em mm–N–t, com aviso no log e no manifesto: "Carta recebida em <unidades detectadas>; executando em mm–N–t e resultados gerados em mm–N–t." Indicação ambígua, parcial, inconsistente ou não suportada é recusada com erro explícito. Conversão implementada: m–N–kg–s. |
| **D9** | Tolerâncias de comparação com o CCX: mesma malha, mesma formulação e BCs exatas: frequência **0,5%**, flambagem **1–2%**, deslocamento **1%**. Elementos ou formulação diferentes, e comparação com solução analítica ou benchmark: **5%**. A precisão de impressão do CCX continua como teste interno de regressão da estática linear. Se a diferença já estiver abaixo de 1%, fazer no máximo **4 tentativas** de ajuste para chegar à precisão de impressão; se não chegar, aceitar o resultado, registrar a diferença medida no relatório e no plano e seguir. |
| **D10** | Mapa de materiais na filosofia do CalculiX: `*MATERIAL` é um contêiner de cartas de propriedade, e a dependência de temperatura é por propriedade. As variantes são liberadas por fase (tabela abaixo). |

**D10 — liberação das variantes de material:**

| Quando | Variantes liberadas |
|---|---|
| Agora | Isotrópico constante: `*ELASTIC` de uma linha, `*DENSITY` de uma linha e Neo-Hooke. Tabelas de temperatura são recusadas. |
| Fase 4 | `*ELASTIC` ORTHO e ANISO, e `*ORIENTATION`. |
| Fase 6 | Tabelas de temperatura de todas as propriedades, mais `*SPECIFIC HEAT`. Concluída em dev e aprovada pelo Luiz em 30/12/2026 (ver docs/historico/Fases/FASE_06_termica.md). |
| Fase 8 | `*PLASTIC` e outros modelos hiperelásticos. |

## 2. Regras do projeto

- O CalculiX (CCX 2.23, imagem `ubuntu-calculix:condaforge-2.23`) é a referência, ressalvada a exceção da D4.
- O mesmo deck `.inp` roda no CalculiX e no Fenics-EDSS, sem fallback silencioso e sem alterar a carta por solver.
- Carta não suportada gera erro explícito.
- As restrições de recursos ficam somente no arquivo de configuração do FemEDSS-app, e não fixas no caminho do solver.
- Não inventar tolerâncias.

## 3. Diagnóstico resumido

- **Fluxo:** `src/inp_parser.py` lê o deck com a semântica de passos do CCX 2.23; `src/inp_capabilities.py` recusa cartas e elementos não implementados (código de saída 2) e aplica as restrições recebidas por `--restrictions`; `src/run_from_inp.py` executa estática linear, NLGEOM (Neo-Hooke e St. Venant–Kirchhoff) ou térmica estacionária.
- **Elementos:** C3D4, C3D8 e C3D10, um tipo por malha, com a quadratura do CalculiX.
- **Solver:** LU ou CG+GAMG, sem troca automática em caso de falha. Execução somente em série (MPI size=1).
- **Saídas:** PVD/VTU para ParaView (U, S, E, principais, von Mises, RF) e manifesto JSON. Não gera FRD nem `.dat`.
- **Ambiente:** imagem `edss/fenicsx:dev`, DOLFINx 0.11.0.post0, Basix 0.11.0, UFL 2026.1.0, PETSc 3.25.1. O Dockerfile usa `dolfinx/dolfinx:stable`, sem versão fixa.
- **Testes:** 163 testes passaram em 30/12/2026, depois da implementação de `*DENSITY`, GRAV/CENTRIF e unidades (a linha de base anterior tinha 137).
- **Branch `cursor/saida-por-job-7e5b`:** já integrada pelo PR #2 (`59fa6be`); trouxe a saída por job e a execução concorrente.
- **Casos comparados com o CCX 2.23:**
  - Exemplos 0001–0008 conferem na precisão de impressão do CalculiX.
  - DEMO-RODAGEN-STATIC-02 (3.019.484 C3D4): |U|máx 0,353107476 mm contra 0,353107603 mm no CCX; cerca de 4 min e pico de 8,56 GiB com CG+GAMG.
  - ALWHEEL-STATIC-02: |U|máx 1,52464 mm contra 1,52463 mm.
  - A comparação com o CCX segue as tolerâncias da D9.
- **Documentação:** `docs/historico/Cards_INP_V1.md`, `docs/historico/Plano_Agile_Fenics-EDSS.md`, `docs/historico/Memoria_Projeto_Fenics-EDSS.md` e `docs/01_ARQUITETURA.md` estão defasados em relação ao código atual.

## 4. Matriz de cobertura

Fonte: manual oficial do CalculiX CrunchiX 2.23, seção 7: **143 cartas, sendo 120 estruturais e 23 fora do escopo**. O detalhe por carta, com fase e exemplo, está em `docs/04_MATRIZ_COBERTURA_CARTAS_CCX.md`; os exemplos estão em `docs/05_CATALOGO_EXEMPLOS_CARTAS.md` e `docs/05_CATALOGO_EXEMPLOS_CARTAS.csv`.

A tabela e os detalhes abaixo registram o diagnóstico inicial (v0.1), anterior à implementação de `*DENSITY` e de `*DLOAD` GRAV/CENTRIF (seção 9). As duas últimas colunas recusam o deck com erro explícito.

- **Parcial:** a carta é interpretada, mas nem todos os parâmetros, dados ou variantes são suportados.
- **Ignorada com registro:** a carta é aceita e o motivo fica no manifesto. Pela D1, essas cartas passarão a ser recusadas.

| Categoria | Total | Suportada | Parcial | Ignorada com registro | Não suportada (erro explícito) | Não reconhecida (erro explícito) |
|---|---:|---:|---:|---:|---:|---:|
| Malha, conjuntos e geometria | 13 | 0 | 4 | 0 | 4 | 5 |
| Materiais | 24 | 1 | 3 | 2 | 7 | 11 |
| Seções e elementos especiais | 13 | 0 | 1 | 0 | 10 | 2 |
| Contornos, vínculos e MPC | 12 | 0 | 1 | 0 | 8 | 3 |
| Contato | 11 | 0 | 0 | 0 | 4 | 7 |
| Passos e procedimentos | 19 | 1 | 3 | 0 | 10 | 5 |
| Cargas e condições iniciais | 13 | 0 | 2 | 0 | 7 | 4 |
| Saídas | 11 | 0 | 5 | 0 | 0 | 6 |
| Controles, reinício e diversos | 10 | 0 | 0 | 2 | 2 | 6 |
| CFD, redes de fluidos, eletromagnetismo e otimização | 17 | 0 | 0 | 0 | 1 | 16 |
| **Total** | **143** | **2** | **19** | **4** | **53** | **65** |

### Detalhe por categoria

| Categoria | Cartas interpretadas hoje | Cartas ainda ausentes |
|---|---|---|
| Malha, conjuntos e geometria | `*NODE` (com `NSET`), `*ELEMENT` (com `TYPE`, `ELSET`; C3D4, C3D8, C3D10), `*NSET` e `*ELSET` (com `GENERATE` e união de conjuntos) | `*SURFACE`, `*INCLUDE`, `*NORMAL`, `*NODAL THICKNESS`, `*ORIENTATION`, `*TRANSFORM`, `*REFINE MESH`, `*USE REFINED MESH`, `*INITIAL MESH` |
| Materiais | `*MATERIAL`; `*ELASTIC` isotrópico; `*HYPERELASTIC, NEO HOOKE` (C10, D1 > 0); `*CONDUCTIVITY` isotrópica. Ignoradas com registro: `*DENSITY`, `*EXPANSION` | `*HYPERFOAM`, `*PLASTIC`, `*CREEP`, `*CYCLIC HARDENING`, `*DAMAGE INITIATION`, `*DEFORMATION PLASTICITY`, `*DEPVAR`, `*MOHR COULOMB`, `*MOHR COULOMB HARDENING`, `*RATE DEPENDENT`, `*SPECIFIC HEAT`, `*USER MATERIAL`, `*DAMPING`, `*CHANGE MATERIAL`, `*CHANGE PLASTIC`, `*CORRELATION LENGTH`, `*INITIAL STRAIN INCREASE`, `*SPECIFIC GAS CONSTANT` |
| Seções e elementos especiais | `*SOLID SECTION` (`ELSET`, `MATERIAL`) | `*SHELL SECTION`, `*BEAM SECTION`, `*MEMBRANE SECTION`, `*SPRING`, `*DASHPOT`, `*MASS`, `*GAP`, `*USER ELEMENT`, `*USER SECTION`, `*CHANGE SOLID SECTION`, `*PRE-TENSION SECTION`, `*DISTRIBUTION` |
| Contornos, vínculos e MPC | `*BOUNDARY` (nó ou NSET, graus de liberdade 1–3 e 11, `OP=NEW/MOD`) | `*EQUATION`, `*MPC`, `*RIGID BODY`, `*COUPLING`, `*DISTRIBUTING`, `*DISTRIBUTING COUPLING`, `*KINEMATIC`, `*TIE`, `*CYCLIC SYMMETRY MODEL`, `*SELECT CYCLIC SYMMETRY MODES`, `*SUBMODEL` |
| Contato | — | `*CONTACT PAIR`, `*SURFACE INTERACTION`, `*SURFACE BEHAVIOR`, `*FRICTION`, `*CLEARANCE`, `*CONTACT DAMPING`, `*GAP CONDUCTANCE`, `*GAP HEAT GENERATION`, `*CHANGE CONTACT TYPE`, `*CHANGE FRICTION`, `*CHANGE SURFACE BEHAVIOR` |
| Passos e procedimentos | `*STEP` (incluindo `NLGEOM`), `*END STEP`, `*STATIC`; `*HEAT TRANSFER` somente `STEADY STATE` | `*FREQUENCY`, `*BUCKLE`, `*DYNAMIC`, `*MODAL DYNAMIC`, `*STEADY STATE DYNAMICS`, `*COMPLEX FREQUENCY`, `*COUPLED TEMPERATURE-DISPLACEMENT`, `*UNCOUPLED TEMPERATURE-DISPLACEMENT`, `*VISCO`, `*GREEN`, `*SENSITIVITY`, `*NO ANALYSIS`, `*MATRIX ASSEMBLE`, `*CRACK PROPAGATION`, `*HCF` |
| Cargas e condições iniciais | `*CLOAD` (graus de liberdade 1–3); `*DLOAD` somente pressão P1..P6 sem NLGEOM | `*DSLOAD`, `*CFLUX`, `*DFLUX`, `*FILM`, `*RADIATE`, `*VIEWFACTOR`, `*AMPLITUDE`, `*TEMPERATURE`, `*INITIAL CONDITIONS`, `*BASE MOTION`, `*MODAL DAMPING` |
| Saídas | `*NODE FILE`, `*EL FILE`, `*NODE PRINT`, `*EL PRINT` (U, S, E, RF, principais e von Mises; NT na análise térmica), `*OUTPUT` | `*NODE OUTPUT`, `*ELEMENT OUTPUT`, `*CONTACT FILE`, `*CONTACT OUTPUT`, `*CONTACT PRINT`, `*SECTION PRINT` |
| Controles, reinício e diversos | Ignoradas com registro: `*HEADING`, `*PHYSICAL CONSTANTS` | `*CONTROLS`, `*TIME POINTS`, `*RESTART`, `*MODEL CHANGE`, `*SUBSTRUCTURE GENERATE`, `*SUBSTRUCTURE MATRIX OUTPUT`, `*RETAINED NODAL DOFS`, `*GEOMETRIC TOLERANCES` |
| CFD, redes de fluidos, eletromagnetismo e otimização | — | `*CFD`, `*FLUID CONSTANTS`, `*FLUID SECTION`, `*MASS FLOW`, `*NETWORK MPC`, `*VALUES AT INFINITY`, `*ELECTRICAL CONDUCTIVITY`, `*ELECTROMAGNETICS`, `*MAGNETIC PERMEABILITY`, `*CONSTRAINT`, `*DESIGN RESPONSE`, `*DESIGN VARIABLES`, `*FEASIBLE DIRECTION`, `*FILTER`, `*GEOMETRIC CONSTRAINT`, `*OBJECTIVE`, `*ROBUST DESIGN` |

**Elementos:** somente C3D4, C3D8 e C3D10. São recusados: C3D8R, C3D8I, C3D20, C3D20R, C3D6, C3D15, C3D10T, cascas S3/S4/S6/S8, membranas M3D, CPS/CPE/CAX, vigas B21/B31/B32, treliças T2D2/T3D2/T3D3, DCOUP3D, SPRING, DASHPOTA, MASS, GAPUNI, elementos de rede, de fluido e de usuário.

**Cartas usadas nos INPs do projeto:** as rodas DEMO-RODAGEN-STATIC-01/02 e ALWHEEL-STATIC-02 usam `*NODE`, `*ELEMENT` (C3D4), `*NSET`, `*MATERIAL`, `*ELASTIC`, `*SOLID SECTION`, `*BOUNDARY`, `*STEP`, `*STATIC`, `*CLOAD`, `*NODE FILE`, `*EL FILE`, `*NODE PRINT` e `*EL PRINT`. As duas DEMO-RODAGEN também usam `*DENSITY`. O deck original do FreeCAD (`FEMMeshGmsh.inp`) usa ainda `*ELSET`, `*EXPANSION`, `*PHYSICAL CONSTANTS`, `*OUTPUT, FREQUENCY=1` e `*STEP, INC=2000`.

## 5. Parâmetros e cartas ignorados no diagnóstico inicial

Testes com decks sintéticos pequenos derivados do exemplo 0001 mostraram os casos abaixo. Todos terminaram com sucesso e sem aviso. Lista do diagnóstico inicial; `*DENSITY` já é lido (seção 9). `*ELASTIC` dependente de temperatura ainda lê só a primeira linha e deve ser recusado pelo validador estrito da Fase 0, até a Fase 6 (D10).

| Item | Comportamento atual |
|---|---|
| `*NODE, SYSTEM=C/S` | Coordenadas cilíndricas ou esféricas são lidas como cartesianas. **Altera a geometria; é o caso mais grave.** |
| `*NODE, INPUT=` | Arquivo externo ignorado. |
| `*ELASTIC` dependente de temperatura | Só a primeira linha é lida. (`*HYPERELASTIC` com várias linhas já é recusado.) |
| `*STEP, AMPLITUDE=` | Ignorado. `AMPLITUDE` é verificado em `*CLOAD`, `*DLOAD` e `*BOUNDARY`, mas não em `*STEP`. |
| `*STEP, INC=` | Ignorado com registro no manifesto. |
| `*SOLID SECTION, ORIENTATION=` | Ignorado. |
| `*STATIC, DIRECT` / `*STATIC, SOLVER=` | Em análise linear, ignorados. |
| `FREQUENCY=` / `GLOBAL=` em `*NODE FILE` e `*EL FILE` | Ignorados no caminho genérico. |
| `*EXPANSION`, `*PHYSICAL CONSTANTS`, `*HEADING` | Ignoradas com registro no manifesto. `*HEADING` e comentários `**` também são lidos para detectar a unidade (D8). |

Outros defeitos encontrados:

- Campos de saída não suportados (por exemplo, NT em análise mecânica ou PEEQ) só são recusados **depois** do solve e da gravação dos VTU, com a mensagem "Perfil FC recusa a run", mesmo fora do perfil FC.
- Um C3D20R pode ser recusado com a mensagem de elemento "incompleto (17 nós)", em vez de "elemento não implementado".

## 6. Fases

Sprints de 2 semanas.

**Aceite comum a todas as fases:**

- O mesmo deck `.inp` roda no CCX 2.23 e no Fenics-EDSS, e os resultados são comparados pelas tolerâncias da D9 (cascas e vigas: D4).
- Testes automatizados de regressão e testes de recusa para o que continua não suportado.
- Todo item não suportado falha antes da solução, citando carta, parâmetro e linha.

| Fase | Objetivo, cartas e elementos | Status em 30/12/2026 | Aceite específico | Dependências e riscos |
|---|---|---|---|---|
| **0** | Validador estrito + `*DENSITY` (D1, D7, D10): lista de cartas, parâmetros, dados e campos de saída permitidos; recusa de todos os itens da seção 5 e de tabelas de temperatura; validação das saídas antes do solve; correção da mensagem do C3D20R; catálogo das 143 cartas; recusa de CFD e eletromagnetismo (D3). | **Concluída** (aprovado com ressalvas pelo Luiz em 30/12/2026; ressalvas corrigidas; memorial em `docs/historico/Fases/FASE_00_validador_density.md`). | Teste de recusa para cada item da seção 5 e para CFD e eletromagnetismo; suíte anterior continua passando; exemplos e rodas mantêm os resultados. | — |
| **1** | Estática completa: `*DLOAD` GRAV e CENTRIF, `*SURFACE`/`*DSLOAD`, `*AMPLITUDE`, `*INCLUDE`, `*NODE, INPUT=`, `*HEADING`. | **Concluída** (exceto `*NODE, INPUT=`, recusado por D1; aprovado com ressalvas pelo Luiz em 30/12/2026; ressalvas corrigidas; memorial em `docs/historico/Fases/FASE_01_estatica_completa.md`). | Casos com peso próprio e força centrífuga (`achtelg`, `achtelc`, `beamd3`, adaptados aos elementos disponíveis); equilíbrio das reações. | Fase 0. |
| **2** | Vínculos lineares: `*EQUATION`, `*MPC`, `*RIGID BODY`, molas; `*TIE`, `*COUPLING`, `*KINEMATIC` e `*DISTRIBUTING` depois de `*SURFACE`. | **Parcial avançada** (`*EQUATION`, `*SPRING` SPRINGA/1/2, `*RIGID BODY` linear e recusa D1 de `*MPC` não lineares prontos em patch; `*TIE`/`*COUPLING`/`*KINEMATIC`/`*DISTRIBUTING` pendentes; memorial em `docs/historico/Fases/FASE_02_vinculos_lineares.md`). | `achtel2`, `beamequset`, `beamptied1`, `beamrb`. | Fase 1 (`*SURFACE` para TIE, COUPLING, KINEMATIC e DISTRIBUTING). Risco: reações em graus de liberdade dependentes. |
| **3** | Sólidos 3D: C3D20, C3D20R, C3D8R, C3D8I, C3D6, C3D15 e malhas mistas. | **Parcial** em dev (C3D20, C3D20R e C3D6 implementados; C3D15, C3D8R, C3D8I e malhas mistas seguem recusados por D1; memorial em docs/historico/Fases/FASE_03_solidos_3d.md; aprovada com ressalva pelo Luiz, ressalvas corrigidas) | Patch tests por elemento e decks oficiais (`beam20p`, `beamp`). | Fase 0. Riscos: ordenação dos nós, integração reduzida e memória. |
| **4** | Materiais e sistemas de coordenadas (D10): `*ELASTIC` ORTHO e ANISO, `*ORIENTATION`, `*TRANSFORM`, `*SOLID SECTION, ORIENTATION=`, `*NODE, SYSTEM=`. | **Implementada** em dev (ORTHO, ENGINEERING CONSTANTS, ANISO, `*ORIENTATION` retangular/cilíndrica, `*TRANSFORM` R/C; `*NODE, SYSTEM=` e `*DISTRIBUTION` seguem recusados; memorial em docs/historico/Fases/FASE_04_materiais_coordenadas.md; aprovada pelo Luiz em 30/12/2026) | `aniso`, `beampo1`, `beamptrans`. | Fases 0 e 3. Risco: eixos locais. |
| **5** | Modal e flambagem: `*FREQUENCY`, `*BUCKLE`, `*MASS`. | **Concluída** em `dev` (aprovada pelo Luiz em 30/12/2026; ressalvas finais corrigidas): `*FREQUENCY` e `*BUCKLE` em C3D4/C3D6/C3D8/C3D10/C3D20/C3D20R com SLEPc, vínculos F2 e D7; `*MASS` segue recusada (D1); memorial em `docs/historico/Fases/FASE_05_modal_flambagem.md`. | `beam8f` (frequências), `spring3` (0020) e `beam8b` (0032, fatores de carga). | Fase 0 (`*DENSITY`). SLEPc 3.25.1 validado na imagem `edss/fenicsx:dev`. |
| **6** | Térmico e tensões térmicas (D10): tabelas de temperatura de todas as propriedades, `*SPECIFIC HEAT`, `*HEAT TRANSFER` transiente, `*DFLUX`, `*CFLUX`, `*FILM`, `*RADIATE`, `*PHYSICAL CONSTANTS`, `*INITIAL CONDITIONS`, `*TEMPERATURE`, `*EXPANSION`, `*UNCOUPLED TEMPERATURE-DISPLACEMENT`, `*COUPLED TEMPERATURE-DISPLACEMENT`. | **Concluída** em dev (aprovada pelo Luiz em 30/12/2026; ajustes finais feitos): condução permanente, carga térmica (isotrópica e ortotrópica) e transiente DIRECT batendo com o CCX; radiação e passo de tempo automático seguem recusados. Memorial em docs/historico/Fases/FASE_06_termica.md. | Casos oficiais de condução transiente e de dilatação térmica; comparação de temperatura e deslocamento. | Fases 1 e 4. Risco: acoplamento. |
| **7** | Dinâmica: `*DYNAMIC`, `*MODAL DYNAMIC`, `*DAMPING`, `*MODAL DAMPING`, `*BASE MOTION`; depois, `*STEADY STATE DYNAMICS`. | **Concluída** em `dev` (aprovada pelo Luiz em 30/12/2026; ressalvas corrigidas): *DYNAMIC, DIRECT implicito, *MODAL DYNAMIC e *STEADY STATE DYNAMICS harmonico implementados e batendo com o CCX; *BASE MOTION e explicito seguem recusados. Memorial em docs/historico/Fases/FASE_07_dinamica.md. | `beamdy1` e histórico U(t) nos nós de interesse. | Fases 1 e 5. Riscos: massa, amortecimento e passo de tempo. |
| **8** | Não linear e plasticidade (D10): NLGEOM estático (`*STATIC DIRECT`/automático, `*STEP INC`, `*AMPLITUDE`), `*PLASTIC` isotrópico J2 pequenas deformações (`PEEQ`, encruamento linear por partes). Backlog: pressão seguidora, `KINEMATIC`/`COMBINED`, plasticidade finita, demais `*HYPERELASTIC`, `*CONTROLS`, `*TIME POINTS`. | **Concluída** em dev (aprovada pelo Luiz em 30/12/2026): NLGEOM estático e *PLASTIC J2 isotrópico em pequenas deformações, batendo com o CCX 2.23; backlog no memorial docs/historico/Fases/FASE_08_nao_linear.md. | `0029` original, viga grande rotação, tração+descarga e cisalhamento cíclico (`C3D8`/`C3D10`/`C3D20`); `docs/historico/Fases/FASE_08_nao_linear.md`. | Fases 1, 3 e 4. |
| **9** | Contato: `*CONTACT PAIR`, `*SURFACE INTERACTION`, `*SURFACE BEHAVIOR`, `*FRICTION`, GAPUNI e saídas de contato. Começar sem atrito. | **Parcial avançada** (`*TIE` linear, `*CONTACT PAIR` NODE TO SURFACE, `*SURFACE INTERACTION`, `*SURFACE BEHAVIOR` LINEAR/EXPONENTIAL e `*CLEARANCE` prontos na branch `fase9`; S2S, `*FRICTION`, HARD e GAPUNI no backlog; memorial em `docs/historico/Fases/FASE_09_contato.md`). | `contact1`, `beamcontact`; pressão de contato e equilíbrio global. | Fases 1 e 8. **Maior risco numérico.** |
| **10** | Cascas e vigas com formulação nativa no FEniCS (D4): S3/S4/S4R/S6/S8/S8R, B31/B32/B32R, `*SHELL SECTION`, `*BEAM SECTION`, `*NORMAL` (estática, modal e flambagem). | **Concluída** em `dev` `1cbf031`: cascas Reissner–Mindlin nativas (DSG3/MITC4/SRI) e vigas Timoshenko 3D (RECT/CIRC/PIPE), incluindo `*FREQUENCY` e `*BUCKLE`; `*NODAL THICKNESS`, `OFFSET!=0`, `COMPOSITE`, `*MEMBRANE SECTION`, mistura com sólido e `NLGEOM` seguem recusados (D1). Memorial em `docs/historico/Fases/FASE_10_cascas_vigas.md`. | Comparações com soluções analíticas e benchmarks (5%, D9). **Não exigir igualdade com o CalculiX na precisão de impressão**, pois o CalculiX expande cascas e vigas para sólidos. | Fases 2 e 3. Riscos: rotações, travamento numérico e conexão com sólidos. Pode subir para depois da Fase 3 se houver demanda. |
| **11** | Restante, incluindo 2D (CPS/CPE) e axissimétricos (CAX), saídas completas, `*RESTART`, e suíte oficial. CFD e eletromagnetismo permanecem para um plano posterior (D3) e continuam sendo recusados. | **11a aprovada com ressalva pelo Luiz** em `fase11` sobre `dev` `1cbf031` (30/12/2026): exemplos 0011–0087: 15 APROVADO, 62 RECUSADO, 0 FALHA, 0 ACEITO SILENCIOSO; pacote oficial: 73 APROVADO, 565 RECUSADO, 0 FALHA, 0 ACEITO SILENCIOSO. Comparação prioritária com `.dat.ref`. Memorial em `docs/historico/Fases/FASE_11a_suite_oficial.md`. F11a em `dev` `f8ee43c`. F11b (2D CPS/CPE, estática linear) integrada sobre esse `dev` na branch local `fase11b` e pronta para validação: exemplos 15 APROVADO e 62 RECUSADO; pacote oficial 79 APROVADO e 559 RECUSADO; 0 FALHA e 0 ACEITO SILENCIOSO nos dois conjuntos. Memorial em `docs/historico/Fases/FASE_11b_2D.md`. F11b integrada em `dev` `fd270a5`. F11c (CAX, estática linear) rebaseada sobre `fd270a5`: axial aprovado (1,52e-4 contra o .dat.ref), 19 dos 20 decks CAX recusados explicitamente; hourglass 4R corrigido; pacote oficial 80 APROVADO, 558 RECUSADO, 0 FALHA, 0 ACEITO SILENCIOSO; memorial em `docs/historico/Fases/FASE_11c_CAX.md`. Pendente: F11d (saídas completas e *RESTART). | Classificar cada deck de `ccx_2.23.test.tar.bz2` como aprovado, recusado com erro explícito ou falha; nenhum caso aceito silenciosamente. | Todas as anteriores. |

## 7. Próximos passos

1. ~~Implementar o validador estrito da Fase 0, incluindo a recusa das tabelas de temperatura de `*ELASTIC`.~~ *(Concluído em 30/12/2026; aprovado com ressalvas pelo Luiz em 30/12/2026; ressalvas corrigidas.)*
2. ~~Implementar os itens pendentes da Fase 1: `*SURFACE`/`*DSLOAD`, `*AMPLITUDE` e `*INCLUDE`.~~ *(Concluído em 30/12/2026; aprovado com ressalvas pelo Luiz em 30/12/2026; ressalvas corrigidas.)*
3. Após o ok do Luiz e commit das Fases 0 e 1, iniciar a **Fase 2** (vínculos lineares) ou **Fase 3** (sólidos 3D, incluindo `C3D20R`).
4. Congelar as referências conforme a seção 10 e manter os documentos atualizados.

## 8. Riscos gerais

- **Desempenho:** a execução é serial. Elementos quadráticos, análises não lineares e de contato exigem bem mais memória e tempo do que a estática linear em C3D4.
- **Modo `auto`:** o limite de 500.000 graus de liberdade para escolher entre LU e CG+GAMG, definido no YAML do FemEDSS-app, continua em aberto.
- **Licença:** se houver reaproveitamento de código do CalculiX, considerar a licença GPL.


## 9. `*DENSITY`, `*DLOAD` GRAV/CENTRIF e unidades (30/12/2026)

Implementação na branch `dev`, a partir de `c4d695e`. Commit aprovado pelo Valdir em 30/12/2026.

As decisões estão na seção 1: **D7** (densidade da água), **D8** (unidades) e **D9** (tolerâncias). Indicação explícita do próprio mm–N–t–s não gera aviso.

**Status:**

- `*DENSITY`: lida e guardada no material e no manifesto. Dependente de temperatura (mais de uma linha ou coluna de temperatura) ou com parâmetro: erro explícito com carta, material e linha. Deixou de ser "ignorada com registro".
- `*DLOAD` GRAV e CENTRIF: implementadas na estática linear para C3D4, C3D8 e C3D10, em ELSET ou elemento, com a semântica do CCX 2.23 (direção/eixo normalizados; primeira definição no passo substitui, repetição no passo soma; OP=NEW zera). No C3D4 a carga de corpo é integrada com 1 ponto, como o ccx. Com NLGEOM ou em passo térmico: recusa explícita.
- Unidades (D8): `src/inp_units.py`, aplicado depois da leitura e da validação.

**Comparação com o CCX 2.23 (Nitro, 30/12/2026):** viga 80x10x10 engastada com GRAV 9810 mm/s², rho 7,85e-9; bloco x=20..60 engastado em x=20 com CENTRIF omega²=1e6 em torno do eixo z. Diferença nodal máxima de U e de RF:

| Caso | C3D8 dif. U / RF | C3D4 dif. U / RF | C3D10 dif. U / RF |
|---|---|---|---|
| GRAV | 3,95e-10 / 4,17e-08 | 5,21e-11 / 3,09e-07 | 5,02e-10 / 4,98e-08 |
| CENTRIF | 4,89e-09 / 3,11e-05 | 4,93e-09 / 4,86e-05 | 5,17e-09 / 4,61e-05 |
| GRAV sem `*DENSITY` (Fenics) contra CCX com `*DENSITY` 1e-9 | 4,41e-11 / 4,94e-09 | 4,60e-11 / 4,29e-08 | 4,97e-11 / 4,99e-09 |
| GRAV em m–N–kg–s convertido | 3,95e-10 / 4,17e-08 | 5,04e-11 / 3,09e-07 | 4,99e-10 / 4,98e-08 |
| CENTRIF em m–N–kg–s convertido | 4,89e-09 / 3,11e-05 | 4,93e-09 / 4,86e-05 | 5,17e-09 / 4,61e-05 |

As diferenças ficam na precisão de impressão do `.frd` (6 dígitos) e do `.dat`. No C3D4 com CENTRIF, a primeira versão (quadratura padrão do DOLFINx) diferia cerca de 1% do CCX; com 1 ponto de integração, como o ccx, a diferença caiu para 4,93e-09 (uma tentativa de ajuste). O peso total aplicado confere com rho·V·g (0,616068 N na viga de aço); a soma das RF impressas (0,577564 N) é menor porque a parcela da carga de corpo aplicada nos nós engastados não entra no RF, tanto no CCX quanto no Fenics-EDSS, e o equilíbrio R+F fecha.

**Regressão:** suíte completa 163 passed (137 anteriores, menos 1 caso repetido de GRAV/CENTRIF que passou a ser suportado, mais 27 novos). Exemplos 0001–0008 e rodas DEMO-RODAGEN-STATIC-02 (|U|máx 0,353107476 mm) e ALWHEEL-STATIC-02 (|U|máx 1,524635616 mm): VTU idênticos byte a byte aos da linha de base `c4d695e`.

**Limitações:** GRAV/CENTRIF com NLGEOM recusados; outros tipos de carga de corpo (BX, BY, BZ, NEWTON) continuam recusados; conversão de unidades só de m–N–kg–s; os exemplos oficiais `achtelg`/`achtelc` (C3D20R, adicionados pelo Luiz em `examples/0011` e `examples/0012`) foram adaptados em `/tmp` para C3D8/C3D4/C3D10 na mesma grade 2x2x2 do cubo, com os mesmos apoios, e comparados com o CCX no mesmo deck adaptado: diferença nodal de U relativa entre 6,4e-7 e 3,7e-6. Os arquivos do Luiz não foram alterados.

## 10. Referências congeladas

Proposta, **ainda a executar**: criar `refs/MANIFEST.json` com o SHA-256 dos decks de entrada e dos resultados de referência do CCX 2.23 (`.dat.ref` e `.frd.ref`) e marcar esse estado com a tag `refs-congeladas-2026-12`. O manifesto e a tag ainda não existem. O exemplo grande 0081 (`CRACK_PROPAGATION_crackIIcumhcf2`) fica fora do repositório, em `/mnt/MAIN/001_EDSS/ZZ_GOOGLE_ONLY/GIT_HUB/FemEDSS/Fenics-EDSS/0081 - CRACK_PROPAGATION_crackIIcumhcf2/`.

## 11. Exemplos-base 0009 e 0010 (Luiz, 30/12/2026)

| Exemplo | Deck | Comparação com a solução analítica | max\|U\| Fenics-EDSS (mm) | max\|U\| CCX 2.23 (mm) | Diferença |
|---|---|---|---:|---:|---:|
| [0009 - Beam_simple_supported](../../examples/0009%20-%20Beam_simple_supported/DESCRICAO.md) | [beam_simple_supported.inp](../../examples/0009%20-%20Beam_simple_supported/beam_simple_supported.inp), 320 C3D8 | Timoshenko: flecha analítica de 0,76262 mm; CCX 2.23 com uz mínimo de −0,74257 mm no meio do vão (−2,6%) e max\|u\| de 7,519478e-01 mm. | 7,519478e-01 | 7,519478e-01 | 0,00000092% |
| [0010 - Plata_with_hole](../../examples/0010%20-%20Plata_with_hole/DESCRICAO.md) | plate_with_hole.inp, 1536 C3D8, [fora do repositório](../../examples/0010%20-%20Plata_with_hole/README.md) | Heywood: Kt líquido de 2,512; σxx analítica de 314,0 MPa; CCX 2.23 com 317,9 MPa na borda do furo (+1,2%). | 9,985122e-02 | 9,985122e-02 | 0,0000014% |

As duas diferenças contra a solução analítica estão dentro dos 5% da D9. Os dois decks trazem referências CCX 2.23 (.dat.ref e .frd.ref). O 0010, com 2.796.357 bytes, fica em `/mnt/MAIN/001_EDSS/ZZ_GOOGLE_ONLY/GIT_HUB/FemEDSS/Fenics-EDSS/0010 - Plata_with_hole/`.

**Execução dos decks originais (30/12/2026):** após a correção dos comentários de unidades pelo Luiz, os dois decks originais foram executados pelo Fenics-EDSS (Docker `edss/fenicsx:dev`) sem nenhum ajuste e terminaram com código de saída 0. O 0010 foi executado a partir de `ZZ_GOOGLE_ONLY`.

No 0009, o apoio `ApoioB` restringe uy e uz (`2, 3`), assim como `ApoioA`, impedindo a rotação de corpo rígido em torno do eixo z. A diferença nodal máxima entre os dois solvers em ux, uy e uz é de 5,0e-08 mm.

Os PNGs de condições de contorno foram refeitos pelo Luiz para corrigir a direção das setas de pressão negativa em 0002, 0009, 0010, 0014, 0015, 0044, 0048, 0053, 0055, 0062, 0066, 0070 e 0085.

## Fase 11d (30/12/2026)

Última fase do plano: saídas completas e `*RESTART`. CENT, EVOL, THE, ENER e ELSE implementados em estática linear de sólidos 3D (ENER e ELSE em um passo); E(T) e ν(T) avaliados nos pontos de integração; as demais variáveis e cartas de saída não suportadas continuam recusadas com exit 2 antes do solve, citando linha, carta e parâmetro. `*RESTART`, `*SECTION PRINT` e as saídas de contato encerram o plano como recusas D1 (motivo em docs/historico/Fases/FASE_11d_saidas_restart.md). Diferença residual do beam20t: deslocamento 2,78e-7, ENER 3,39e-7 e ELSE 1,95e-7, dentro de uma unidade do último dígito impresso. Pacote oficial: 84 APROVADO, 554 RECUSADO, 0 FALHA, 0 ACEITO SILENCIOSO. Memorial em `docs/historico/Fases/FASE_11d_saidas_restart.md`.
