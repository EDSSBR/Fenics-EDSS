# Plano Agile — cartas do CalculiX no Fenics-EDSS

**Versão:** rascunho v0.1  
**Data:** 30/12/2026  
**Status:** em revisão com o Luiz  
**Linha de base do código:** `4242805` (21/11/2026)

Este plano complementa o roadmap do Luiz (`docs/ROADMAP-FENICS-CCX.md`). A ordem das fases abaixo é uma proposta e será fechada em consenso entre Mike e Luiz (D5). O validador ainda não foi implementado.

## 1. Decisões do Valdir (30/12/2026)

| Decisão | Conteúdo |
|---|---|
| **D1** | Recusar com erro explícito tudo o que o solver não entende, incluindo as cartas hoje ignoradas com registro no manifesto (`*DENSITY`, `*EXPANSION`, `*PHYSICAL CONSTANTS`, `*HEADING`) e todos os parâmetros ignorados sem erro. Issue de desenvolvimento: https://github.com/EDSSBR/Fenics-EDSS/issues/3. |
| **D2** | Critérios de aceite C4/C5/C6 (deslocamentos, tensões e principais/von Mises): **em aberto**. Nenhuma tolerância nova foi definida neste plano. |
| **D3** | CFD e eletromagnetismo ficam para um plano posterior. Se aparecerem no deck, o Fenics-EDSS não roda e mostra erro. |
| **D4** | Cascas e vigas com **formulação nativa no FEniCS**, sem expansão para sólidos. O aceite dessa fase **não pode ser** bater com o CalculiX na precisão de impressão, porque o CalculiX expande esses elementos para sólidos (por exemplo, C3D20R). O critério será definido com o Luiz, com base em soluções analíticas e benchmarks. |
| **D5** | A ordem das fases será fechada em consenso entre Mike e Luiz. |
| **D6** | Os caminhos novos em `001_EDSS` valem para todos. |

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
- **Testes:** 137 testes passaram em 30/12/2026 (48 s).
- **Branch `cursor/saida-por-job-7e5b`:** já integrada pelo PR #2 (`59fa6be`); trouxe a saída por job e a execução concorrente.
- **Casos comparados com o CCX 2.23:**
  - Exemplos 0001–0008 conferem na precisão de impressão do CalculiX.
  - DEMO-RODAGEN-STATIC-02 (3.019.484 C3D4): |U|máx 0,353107476 mm contra 0,353107603 mm no CCX; cerca de 4 min e pico de 8,56 GiB com CG+GAMG.
  - ALWHEEL-STATIC-02: |U|máx 1,52464 mm contra 1,52463 mm.
  - Os resultados das rodas continuam como candidatos até a D2 ser fechada.
- **Documentação:** `docs/Cards_INP_V1.md`, `docs/Plano_Agile_Fenics-EDSS.md`, `docs/Memoria_Projeto_Fenics-EDSS.md` e `docs/ARCHITECTURE.md` estão defasados em relação ao código atual.

## 4. Matriz de cobertura

Fonte: manual oficial do CalculiX CrunchiX 2.23, seção 7 (143 cartas). As duas últimas colunas recusam o deck com erro explícito.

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

## 5. Parâmetros e cartas ignorados hoje

Testes com decks sintéticos pequenos derivados do exemplo 0001 mostraram os casos abaixo. Todos terminaram com sucesso e sem aviso.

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
| `*DENSITY`, `*EXPANSION`, `*PHYSICAL CONSTANTS`, `*HEADING` | Ignoradas com registro no manifesto. |

Outros defeitos encontrados:

- Campos de saída não suportados (por exemplo, NT em análise mecânica ou PEEQ) só são recusados **depois** do solve e da gravação dos VTU, com a mensagem "Perfil FC recusa a run", mesmo fora do perfil FC.
- Um C3D20R pode ser recusado com a mensagem de elemento "incompleto (17 nós)", em vez de "elemento não implementado".

## 6. Fases

