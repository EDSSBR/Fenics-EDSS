# 01 — Arquitetura do Fenics-EDSS

**Repositório:** https://github.com/EDSSBR/Fenics-EDSS
**Base deste documento:** `dev` = `main` = `68b066d` (Fase 11d), em produção na Avell desde 31/12/2026 08:30 (America/Sao_Paulo).
**Revisão da documentação:** 31/12/2026. A versão anterior descrevia o commit `ffc9336` (estudo de 06/11/2026) e está superada pelo conteúdo abaixo.
**Papel no FemEDSS:** terceiro solver FEM (ao lado de CalculiX e OpenCourant), entrada `.inp` estilo CalculiX/Abaqus, saída ParaView (`.pvd`/`.pvtu`/`.vtu`). O CalculiX 2.23 é a referência de comportamento e de resultados.

---

## 1. Arquitetura

```
Fenics-EDSS/
├── docker/Dockerfile          # imagem edss/fenicsx:dev, baseada em dolfinx/dolfinx:stable
├── docker-compose-general.yaml# serviço fenicsx (sleep infinity + volume .:/app)
├── src/
│   ├── run_from_inp.py        # CLI, validação, roteamento por tipo de análise e passo
│   ├── inp_parser.py          # leitura do .inp (com *INCLUDE) → INPModel
│   ├── inp_capabilities.py    # o que é implementado; recusas D1 antes do solve
│   ├── inp_units.py           # unidades explícitas → mm-N-t-s (D8)
│   ├── job_io.py              # opções da CLI, saída por job, manifesto e status
│   ├── fc_assembly.py         # malha DOLFINx a partir do .inp, mapas INP ↔ DOLFINx
│   ├── fc_solids3d.py         # C3D20, C3D20R (e integração dos sólidos)
│   ├── fc_pressure.py         # *DLOAD pressão P1..P6
│   ├── fc_body.py             # *DLOAD GRAV / CENTRIF, *DENSITY
│   ├── fc_constraints.py      # *EQUATION, *SPRING, *RIGID BODY
│   ├── fc_materials.py        # ORTHO / ENGINEERING CONSTANTS / ANISO, *ORIENTATION, *TRANSFORM
│   ├── fc_local_output.py     # tensões e deformações no sistema local
│   ├── fc_eigen.py            # *FREQUENCY e *BUCKLE (SLEPc)
│   ├── fc_thermal.py          # *HEAT TRANSFER e tensões térmicas
│   ├── fc_dynamics.py         # *DYNAMIC, *MODAL DYNAMIC, *STEADY STATE DYNAMICS
│   ├── fc_nonlinear.py        # NLGEOM estático
│   ├── fc_plastic.py          # *PLASTIC J2 isotrópico
│   ├── fc_contact.py          # *TIE e *CONTACT PAIR
│   ├── fc_shells.py, fc_beams.py, fc_structural.py  # cascas e vigas nativas
│   ├── fc_plane2d.py          # CPS / CPE nativos
│   ├── fc_cax.py              # CAX nativos
│   ├── fc_output_extra.py     # CENT, EVOL, THE, ENER, ELSE
│   ├── fc_profile.py, fc_solver.py, fc_fields.py, fc_b1.py  # perfil FC e solvers LU / CG+GAMG
│   └── run_thermal.py, run_hyper.py, run_from_inp_Text.py, Test_*.py, test_box.py  # módulos antigos, fora da CLI
├── templates/, params/        # caminho alternativo: malha gerada + JSON (sem .inp)
├── examples/                  # exemplos numerados 0001–0087 (decks, YAML, descrições)
├── scripts/                   # run_fenics.sh e run_template.sh (exemplos Python e templates)
├── tests/                     # suíte pytest (517 testes) e fixtures com referências do CCX
├── tools/classify_ccx_suite.py# classificação do pacote oficial do CCX 2.23
└── docs/                      # esta documentação (ver 00_README.md)
```

**Por que é assim.** O solver é uma biblioteca de módulos Python que só depende do DOLFINx e roda dentro de um container Docker. Isso isola as versões do DOLFINx, PETSc e SLEPc, que mudam o resultado numérico, e permite que a mesma imagem rode na máquina de desenvolvimento e na de produção. O código não fica dentro da imagem: ela só traz o ambiente, e o repositório é montado em `/app` a cada execução. Assim, atualizar o solver é atualizar o repositório, sem reconstruir a imagem. Cada job roda num container próprio, com sua pasta de entrada e de saída, para que jobs simultâneos não se misturem. A leitura do `.inp`, a decisão do que é suportado e o cálculo ficam separados: `inp_parser.py` lê, `inp_capabilities.py` recusa antes do solve o que não é implementado (D1) e `run_from_inp.py` encaminha cada passo ao módulo da análise. Cada família de elementos ou análise nova entrou como um módulo `fc_*` próprio, o que mantém o roteador simples e permite testar cada fase isoladamente.

**Como colocar em qualquer máquina.** Siga [02_INSTALACAO.md](02_INSTALACAO.md): pré-requisitos, imagem `edss/fenicsx:dev` (de preferência copiada da imagem validada `5c15383e90df`), clone, montagem em `/app`, execução pela CLI, validação (suíte e exemplo 0001) e integração com a FemEDSS-app.

**Stack de execução**

| Camada | Tecnologia | Evidência |
|--------|------------|-----------|
| Runtime | Docker, imagem `edss/fenicsx:dev` (`5c15383e90df`, sem gmsh, Ubuntu 24.04, DOLFINx 0.11) | `docker/Dockerfile`, `docker-compose-general.yaml` |
| FEM | DOLFINx / UFL / Basix / FFCx / PETSc (petsc4py) / SLEPc (slepc4py) / mpi4py / numpy / scipy | imports em `src/` |
| Entrada | `.inp` CalculiX/Abaqus | `src/inp_parser.py`, contrato em [03_CONTRATO_INTEGRACAO_FEMEDSS.md](03_CONTRATO_INTEGRACAO_FEMEDSS.md) |
| Saída | `dolfinx.io.VTKFile` → `.pvd`/`.pvtu`/`.vtu`, CSV em algumas análises, `run_manifest.json` e `run_status.json` | `src/job_io.py`, módulos `fc_*` |
| Referência | CalculiX 2.23, imagem `ubuntu-calculix:condaforge-2.23`, processo externo | `tools/classify_ccx_suite.py`, fixtures em `tests/fixtures/` |

**Pontos de entrada**

1. **Produção / FemEDSS-app:** um container por job:
   `docker run --rm -v "${FENICS_HOST_DIR}:/app" -v "<job>/input:/job/input:ro" -v "<job>/output:/job/output" edss/fenicsx:dev python3 /app/src/run_from_inp.py /job/input/<arquivo>.inp --output-dir /job/output`
   ([03_CONTRATO_INTEGRACAO_FEMEDSS.md](03_CONTRATO_INTEGRACAO_FEMEDSS.md))
2. **Exemplos Python (sem .inp):** `./scripts/run_fenics.sh <exemplo>`
3. **Templates JSON:** `scripts/run_template.sh` + `templates/*.py` (caminho paralelo, não usado pelo contrato `.inp`; ver [historico/templates.md](historico/templates.md))

---

## 2. Fluxo de dados (quem faz o quê)

Perguntas do produto:

| Pergunta | Resposta | Arquivo / função |
|----------|----------|------------------|
| Quem **recebe** o `.inp`? | a CLI `run_from_inp.py`, que lê as opções em `job_io.parse_run_args` e chama `run_from_inp()` | `src/run_from_inp.py`, `src/job_io.py` |
| Quem **transforma** em entrada FEniCS/DOLFINx? | `parse_inp` → `INPModel` (expande `*INCLUDE`); `inp_units` converte unidades; `validate_capabilities` recusa o que não é implementado; a malha DOLFINx é montada a partir dos nós e elementos; cada solver monta espaços, formas, BCs e cargas | `inp_parser.py`, `inp_units.py`, `inp_capabilities.py`, `fc_assembly.py` e módulos `fc_*` |
| Quem **traduz** o resultado em VTK/ParaView? | o próprio solver, via `dolfinx.io.VTKFile`, com referências relativas dentro da pasta do job | `job_io.py` e módulos `fc_*` |

**Não há** etapa intermediária com meshio nem conversor FRD→VTK: a escrita VTK é nativa do DOLFINx.