Sprints de 2 semanas. Estimativas relativas, a revisar com o Luiz.

**Aceite comum a todas as fases:**

- O mesmo deck `.inp` roda no CCX 2.23 e no Fenics-EDSS, e os resultados são comparados pelos critérios que o Valdir fechar na D2. Até lá, registrar as diferenças observadas, sem criar tolerâncias. Exceção: cascas e vigas (D4).
- Testes automatizados de regressão e testes de recusa para o que continua não suportado.
- Todo item não suportado falha antes da solução, citando carta, parâmetro e linha.

| Fase | Objetivo, cartas e elementos | Aceite específico | Dependências e riscos | Sprints |
|---|---|---|---|---|
| **0** | Linha de base e validador estrito (D1): lista de cartas, parâmetros, dados e campos de saída permitidos; recusa de todos os itens da seção 5; validação das saídas antes do solve; correção da mensagem do C3D20R; atualização da documentação; catálogo das 143 cartas do CCX 2.23; recusa de CFD e eletromagnetismo (D3). | Teste de recusa para cada item da seção 5 e para CFD e eletromagnetismo; suíte anterior continua passando; os exemplos 0001–0008 mantêm os resultados atuais. **DEMO-RODAGEN-STATIC-01/02 passam a ser recusadas por causa de `*DENSITY`**, sem alterar esses INPs; o deck do FreeCAD passa a ser recusado por `*EXPANSION`, `*PHYSICAL CONSTANTS` e `*STEP, INC=`. Registrar essa mudança nos testes. | Consenso sobre o plano (D5). Risco: regressão de uso nas rodas até a Fase 1. | 1 |
| **1** | Estática linear completa: `*DENSITY` efetivo, `*DLOAD` GRAV e CENTRIF, `*SURFACE`, `*DSLOAD`, `*AMPLITUDE`, `*INCLUDE`, `*NODE, INPUT=`, `*HEADING`. | Casos com peso próprio e força centrífuga (referência `achtelg`, `achtelc`, `beamd3`, adaptados aos elementos disponíveis); equilíbrio das reações. DEMO-RODAGEN-STATIC-02 volta a rodar sem alteração do INP. | Fase 0. Para reduzir o intervalo sem rodas, implementar `*DENSITY` no mesmo incremento em que entrar a recusa da Fase 0, ou logo em seguida. | 1–2 |
| **2** | Sólidos: C3D20, C3D20R, C3D8R, C3D8I, C3D6, C3D15 e malhas mistas; depois, modelos 2D CPS/CPE e axissimétricos CAX. | Patch tests por elemento e decks oficiais (`beam20p`, `beamp`, `planestress`). | Fase 0. Riscos: ordenação dos nós, integração reduzida e consumo de memória em elementos quadráticos. | 2–3 |
| **3** | Materiais e sistemas de coordenadas: `*ELASTIC` ortotrópico e anisotrópico, `*ORIENTATION`, `*TRANSFORM`, `*SOLID SECTION, ORIENTATION=`, `*NODE, SYSTEM=`, propriedades dependentes de temperatura. | `aniso`, `beampo1`, `beamptrans`. | Fases 0 e 2. Risco: eixos locais. | 2 |
| **4** | Modal e flambagem: `*FREQUENCY`, `*BUCKLE`, `*MASS`. | `beam8f` (frequências) e `beam8b` (fatores de carga). | Fase 1 (`*DENSITY`). Risco: verificar disponibilidade do solver de autovalores na imagem. | 2 |
| **5** | Térmico transiente e termo-mecânico: `*HEAT TRANSFER` transiente, `*SPECIFIC HEAT`, `*DFLUX`, `*CFLUX`, `*FILM`, `*RADIATE`, `*PHYSICAL CONSTANTS`, `*INITIAL CONDITIONS`, `*TEMPERATURE`, `*EXPANSION`, `*UNCOUPLED TEMPERATURE-DISPLACEMENT`, `*COUPLED TEMPERATURE-DISPLACEMENT`. | Casos oficiais de condução transiente e de dilatação térmica; comparação de temperatura e deslocamento em instantes intermediários. | Fases 1 e 3. Risco: acoplamento forte. | 2–3 |
| **6** | Dinâmica: `*DYNAMIC`, `*MODAL DYNAMIC`, `*DAMPING`, `*MODAL DAMPING`, `*BASE MOTION`; depois, `*STEADY STATE DYNAMICS`. | `beamdy1` e histórico U(t) nos nós de interesse. | Fases 1 e 4. Riscos: massa consistente ou concentrada, amortecimento e passo de tempo. | 2–3 |
| **7** | Não linear e plasticidade: pressão seguidora com NLGEOM, `*PLASTIC`, demais formas de `*HYPERELASTIC`, `*CONTROLS`, `*TIME POINTS`. | `beamnlp`, `beamnh`, `beampd`, `beamog`; curva carga–deslocamento. | Fases 1, 2 e 3. Risco: convergência e controle de incrementos. | 3 |
| **8** | Vínculos: `*EQUATION`, `*MPC`, `*TIE`, `*RIGID BODY`, `*COUPLING`, `*KINEMATIC`, `*DISTRIBUTING`, molas, `*PRE-TENSION SECTION`. | `achtel2`, `beamequset`, `beamptied1`, `beamrb`. | Fase 1 (`*SURFACE`). Risco: grandes rotações e reações em graus de liberdade dependentes. | 2–3 |
| **9** | Contato: `*CONTACT PAIR`, `*SURFACE INTERACTION`, `*SURFACE BEHAVIOR`, `*FRICTION`, GAPUNI e saídas de contato. Começar sem atrito. | `contact1`, `beamcontact`; pressão de contato e equilíbrio global. | Fases 1 e 7. **Maior risco numérico.** | 4 ou mais |
| **10** | Cascas e vigas com formulação nativa no FEniCS (D4): S3/S4/S6/S8, B21/B31/B32, treliças, `*SHELL SECTION`, `*BEAM SECTION`, `*NODAL THICKNESS`, `*NORMAL`. | **Não exigir igualdade com o CalculiX na precisão de impressão**, pois o CalculiX expande cascas e vigas para sólidos. Critério a definir com o Luiz, usando soluções analíticas e benchmarks. A comparação com o CalculiX pode ser registrada apenas como informação. | Fases 2 e 8. Riscos: graus de liberdade de rotação, travamento numérico e conexão com sólidos. | 4 ou mais |
| **11** | Cobertura restante e suíte oficial: demais cartas do escopo estrutural, saídas completas, `*RESTART`. CFD e eletromagnetismo permanecem para um plano posterior (D3) e continuam sendo recusados. | Classificar cada deck de `ccx_2.23.test.tar.bz2` como aprovado, recusado com erro explícito ou falha; nenhum caso aceito silenciosamente. | Todas as anteriores. Contínuo. | Contínuo |

Vínculos (Fase 8) e cascas e vigas (Fase 10) são candidatos a subir na ordem, se o Luiz considerar que são mais usados pelos clientes.

## 7. Recomendações para a Sprint 1

Após o consenso com o Luiz:

1. Implementar o validador estrito da Fase 0 a partir do catálogo das cartas do CCX 2.23.
2. Planejar a implementação de `*DENSITY` junto com a Fase 0 ou imediatamente depois, para as rodas voltarem a rodar.
3. Baixar a suíte oficial `ccx_2.23.test.tar.bz2` e usá-la para classificar os decks.
4. Atualizar os documentos defasados.

## 8. Riscos gerais

- **Desempenho:** a execução é serial. Elementos quadráticos, análises não lineares e de contato exigem bem mais memória e tempo do que a estática linear em C3D4.
- **Modo `auto`:** o limite de 500.000 graus de liberdade para escolher entre LU e CG+GAMG, definido no YAML do FemEDSS-app, continua em aberto.
- **Licença:** se houver reaproveitamento de código do CalculiX, considerar a licença GPL.