```mermaid
flowchart LR
  subgraph entrada
    INP[".inp CalculiX/Abaqus<br/>/job/input (FemEDSS-app)<br/>ou examples/"]
  end

  subgraph edss["Código EDSS"]
    CLI["run_from_inp.py<br/>CLI / ponto de entrada"]
    PAR["inp_parser.parse_inp<br/>+ *INCLUDE → INPModel"]
    UNI["inp_units<br/>unidades → mm-N-t-s"]
    VAL{"inp_capabilities<br/>validate_capabilities"}
    MESH["malha DOLFINx<br/>nós/elementos do .inp"]
    ROUTER{"tipo de elemento<br/>e analysis_type do passo"}
    CAX["fc_cax<br/>CAX estático"]
    P2D["fc_plane2d<br/>CPS / CPE estático"]
    STR["fc_structural<br/>cascas e vigas<br/>static / frequency / buckle"]
    LIN["run_linear_static_step<br/>estática linear"]
    TH["fc_thermal<br/>condução e tensões térmicas"]
    NL["fc_nonlinear / fc_plastic<br/>NLGEOM / *PLASTIC"]
    CT["fc_contact<br/>*TIE / *CONTACT PAIR"]
    EIG["fc_eigen<br/>*FREQUENCY / *BUCKLE"]
    DYN["fc_dynamics<br/>dinâmica"]
  end

  subgraph terceiros["Terceiros"]
    DX["DOLFINx / UFL / Basix / PETSc / SLEPc"]
    VTK["dolfinx.io.VTKFile"]
  end

  subgraph saida
    PVD["/job/output/{nome}_{N}.pvd<br/>+ .pvtu/.vtu (+ *_cell, *_RF)"]
    MAN["run_manifest.json<br/>run_status.json"]
    ERR["exit 2: recusa D1<br/>antes do solve"]
  end

  INP --> CLI --> PAR --> UNI --> VAL
  VAL -->|"não implementado"| ERR
  VAL -->|"ok"| MESH --> ROUTER
  ROUTER -->|"CAX"| CAX
  ROUTER -->|"CPS/CPE"| P2D
  ROUTER -->|"cascas/vigas"| STR
  ROUTER -->|"heat"| TH
  ROUTER -->|"dinâmica"| DYN
  ROUTER -->|"frequency / buckle"| EIG
  ROUTER -->|"NLGEOM"| NL
  ROUTER -->|"*PLASTIC"| NL
  ROUTER -->|"contato"| CT
  ROUTER -->|"static (padrão)"| LIN
  CAX --> DX
  P2D --> DX
  STR --> DX
  LIN --> DX
  TH --> DX
  NL --> DX
  CT --> DX
  EIG --> DX
  DYN --> DX
  DX --> VTK --> PVD
  CLI --> MAN
```

**Roteamento atual** (`run_from_inp`, laço sobre os passos):

1. Modelo com elementos CAX → `fc_cax.run_cax_static_step`
2. Modelo com elementos CPS/CPE → `fc_plane2d.run_plane_static_step`
3. Modelo com cascas ou vigas → `fc_structural` (estática, `frequency` ou `buckle`)
4. Passo `heat` → `fc_thermal.run_heat_step`
5. Passo `dynamic`, `modal dynamic` ou `steady state dynamics` → `fc_dynamics`
6. Passo `frequency` ou `buckle` → `fc_eigen`
7. Caso contrário: NLGEOM → `fc_nonlinear`; senão `*PLASTIC` → `fc_plastic`; senão `*CONTACT PAIR` → `fc_contact`; senão estática linear.

**Correções feitas nesta revisão (31/12/2026).** O gráfico foi mantido no mesmo estilo. Mudou o seguinte:
- a entrada passou a mostrar `/job/input`, o layout por job da FemEDSS-app, e a saída `/job/output` (antes `input/` e `output/`);
- entraram a conversão de unidades e o validador estrito, com a saída de recusa (exit 2), que não existiam em novembro;
- o roteador ganhou os caminhos novos: CAX, CPS/CPE, cascas e vigas, modal e flambagem, dinâmica, NLGEOM/plasticidade e contato. O caminho hiperelástico antigo (`run_hyperelastic`) foi substituído por `fc_nonlinear`, que trata NLGEOM;
- a térmica passou a ser `fc_thermal`. O aviso de que `*HEAT TRANSFER` não era lido foi removido: a carta é lida e está em `IMPLEMENTED_KEYWORDS`;
- o manifesto e o status da execução entraram como saída.

---

## 3. Código próprio (EDSS) vs terceiros

| Componente | Origem | Papel | Evidência |
|------------|--------|-------|-----------|
| `src/inp_parser.py`, `src/inp_capabilities.py`, `src/inp_units.py` | **EDSS** | leitura do `.inp`, capacidades e recusas D1, unidades | docstrings dos módulos |
| `src/run_from_inp.py`, `src/job_io.py` | **EDSS** | CLI, roteamento, saída por job, manifesto | — |
| `src/fc_*.py` | **EDSS** | formulações, cargas, vínculos, análises e saídas | docstrings citam a fase e o fonte do CCX conferido |
| `templates/*.py`, `params/*.json` | **EDSS** | alternativa parametrizada (malha gerada) | [historico/templates.md](historico/templates.md) |
| `tests/`, `tools/classify_ccx_suite.py` | **EDSS** | testes e classificação do pacote oficial | [07_TESTES.md](07_TESTES.md) |
| `scripts/*.sh`, `docker/*`, `docs/*` | **EDSS** | operação e documentação | — |
| `examples/` | **EDSS** e suíte oficial do CCX | 0001–0010 exemplos EDSS/Luiz; 0011–0087 vêm da suíte oficial do CCX 2.23 | [05_CATALOGO_EXEMPLOS_CARTAS.md](05_CATALOGO_EXEMPLOS_CARTAS.md) |
| DOLFINx / FFCx / UFL | **Terceiro** (LGPL-3.0-or-later) | núcleo FEM | metadados dos pacotes na imagem |
| Basix | **Terceiro** (MIT) | elementos de referência | metadados do pacote |
| PETSc / petsc4py, SLEPc / slepc4py | **Terceiro** (BSD-2-Clause) | álgebra linear, autovalores (modal e flambagem) | `LICENSE` em `/usr/local/petsc` e `/usr/local/slepc` |
| MPICH, mpi4py | **Terceiro** | MPI (execução serial) | imagem |
| numpy, scipy | **Terceiro** (BSD) | arrays e álgebra | imports |
| Imagem `dolfinx/dolfinx:stable` | **Terceiro** | base Docker | `docker/Dockerfile` |
| meshio | **não usado** | — | não instalado na imagem e nenhum import |
| gmsh | **removido** em `edss/fenicsx:dev` (`5c15383e90df`) desde 31/12/2026 10:45; continua nas camadas herdadas | gerador de malha que vinha compilado na imagem base | nenhum import ou chamada em `src/`, `tests/` ou `tools/`; `docker/Dockerfile.fenicsx-nogmsh` |
| Decks dos exemplos 0011–0087 | **Terceiro** (GPL-2.0, autores do CalculiX) | casos de teste e validação | [examples/LICENSE_CALCULIX_EXAMPLES.md](../examples/LICENSE_CALCULIX_EXAMPLES.md) |
| CalculiX (ccx) | **Terceiro** (GPL-2.0) | só referência: processo externo, nunca chamado pelo solver | `tools/classify_ccx_suite.py` chama `ccx` só para classificar |

As licenças estão detalhadas na seção 8.

---

## 4. Maturidade (estado do código em `68b066d`)

Legenda: **Sim** = implementado e validado contra o CCX 2.23 ou solução analítica; **Parcial** = implementado com limitações; **Recusado** = não implementado, recusado antes do solve com exit 2 citando linha, carta e parâmetro (D1). A situação carta por carta está em [04_MATRIZ_COBERTURA_CARTAS_CCX.md](04_MATRIZ_COBERTURA_CARTAS_CCX.md).

Regras gerais:
- **D1:** tudo o que não é suportado é recusado antes do solve, nunca aproximado em silêncio.
- **D8:** o cálculo é sempre em mm–N–t–s; unidades explícitas diferentes são convertidas e registradas; indicação ambígua é recusada.
- **D9:** tolerâncias de 5% entre formulações diferentes ou contra solução analítica; mesma malha, formulação e BCs: 0,5% em frequência, 1–2% em flambagem, 1% em deslocamento.
- Execução serial (MPI de tamanho 1).

### 4.1 Tipos de elemento

| Família | Tipos | Análises | Limitações |
|---|---|---|---|
| Sólidos 3D lineares | C3D4, C3D8 | todas as análises de sólidos | — |
| Sólidos 3D quadráticos | C3D10, C3D20, C3D20R | estática, NLGEOM, térmica, modal, flambagem, dinâmica | C3D20R com uma só camada na seção tem modos de ampulheta (também no CCX) |
| Prisma | C3D6 | idem | integração de 2 pontos do CCX |
| Não implementados | C3D8R, C3D8I, C3D15 | — | recusados (D1) |
| Malhas mistas | — | — | recusadas (D1) |
| Cascas (Reissner-Mindlin nativas, D4) | S3, S4, S4R, S6, S8, S8R | estática, `*FREQUENCY`, `*BUCKLE` | S3 rígido demais em malha grossa (até −11% em 8×8; ≤5% a partir de 16×16): preferir S4 ou S8R. S4 difere do CCX conforme malha e BCs (+7% e +13% em alguns casos; +0,69% no caso do Luiz); a referência principal é a solução analítica (≤5%). Sem OFFSET ≠ 0, `COMPOSITE`, `*NODAL THICKNESS`, NLGEOM, `*TIE`/contato, térmica, dinâmica e plasticidade |
| Vigas (Timoshenko nativas, D4) | B31, B32, B32R | estática, `*FREQUENCY`, `*BUCKLE` | seções RECT, CIRC e PIPE; PIPE com B31 é aceito com aviso (o CCX só aceita em B32R). Momento concentrado aceito com aviso; força transversal em B31 de um elemento recusada. Mesmas recusas das cascas para OFFSET, NLGEOM, contato e outras análises |
| Estado plano | CPS3, CPS4, CPS4R, CPS6, CPS8, CPS8R, CPE3, CPE4, CPE4R, CPE6, CPE8, CPE8R | só estática linear | material isotrópico; cargas P1–P4, GRAV; sem NLGEOM, modal, contato, térmica, vínculos; sem mistura de tipos; coordenada z deve ser nula |
| Axissimétricos | CAX3, CAX4, CAX4R, CAX6, CAX8, CAX8R | só estática linear | x = r, y = z, eixo em x = 0; raio negativo ou z não nulo recusados. Cargas P1–P4, GRAV, CENTRIF (eixo y) e `*CLOAD` (força total na volta de 360°, como o CCX). Hourglass 4R com E, como o CCX. Mesmas restrições do estado plano; tensões são a média por elemento |
| Molas | SPRINGA, SPRING1, SPRING2 | estática linear, modal | lineares e constantes; `NONLINEAR`, `ORIENTATION` e dependência de temperatura recusados; malha só de molas recusada |

### 4.2 Materiais

| Modelo | Situação | Limitações |
|---|---|---|
| `*ELASTIC` isotrópico | Sim | tabelas de temperatura: E(T) e ν(T) avaliados nos pontos de integração (F11d) |
| `*ELASTIC, TYPE=ORTHO / ENGINEERING CONSTANTS / ANISO` | Sim | com `*ORIENTATION` (retangular e cilíndrica) e `*TRANSFORM`; em cascas, vigas, 2D e CAX só isotrópico |
| `*DENSITY` | Sim | constante; ausente: densidade da água 1,0e-9 t/mm³ com aviso, só quando a análise precisa (D7); tabela de temperatura recusada |
| `*EXPANSION` | Sim | estática com `*TEMPERATURE`, ISO/ORTHO/ANISO |
| `*HYPERELASTIC` | Parcial | só NEO HOOKE, com NLGEOM |
| `*PLASTIC` | Parcial | `HARDENING=ISOTROPIC`, J2, pequenas deformações, encruamento linear por partes, `PEEQ`; cinemático/combinado, dependência de temperatura e NLGEOM recusados |
| `*CONDUCTIVITY` | Sim | isotrópica, pode depender da temperatura |
| `*SPECIFIC HEAT` | Sim | transiente |
| `*DAMPING` (Rayleigh) | Sim | em `*DYNAMIC` |
| Outros (`*CREEP`, `*HYPERFOAM`, `*MOHR COULOMB`, `*USER MATERIAL`, dano etc.) | Recusado | D1 |

### 4.3 Tipos de análise

| Análise | Situação | Limitações |
|---|---|---|
| Estática linear (`*STATIC`) | Sim | vários passos; solver LU, CG+GAMG ou auto |
| NLGEOM estático | Sim | `*STATIC, DIRECT` e incrementos automáticos, `*STEP, INC`, `*AMPLITUDE`; pressão seguidora recusada |
| Plasticidade | Sim | pequenas deformações, sem NLGEOM |
| Condução térmica | Sim | permanente (`*CFLUX`, `*DFLUX`, `*FILM`, k(T)); transiente só com `DIRECT`; `*RADIATE` recusado |
| Tensões térmicas | Sim | campo `*TEMPERATURE` prescrito na estática |
| Modal (`*FREQUENCY`) | Sim | SLEPc; sólidos, cascas e vigas; faixa de frequências recusada em cascas/vigas |
| Flambagem (`*BUCKLE`) | Sim | pré-carga estática linear; alguns fatores negativos do CCX não aparecem e geram erro explícito |
| Dinâmica | Parcial | `*DYNAMIC, DIRECT` implícito (HHT do CCX), `*MODAL DYNAMIC`, `*STEADY STATE DYNAMICS` harmônico; explícito e incremento automático recusados; `*BASE MOTION` recusado |
| Contato | Parcial | `*CONTACT PAIR` NODE TO SURFACE, sem atrito, LINEAR/EXPONENTIAL, `*CLEARANCE`; só sólidos |
| `*RESTART` | Recusado | depende do binário `.rin` do CCX; ver [historico/Fases/FASE_11d_saidas_restart.md](historico/Fases/FASE_11d_saidas_restart.md) |
| CFD e eletromagnetismo | Recusado | plano posterior (D3) |

### 4.4 BCs e cargas

| Carta | Situação | Limitações |
|---|---|---|
| `*BOUNDARY` | Sim | nó ou nset, valor prescrito, `OP`, `AMPLITUDE`; em 2D/CAX só DOFs 1–2 |
| `*CLOAD` | Sim | forças e momentos (cascas/vigas); em CAX é a força total na volta |
| `*DLOAD` | Sim | pressão P1..P6 (sólidos), P1–P4 (2D/CAX), GRAV, CENTRIF |
| `*DSLOAD` | Sim | pressão em `*SURFACE` de elementos; não uniforme (PNU etc.) recusado |
| `*SURFACE`, `*NSET`, `*ELSET`, `*INCLUDE`, `*HEADING` | Sim | `*NODE, INPUT=` recusado |
| `*AMPLITUDE` | Sim | `USER` recusado |
| `*EQUATION`, `*RIGID BODY` | Sim | estática linear (e modal/flambagem); conflito com DOF dependente recusado; `*RIGID BODY` com NLGEOM recusado |
| `*MPC` | Recusado | — |
| `*TIE` | Sim | linear, `POSITION TOLERANCE`, `ADJUST`; só sólidos |
| `*TEMPERATURE`, `*INITIAL CONDITIONS` | Parcial | `*INITIAL CONDITIONS` de temperatura, deslocamento e velocidade conforme a análise |
| `*COUPLING`, `*KINEMATIC`, `*DISTRIBUTING` | Recusado | — |

Saídas: `U`, `S`, `E`, `RF`, principais e von Mises; `NT`, `HFL`, `RFL` na térmica; `V` na dinâmica; `PEEQ` na plasticidade. Na estática linear de sólidos 3D também CENT, EVOL, THE, ENER e ELSE (ENER/ELSE só com um passo e sem vínculos lineares). Tensões de sólidos em média por célula (DG0). `*SECTION PRINT`, saídas de contato e `*RESTART` recusados.

### 4.5 Bugs, gaps e riscos

Não há bug conhecido aberto em `68b066d`. Os bugs listados na versão de novembro deste documento (entre eles `*HEAT TRANSFER` não lido) não aparecem mais no código atual. Ficam os gaps e riscos abaixo, tirados dos memoriais ([historico/Fases/](historico/Fases/)).

**Backlog por fase**

| Fase | Pendências |
|---|---|
| 1 | `OP=NEW` no meio do passo não remove cargas distribuídas escritas antes dele no mesmo passo; linhas de dados sob `*OUTPUT` descartadas sem erro no perfil genérico; números de linha após `*INCLUDE` referem-se ao deck expandido |
| 2 | `*MPC MEANROT`; malha só de molas |
| 3 | C3D15, C3D8R, C3D8I e malhas mistas |
| 4 | `*DISTRIBUTION` de orientação; saída nodal local com `GLOBAL=NO`; reações de `*BOUNDARY` local no sistema global |
| 5 | `*MASS`; participação translacional em C3D8 difere do CCX em alguns modos; fatores de flambagem do CCX que não aparecem |
| 6 | transiente sem `DIRECT` e DELTMX; radiação; tensões térmicas com vínculos lineares |
| 7 | `*DYNAMIC` explícito e automático; condição inicial não nula com vínculos; tensões não gravadas no VTU da dinâmica |
| 8 | PE/PEEQ por ponto de integração; VTK com incrementos internos; `*CONTROLS`; encruamento cinemático/combinado; plasticidade com NLGEOM; pressão seguidora; outros modelos hiperelásticos |
| 9 | contato SURFACE TO SURFACE; atrito; HARD/TABULAR; GAPUNI; contato com NLGEOM; saídas de contato |
| 10 | treliças T3D2/T3D3; OFFSET ≠ 0; casca composta; membranas; ligação casca–sólido; NLGEOM estrutural; `*TIE`/contato em cascas e vigas; tensões nos pontos da seção de viga |
| 11b | modal e flambagem 2D; material ortotrópico 2D |
| 11c | modal axissimétrico; extrapolação de tensões para a superfície; tensões por ponto de integração |
| 11d | `*RESTART`, `*SECTION PRINT` e saídas de contato encerram o plano como recusas D1 |

**Recusas D1 relevantes:** C3D8R, C3D8I, C3D15, malhas mistas, `*MPC`, `*MASS`, `*FRICTION`, `*RADIATE`, `*RESTART`, `*SECTION PRINT`, saídas de contato, CFD e eletromagnetismo. A lista completa está em `NOT_IMPLEMENTED_KEYWORDS` (`src/inp_capabilities.py`) e na matriz.

**Riscos**
- A imagem Docker depende da tag `dolfinx/dolfinx:stable`: reconstruir pode mudar a versão do DOLFINx (aconteceu na Avell com a 0.12). Usar a imagem `5c15383e90df`.
- S3 em malha grossa e S4 contra o CCX: ver 4.1.
- Execução serial: modelos muito grandes dependem de memória (LU) ou do CG+GAMG.
- O item do backlog da F11a sobre beamt4 foi resolvido na F11d.

### 4.6 Testes

A suíte tem **517 testes em 34 arquivos**, os 517 passaram na validação do deploy de 31/12/2026, na Nitro e na Avell. A lista completa está em [07_TESTES.md](07_TESTES.md).

| Categoria | Testes |
|---|---:|
| Base, parser e contrato por job | 45 |
| Perfil FC e verificação C3D4 | 50 |
| Elementos sólidos e cargas (11/2026) | 41 |
| Fases 0 e 1: validador estrito, densidade, unidades e estática completa | 82 |
| Fase 2: vínculos lineares e molas | 17 |
| Fase 3: sólidos 3D | 13 |
| Fases 4 e 4.1: materiais e coordenadas | 31 |
| Fase 5: modal e flambagem | 20 |
| Fase 6: térmica | 11 |
| Fase 7: dinâmica | 13 |
| Fase 8: NLGEOM e plasticidade | 25 |
| Fase 9: contato e TIE | 21 |
| Fase 10: cascas e vigas | 41 |
| Fase 11a: suíte oficial e correções da F10 | 36 |
| Fase 11b: estado plano CPS/CPE | 40 |
| Fase 11c: axissimétricos CAX | 14 |
| Fase 11d: saídas e `*RESTART` | 17 |
| **Total** | **517** |

**Placar do pacote oficial do CCX 2.23** (`tools/classify_ccx_suite.py`): **84 aprovados, 554 recusados, 0 falhas, 0 aceites silenciosos**.
**Exemplos 0011–0087:** **16 aprovados, 61 recusados**, 0 falhas, 0 aceites silenciosos (16/61).

Regressão de referência: exemplo 0001 com `u_max = 0.34241918876103955`.

---

## 6. Referências rápidas de commit (`dev`)

Commits conferidos com `git log`; todos são ancestrais de `origin/dev` em `68b066d`.

| Etapa | Commit na `dev` | Conteúdo |
|---|---|---|
| Arquitetura inicial | `cbdad63` | primeira versão deste documento (06/11/2026) |
| Base antes do plano de cartas | `4242805` | `main`/produção antes do deploy de 31/12/2026 |
| Densidade e unidades | `a8d7847` | `*DENSITY`, GRAV/CENTRIF, mm-N-t (D7/D8) |
| Fases 0 e 1 | `6ad8810` | validador estrito, `*SURFACE`, `*DSLOAD`, `*AMPLITUDE`, `*INCLUDE` |
| Fase 2 | `5071d30` (pendência em `f3c7274`) | `*EQUATION`, molas, `*RIGID BODY` |
| Fase 3 | `0be51ed` | C3D20, C3D20R, C3D6 |
| Fase 4 | `1f10178` | materiais ortotrópicos/anisotrópicos, `*ORIENTATION`, `*TRANSFORM` |
| Fase 4.1 | `9aa0a1f` | saída no sistema local |
| Fase 5 | `fb4cd44` | modal e flambagem |
| Fase 7 | `607bbbb` | dinâmica |
| Fase 6 | `6fc71e3` | térmica |
| Fase 8 | `b9e89b0` | NLGEOM e plasticidade |
| Fase 9 | `3e1e978` | contato e `*TIE` |
| Fase 10 | `1cbf031` | cascas e vigas |
| Fase 11a | `f8ee43c` | suíte oficial do CCX |
| Fase 11b | `fd270a5` | CPS/CPE |
| Fase 11c | `4c79030` | CAX |
| Fase 11d | `68b066d` | saídas CENT, EVOL, THE, ENER, ELSE; fim do plano |

As fases 6 e 7 foram integradas fora da ordem numérica (a 7 antes da 6).

---

## 7. Plataformas atuais

| | Nitro (DEV) | Avell (PROD) |
|---|---|---|
| Repositório Fenics-EDSS | `/mnt/MAIN/001_EDSS/GIT_PJR/FemEDSS/Fenics-EDSS`, branch `dev` em `68b066d` | `/home/valdir/000_VALDIR/00_CAE/FemEDSS/Fenics-EDSS`, branch `main` em `68b066d` |
| FemEDSS-app | `/mnt/MAIN/001_EDSS/GIT_PJR/FemEDSS/FemEDSS-app`, branch `dev` (`bb34f6a`), http://192.168.1.41:8020 | `/home/valdir/000_VALDIR/00_CAE/FemEDSS/FemEDSS-app`, branch `main` (`bb34f6a`), https://fem.edss.com.br |
| Montagem na app | repositório montado em `/fenics`; a app monta a árvore ao vivo, então mudanças no repositório valem na hora | repositório montado em `/fenics` |
| Jobs | container por job com o repositório em `/app` | container por job com o repositório em `/app` |
| Imagem do solver | `edss/fenicsx:dev` `5c15383e90df`, sem gmsh, desde 31/12/2026 10:45 | `edss/fenicsx:dev` `5c15383e90df`, sem gmsh, desde 31/12/2026 10:45 |
| Rollback da imagem | `edss/fenicsx:dev-gmsh-20261231` (`33180f8f7f1d`, com gmsh) | `edss/fenicsx:pre-prod-20261231b` (`33180f8f7f1d`, com gmsh); a antiga com DOLFINx 0.12 está guardada como `edss/fenicsx:pre-prod-20261231` (`8197ae6f62b4`) |
| CCX de referência | `ubuntu-calculix:condaforge-2.23` `708c39745b9c` | `ubuntu-calculix:condaforge-2.23` `708c39745b9c` |
| Deploy | — | só com autorização `#PROD#` do Valdir |

Conferido em 31/12/2026, somente leitura, nas duas máquinas. As informações da imagem do solver foram atualizadas após o deploy de 31/12/2026. O gmsh continua nas camadas herdadas da imagem atual; a imagem precisa ser consolidada antes de qualquer entrega a cliente.

---

## 8. Licenças

O código próprio da EDSS é proprietário: ver [LICENSE](../LICENSE). A lista completa dos componentes de terceiros, com fontes e obrigações, e a checklist de distribuição na infraestrutura do cliente estão em [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md). Os textos estão em [licenses/](../licenses/).

Levantamento feito em 31/12/2026 nos metadados dos pacotes e nos arquivos de licença dentro da imagem `33180f8f7f1d` e da imagem derivada dela, que é a atual `edss/fenicsx:dev` (`5c15383e90df`, sem gmsh, desde 31/12/2026 10:45), e da imagem `ubuntu-calculix:condaforge-2.23`.

| Componente | Versão na imagem | Licença encontrada | Onde se aplica |
|---|---|---|---|
| DOLFINx (`fenics-dolfinx`) | 0.11.0.post0 | LGPL-3.0-or-later | núcleo FEM usado por todos os módulos `src/` |
| FFCx (`fenics-ffcx`) | 0.11.0 | LGPL-3.0-or-later | compilação das formas |
| UFL (`fenics-ufl`) | 2026.1.0 | LGPL-3.0-or-later | formas variacionais |
| Basix (`fenics-basix`) | 0.11.0 | MIT | elementos de referência |
| PETSc, petsc4py | 3.25.1 | BSD-2-Clause | álgebra linear |
| SLEPc, slepc4py | 3.25.1 | BSD-2-Clause (arquivo `LICENSE.md` do SLEPc) | modal e flambagem |
| mpi4py | 4.1.2 | BSD-3-Clause | MPI |
| MPICH | 5.0.1 | licença permissiva do MPICH, estilo BSD (SPDX `mpich2`); o arquivo `COPYRIGHT` não está na imagem e foi obtido da tag oficial `v5.0.1`, em [licenses/MPICH-COPYRIGHT.txt](../licenses/MPICH-COPYRIGHT.txt) | MPI |
| numpy | 2.4.6 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | arrays |
| scipy | 1.17.1 | BSD (classificador "BSD License") | álgebra esparsa |
| pytest | 9.0.3 | MIT | só testes |
| gmsh | 4.15.2.dev1 | GPLv2+ (classificador) | removido em `edss/fenicsx:dev` (`5c15383e90df`); ainda presente nas camadas herdadas e nas imagens de rollback |
| Demais pacotes Python da imagem (matplotlib, ipython, numba etc.) | — | MIT, BSD, Apache, PSF, MPL-2.0, ISC conforme o pacote | ferramentas da imagem base, não importadas pelo solver |
| Ubuntu | 24.04.4 LTS | licenças próprias de cada pacote da distribuição | sistema base da imagem |
| CalculiX | 2.23 | GPL-2.0 (texto da GPL versão 2 no pacote conda-forge; metadado `GPL-2.0-or-later`) | só referência, processo externo |
| Exemplos do CalculiX (0011–0087) e parte das fixtures | 2.23 | GPL-2.0 | casos de teste e validação; ver [examples/LICENSE_CALCULIX_EXAMPLES.md](../examples/LICENSE_CALCULIX_EXAMPLES.md) |
| Repositório Fenics-EDSS | — | proprietária da EDSS ([LICENSE](../LICENSE), minuta pendente de revisão jurídica) | código EDSS |

**O que isso significa, em linguagem simples**

- **LGPL (DOLFINx, FFCx, UFL):** permite usar as bibliotecas num produto comercial. O Fenics-EDSS apenas importa essas bibliotecas e não as modifica nem as copia. Se um dia a EDSS distribuir a imagem ou um pacote com elas, precisa manter os avisos de licença e permitir que o usuário troque a biblioteca LGPL por outra versão (na prática, basta não impedir a substituição dentro da imagem). Como o código da EDSS fica fora da imagem e é montado em `/app`, ele não se mistura com essas bibliotecas.
- **MIT e BSD (Basix, PETSc, SLEPc, mpi4py, numpy, scipy) e a licença permissiva do MPICH:** exigem apenas manter o aviso de copyright e a licença quando se redistribui.
- **GPL do CalculiX:** o ccx roda como programa separado, em outra imagem, só para gerar resultados de referência. O solver do Fenics-EDSS não contém código do CalculiX nem se liga a ele; usa o formato de arquivo `.inp` e compara resultados. Por isso a GPL do CCX não se estende ao código da EDSS. Os decks de teste copiados da suíte do CalculiX permanecem no repositório com o aviso GPL-2.0. Se algum dia código do CCX for reaproveitado, a GPL passa a valer para esse código.
- **gmsh (GPLv2+):** o solver não o importa nem o chama, e ele foi removido da imagem atual `edss/fenicsx:dev` (`5c15383e90df`), desde 31/12/2026 10:45. As imagens de rollback são `edss/fenicsx:dev-gmsh-20261231` na Nitro e `edss/fenicsx:pre-prod-20261231b` na Avell, ambas com ID `33180f8f7f1d` (com gmsh). O gmsh continua nas camadas herdadas da imagem atual, que precisa ser consolidada antes de qualquer entrega a cliente; ver [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).
- **Código da EDSS:** proprietário. O uso, a cópia, a modificação e a distribuição dependem de contrato escrito com a EDSS, sem restringir os direitos dos componentes de terceiros ([LICENSE](../LICENSE)).
