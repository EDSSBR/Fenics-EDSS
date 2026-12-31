# Roadmap FeniCS-EDSS → equivalência com o CalculiX

**Data:** 3 de dezembro de 2026 (America/Sao_Paulo, UTC−3)  
**Autor:** Luiz (CAE specialist)  
**Pedido:** roadmap em fases, da Fase 0 (o que já roda) até a compatibilidade total com um `.inp` do CalculiX, com links de exemplos por fase (sem baixar; a Nitro está desligada).

Este documento mistura **fato verificado** (código, commits e links testados nesta data) e **proposta** (ordem das fases, esforço, critérios). Cada bloco deixa isso explícito.

---

## Como ler este documento

- **Fato verificado — código:** repositório `EDSSBR/Fenics-EDSS`, branches `main` e `dev` no commit `4242805` (21/11/2026), arquivo `src/inp_capabilities.py`. Confere com o registro do Alex (22/11/2026) a partir dos relatos do Mike de 21/11/2026, inclusive o `#PROD#` na Avell.
- **Fato verificado — links:** cada URL de `.inp` ou pacote abaixo respondeu **HTTP 200** em 3/12/2026 (America/Sao_Paulo), com leitura das keywords. O único candidato pedido no briefing que **não existe** é `beamhtbs.inp` (HTTP 404); o equivalente oficial é `beamhtbf.inp`.
- **Proposta:** recorte e ordem das Fases 1–10, esforço (P/M/G), tolerâncias de aceite sugeridas e pastas de destino.
- **Cópia da box defasada:** `/workspace/Fenics-EDSS` está no commit `ffc9336` (21/10/2026). Esse código **não** representa o que roda hoje. Não use essa cópia para julgar a Fase 0. A fonte atual está no GitHub (e, segundo o relato do Mike, na Nitro e na Avell em `4242805`). A Nitro não foi acessada nesta tarefa.

### Versão de referência do CalculiX

O FemEDSS compara com o **CalculiX 2.23** (`condaforge-2.23`). Os arquivos individuais abaixo foram lidos na tag oficial **`v2.24`** do repositório de Guido Dhondt (os nomes clássicos — `beam8f`, `beamp`, `achtelg`, etc. — existem também no pacote 2.23). Quando a Nitro ligar, o pacote a baixar para regressão contra o CCX instalado é o **2.23**.

| Pacote oficial | URL | Verificação em 3/12/2026 |
|----------------|-----|---------------------------|
| Testes CCX 2.23 (preferido) | https://www.dhondt.de/ccx_2.23.test.tar.bz2 | HTTP 200, 13 468 187 bytes, `application/x-bzip2`, Last-Modified 2/11/2025 |
| Testes CCX 2.24 (mais novo no site) | https://www.dhondt.de/ccx_2.24.test.tar.bz2 | HTTP 200, 13 614 733 bytes, Last-Modified 22/11/2026 |
| Índice dos testes (tag v2.24) | https://github.com/Dhondtguido/CalculiX/tree/v2.24/test | HTTP 200 |
| Site do autor | https://www.dhondt.de/ | HTTP 200 |

Links individuais usam a forma estável:

`https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/<arquivo>.inp`

(equivalente para leitura no navegador: `https://github.com/Dhondtguido/CalculiX/blob/v2.24/test/<arquivo>.inp`).

---

## Resumo

A solução FeniCS (perfil `fc` no FemEDSS-app, solver `cg-gamg` ou `lu`, unidades `mm-N-MPa-t-s`) **já cobre o núcleo de estática linear e não linear geométrica em sólidos C3D4/C3D8/C3D10**, com pressão de face, múltiplos materiais e passos, térmica estacionária, Neo-Hooke e St. Venant–Kirchhoff, e saídas U / von Mises / RF no padrão de impressão do CCX 2.23.

O que falta para um `.inp` genérico do CalculiX, em ordem de valor para o escritório (peso próprio, malhas de ordem superior, cascas/vigas, plasticidade, térmico acoplado, contato, vínculos e dinâmica), está nas Fases 1 a 10. A Fase 10 é a meta final: o mesmo deck que roda no CCX ou roda no FeniCS com o mesmo resultado, ou é recusado com erro explícito de “não implementado” — nunca com aproximação silenciosa (contrato já vigente no código atual).

### O que já roda (Fase 0, fato)

| Recurso | Situação em `4242805` |
|---------|------------------------|
| Elementos | `C3D4`, `C3D8`, `C3D10` (um tipo por malha; quadratura do CCX: 1 / 2×2×2 / 4 pontos) |
| Malha e conjuntos | `*NODE`, `*ELEMENT`, `*NSET`, `*ELSET`, `*SOLID SECTION` |
| Materiais | `*MATERIAL`, `*ELASTIC` isotrópico, `*CONDUCTIVITY`, `*HYPERELASTIC, NEO HOOKE` (C10, D1) |
| Cargas e apoios | `*BOUNDARY` (nó ou NSET, faixa de DOF, valor), `*CLOAD`, `*DLOAD` pressão `P1..P6` (C3D8) / `P1..P4` (C3D4/C3D10) |
| Passos | `*STEP` / `*END STEP` / `*STATIC` (vários passos; semântica de carga do CCX 2.23: repetição soma, passo novo substitui, `OP=NEW` limpa) |
| Térmica | `*HEAT TRANSFER, STEADY STATE` (DOF 11) |
| Não linear | NLGEOM no `*STEP` (no `*STATIC` o CCX ignora; o FeniCS faz o mesmo). `*HYPERELASTIC` liga NLGEOM no modelo. `*ELASTIC` + NLGEOM = St. Venant–Kirchhoff. CLOAD fixo (não seguidor). Incrementos do `*STATIC` no Newton. |
| Saídas | `*NODE FILE`, `*EL FILE`, `*NODE PRINT`, `*EL PRINT`, `*OUTPUT`; PVD/VTU/XDMF; RF = K·u nos DOFs prescritos (definição do CCX); com NLGEOM: tensão de Cauchy e Green-Lagrange; `node_print_totals` |
| Solvers (app) | `lu`, `cg-gamg` (rtol ≤ 1e−10), `auto` com `fenics.auto_lu_max_dofs = 500000` (decisão do Valdir; ainda em aberto se o limite deve cair) |
| Unidades / perfil | `mm-N-MPa-t-s`; perfil `fc` no YAML do job |
| Recusa honesta | `GRAV`, `CENTRIF`, outras formas de hiperelástico, `DLOAD` com NLGEOM, térmico transiente, `*PLASTIC`, contato, MPC/TIE, `*INCLUDE`, `*AMPLITUDE`, etc. — lista em `NOT_IMPLEMENTED_KEYWORDS` |

Exemplos internos 0001, 0004, 0005, 0006, 0007 e 0008 batem com o CCX 2.23 na precisão de impressão. O 0002 (DLOAD) e o 0003 (`beam_hyper`) também, depois dos passos 6 e 7 de 21/11. Nos nós 9 e 12 do `beam_hyper`: **Ux 4,56053 mm, Uy ±1,67442 mm, Uz −30,4632 mm**, VM 0,9715, RF 200 N — iguais ao CCX.

Rodas (resultados *candidatos*, relato do Mike, 21/11, código `4d9ff1c`, anterior ao C3D10/DLOAD/hiper): DEMO-RODAGEN-STATIC-02, 2 173 839 DOFs, `cg-gamg`, \|U\|máx 0,353107 vs 0,353108 (CCX), RF 5000, 3,6 min / 7,0 GiB; ALWHEEL-STATIC-02, 381 552 DOFs, `lu`, \|U\|máx 1,52464 vs 1,52463, RF 5000, 7 min / 7,8 GiB (`cg-gamg` forçado: mesmo resultado em 56 s).

### O que vem a seguir (proposta)

As fases seguintes priorizam o que desbloqueia casos reais do escritório e, ao mesmo tempo, os testes oficiais do CCX. Muitos decks oficiais de peso próprio, pressão em superfície e materiais usam **C3D20R**; por isso a Fase 1 (cargas que faltam) pode avançar primeiro em C3D4/C3D8/C3D10, e os decks oficiais passam a ser regressão plena na Fase 2.

---

## Visão geral das fases

| Fase | Objetivo (uma linha) | Tipo | Esforço | Dependências |
|------|----------------------|------|---------|--------------|
| 0 | Baseline: o que já roda em `4242805` (sólidos C3D4/8/10, estático, DLOAD pressão, térmica estacionária, Neo-Hooke/SVK, saídas U/VM/RF) | Fato | — | — |
| 1 | Cargas de corpo e de superfície que ainda faltam: `*DENSITY`, `GRAV`, `CENTRIF`, `*SURFACE`+`*DSLOAD`, `*AMPLITUDE` | Proposta | M | Fase 0 |
| 2 | Sólidos de ordem superior / integração reduzida e 2D: C3D20, C3D20R, C3D8R, prismas, CPS/CPE | Proposta | M | Fase 0 |
| 3 | Cascas e vigas: S3/S4/S8R, B31/B32, `*SHELL SECTION`, `*BEAM SECTION` | Proposta | G | Fases 0–2 (saídas e seções) |
| 4 | Materiais avançados: `*PLASTIC`, ortotrópico/anisotrópico, `*TRANSFORM`/`*ORIENTATION`, Ogden/Mooney-Rivlin | Proposta | G | Fase 0; C3D20R (Fase 2) para os testes oficiais |
| 5 | Térmico transiente e termo-mecânico: `*HEAT TRANSFER` transiente, `*TEMPERATURE`, `*EXPANSION`, `*FILM`/`*DFLUX` | Proposta | G | Fases 0 e 1 (`*DENSITY`, `*SPECIFIC HEAT`) |
| 6 | NLGEOM restante: pressão seguidora (`*DLOAD` com NLGEOM) e controles de incremento/`*TIME POINTS` | Proposta | M | Fases 0 e 1; idealmente Fase 2 para `beamnh.inp` |
| 7 | Contato: `*CONTACT PAIR`, `*SURFACE INTERACTION`, `*FRICTION` | Proposta | G | Fases 1 (`*SURFACE`) e 6 (NLGEOM) |
| 8 | Vínculos: `*EQUATION`, `*TIE`, `*RIGID BODY`, `*MPC`, `*COUPLING` | Proposta | G | Fase 0; `*SURFACE` da Fase 1 para `*TIE` |
| 9 | Modal, dinâmica e flambagem: `*FREQUENCY`, `*DYNAMIC`, `*MODAL DYNAMIC`, `*BUCKLE` | Proposta | G | Fases 1 (`*DENSITY`, `*AMPLITUDE`) |
| 10 | Compatibilidade total do `.inp`: `*INCLUDE`, GENERATE, malhas mistas, bateria oficial do CCX e recusa honesta do restante | Proposta | G | Todas as anteriores, como regressão |

Esforço: **P** = dias a cerca de duas semanas; **M** = algumas semanas; **G** = um ou mais ciclos (mês+), com risco de formulação.

**Critério de aceite transversal (proposta):** para cada exemplo da fase, rodar o mesmo deck no CCX 2.23 e no FeniCS e exigir, no mínimo:

- deslocamentos nodais na **precisão de impressão do CCX** (típicamente o último dígito de `*NODE PRINT` / `.dat`, ordem de 5×10⁻⁷ a 10⁻⁵ no \|U\|, como já usado nos exemplos 0001–0008 e no C3D10);
- von Mises (e tensões principais quando couber) no mesmo critério, nos pontos de integração do CCX;
- reações RF com equilíbrio (soma igual à carga aplicada, no sentido do CCX: força interna nos DOFs prescritos);
- se o deck usar um recurso ainda fora da fase, o FeniCS deve **recusar com mensagem clara**, nunca aproximar.

---

## Fase 0 — O que dá para rodar agora

**Tipo:** fato verificado (código `4242805` + relatos medidos de 21/11/2026).  
**Objetivo:** registrar a linha de base sobre a qual as fases seguintes se apoiam.

### Features / keywords

Implementadas (`IMPLEMENTED_KEYWORDS` / `IMPLEMENTED_ELEMENTS`):

`*NODE`, `*ELEMENT` (C3D4, C3D8, C3D10), `*NSET`, `*ELSET`, `*MATERIAL`, `*ELASTIC` (só isotrópico), `*CONDUCTIVITY`, `*SOLID SECTION`, `*BOUNDARY`, `*CLOAD`, `*DLOAD` (só `P1..P6`), `*STEP`, `*STATIC`, `*HYPERELASTIC` (só `NEO HOOKE`), `*HEAT TRANSFER, STEADY STATE`, `*END STEP`, `*NODE FILE`, `*EL FILE`, `*NODE PRINT`, `*EL PRINT`, `*OUTPUT`.

Lidas e ignoradas com motivo no manifesto: `*HEADING`, `*PHYSICAL CONSTANTS`, `*DENSITY` (massa ainda não entra sem GRAV/CENTRIF), `*EXPANSION` (só se não houver física térmica no mesmo deck).

NLGEOM **não** é um cartão isolado aceito (`*NLGEOM` sozinho está em “não implementado”); vale como parâmetro do `*STEP`, na semântica medida no CCX 2.23.

### Limitações conscientes (já com erro explícito)

Entre outras: `GRAV`/`CENTRIF`, `*DSLOAD`/`*SURFACE`/`*AMPLITUDE`/`*INCLUDE`, `*PLASTIC`, `*ORIENTATION`/`*TRANSFORM`, `*TEMPERATURE`/`*FILM`/`*DFLUX`, térmico transiente, `*CONTACT PAIR`, `*EQUATION`/`*TIE`/`*RIGID BODY`/`*MPC`, `*FREQUENCY`/`*DYNAMIC`/`*BUCKLE`, outras formas de `*HYPERELASTIC`, `*DLOAD` com NLGEOM, malha com tipos mistos, `*ELASTIC, TYPE≠ISO`.

### Critério de aceite (já demonstrado, não é proposta)

Exemplos 0001–0008 e `beam_hyper` contra CCX 2.23 na precisão de impressão; 137 testes do repositório no relato do Mike (Nitro e Avell). Rodas com diferença nodal máxima da ordem de 10⁻⁶ a 10⁻⁷.

### Riscos / pontos em aberto

- A documentação `docs/historico/Cards_INP_V1.md` no próprio repositório **está desatualizada** (ainda fala em DLOAD “aproximação” e data de 18/10). A fonte da verdade é `inp_capabilities.py`.
- Limite de 500 000 DOFs do `auto` (ALWHEEL caiu em `lu`).
- Revisão pendente do Luiz sobre a forma da energia Neo-Hooke e o SVK no `*ELASTIC` com NLGEOM (já listada no registro de 22/11).
- Cópia em `/workspace/Fenics-EDSS` (21/10) é anterior a tudo isso.

### Esforço e dependências

Não se aplica (baseline).

### Exemplos 0009 e 0010 (30/12/2026)

- 0009 - Beam_simple_supported: `beam_simple_supported.inp`, C3D8, preparado pelo Luiz. Timoshenko: flecha analítica de 0,76262 mm; CCX 2.23 com uz mínimo de −0,74257 mm no meio do vão (−2,6%) e max|u| de 7,519478e-01 mm.
- 0010 - Plata_with_hole: `plate_with_hole.inp`, C3D8, preparado pelo Luiz; deck e referências fora do repositório ([README](../../examples/0010%20-%20Plata_with_hole/README.md)). Heywood: Kt líquido de 2,512; σxx analítica de 314,0 MPa; CCX 2.23 com 317,9 MPa na borda do furo (+1,2%).
- Os dois decks originais corrigidos pelo Luiz rodam no Fenics-EDSS sem ajustes. Comparação Fenics-EDSS × CCX: [plano Agile](PLANO_AGILE_CARTAS_CCX.md), seção 11.

### Exemplos (links verificados HTTP 200)

| Arquivo | Link | Cobre |
|---------|------|--------|
| `beam_2elem.inp` (0001) | https://raw.githubusercontent.com/EDSSBR/Fenics-EDSS/424280588621cf8d9026144654df0dab0ea90ad2/examples/0001%20-%20Beam_2elem/beam_2elem.inp | C3D8, `*ELASTIC`, `*CLOAD`, `*BOUNDARY`, `*STATIC` — referência interna \|U\| = 0,342419, RF = 100 |
| `beam_dload.inp` (0002) | https://raw.githubusercontent.com/EDSSBR/Fenics-EDSS/424280588621cf8d9026144654df0dab0ea90ad2/examples/0002%20-%20Beam_dload/beam_dload.inp | `*DLOAD` P1, dois materiais, `*NSET`/`*ELSET` — \|U\| = 0,0276587, VM = 433,309, RF = 10 |
| `beam_hyper.inp` (0003) | https://raw.githubusercontent.com/EDSSBR/Fenics-EDSS/424280588621cf8d9026144654df0dab0ea90ad2/examples/0003%20-%20Beam_hyper/beam_hyper.inp | `*HYPERELASTIC, NEO HOOKE`, `*STATIC, NLGEOM`, `*CLOAD` — Uz −30,4632 mm nos nós 9/12 |
| `beam_multistep.inp` (0005) | https://raw.githubusercontent.com/EDSSBR/Fenics-EDSS/424280588621cf8d9026144654df0dab0ea90ad2/examples/0005%20-%20Beam_multistep/beam_multistep.inp | Dois `*STEP` com `*CLOAD` diferentes |
| `beam_thermal.inp` (0007) | https://raw.githubusercontent.com/EDSSBR/Fenics-EDSS/424280588621cf8d9026144654df0dab0ea90ad2/examples/0007%20-%20Beam_thermal/beam_thermal.inp | `*HEAT TRANSFER, STEADY STATE`, `*CONDUCTIVITY`, `*BOUNDARY` DOF 11 |
| `simple_beam.inp` (0008) | https://raw.githubusercontent.com/EDSSBR/Fenics-EDSS/424280588621cf8d9026144654df0dab0ea90ad2/examples/0008%20-%20%20Simple_beam/simple_beam.inp | Viga C3D8 um pouco mais longa; \|U\| = 0,655085 |
| `beam8p.inp` (oficial CCX) | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beam8p.inp | Viga em balanço, C3D8, `*CLOAD` — teste oficial correspondente à Fase 0 (já deveria passar ou ficar muito perto, depois de conferir conjuntos e impressão) |
| `beam10p.inp` (oficial CCX) | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beam10p.inp | Mesma família, **C3D10** |
| `beamnh.inp` (oficial CCX) | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beamnh.inp | Neo-Hooke oficial; atenção: é **C3D20R** e tem `*DLOAD` com NLGEOM — hoje deve ser **recusado** (DLOAD seguidor + elemento não implementado). Serve de marco, não de aceite da Fase 0. |

Pasta destino sugerida (já existente no repo): `examples/0001 - Beam_2elem/` … `examples/0008 -  Simple_beam/`. Os oficiais, quando a Nitro ligar: `examples/fase0-ccx-refs/`.

---

## Fase 1 — Cargas de corpo, superfície nomeada e histórico

**Tipo:** proposta.  
**Objetivo:** fechar as cargas mecânicas estáticas que o escritório mais usa e que hoje saem com “não implementado”: peso próprio, centrífuga, pressão em `*SURFACE` e amplitudes.

### Features / keywords

- `*DENSITY` passa a entrar no cálculo (hoje é ignorado).
- `*DLOAD` tipos `GRAV` e `CENTRIF`.
- `*SURFACE` + `*DSLOAD` (pressão em superfície nomeada, não só face P do ELSET).
- `*AMPLITUDE` e parâmetro `AMPLITUDE=` em `*CLOAD`/`*BOUNDARY`/`*STEP` (hoje `AMPLITUDE` no cartão de carga é recusado).

### Critério de aceite (proposta)

Mesmo deck no CCX 2.23: \|U\|, VM e RF na precisão de impressão; para GRAV/CENTRIF, conferir também o resultante (peso / força centrífuga integrada). Implementação primeiro em C3D4/C3D8/C3D10 (Fase 0); os oficiais em C3D20R ficam como regressão da Fase 2, ou como recusa honesta até lá.

### Riscos

- Os três melhores testes oficiais de GRAV, CENTRIF e DSLOAD são **C3D20R**. Sem a Fase 2, não fecham 1:1 com o `.dat.ref`.
- `CENTRIF` exige eixo, ponto e ω² bem definidos, e unidades consistentes (`t`, `mm`, `s`).
- `AMPLITUDE=RAMP` no `*STEP` (caso `beamp2.inp`) convive com NLGEOM no primeiro passo — o deck oficial não é um caso linear puro.

### Esforço e dependências

**M.** Depende da Fase 0. Independente da Fase 2 no código (C3D8/C3D10), dependente dela para os refs oficiais.

### Exemplos (links verificados HTTP 200)

| Arquivo | Link | Cobre |
|---------|------|--------|
| `achtelg.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/achtelg.inp | Cubo, objetivo oficial **gravity load**: `*DENSITY`, `*DLOAD` **GRAV**, C3D20R, `*STATIC` |
| `achtelc.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/achtelc.inp | Mesma família, objetivo **centrifugal forces**: `*DLOAD` **CENTRIF**, `*DENSITY`, C3D20R |
| `beamd3.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beamd3.inp | Viga em tração, objetivo **distributed loads**: `*SURFACE`, `*DSLOAD`, C3D20R |
| `beamp2.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beamp2.inp | Objetivo oficial **AMPLITUDE=RAMP** no `*STEP` (há também um passo com `nlgeom`) |
| `beamptrans.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beamptrans.inp | Cartão `*AMPLITUDE` de verdade, mais `*TRANSFORM` e `*CLOAD` (o `*TRANSFORM` é da Fase 4; o arquivo já serve para o histórico de carga) |
| `cube2.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/cube2.inp | Dois cubos, **different gravity forces**, mas é `*DYNAMIC` — só como referência; aceite da Fase 1 é estático |

Pasta destino sugerida: `examples/fase1-cargas-corpo-superficie/`.

---

## Fase 2 — Sólidos de ordem superior, integração reduzida e 2D

**Tipo:** proposta.  
**Objetivo:** abrir C3D20 / C3D20R / C3D8R (e, em seguida, prismas e estado plano), que são o grosso da suíte oficial do CCX e melhoram a flexão em malhas mais grossas.

### Features / keywords

- `*ELEMENT, TYPE=C3D20`, `C3D20R`, `C3D8R`; depois `C3D15`/`C3D6` se fizer sentido.
- 2D: `CPS4`/`CPS8`/`CPS8R`, `CPE4`/`CPE8` (e tríangulos se aparecerem em decks reais).
- Reordenação de nós e quadratura iguais às do CCX (já há precedente no C3D8/C3D10).
- Ainda um tipo por malha, a menos que a Fase 10 antecipe malhas mistas.

### Critério de aceite (proposta)

`beam20p.inp` e `beamp.inp` (C3D20 / C3D20R) e `planestress.inp` (CPS8R) contra o `.dat.ref` do CCX 2.23, na precisão de impressão. Reabrir `achtelg`/`achtelc`/`beamd3` se a Fase 1 já estiver feita.

### Riscos

- Integração reduzida (modos de hora, estabilização) é a parte delicada.
- Numeração de nós do C3D20 no CCX vs. Basix/DOLFINx — fonte clássica de erro silencioso; exige patch test (o precedente T0/T2 do perfil FC ajuda).
- **C3D8R:** não foi encontrado um `.inp` oficial com esse nome. Quando a Nitro ligar, filtrar `TYPE=C3D8R` dentro de `ccx_2.23.test.tar.bz2`. Até lá: *não encontrado* um link individual verificado.

### Esforço e dependências

**M** (C3D20/C3D20R); **G** se entrar estabilização de C3D8R e vários 2D de uma vez. Depende da Fase 0.

### Exemplos (links verificados HTTP 200)

| Arquivo | Link | Cobre |
|---------|------|--------|
| `beam20p.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beam20p.inp | Objetivo oficial: **element type C3D20**, viga em cisalhamento, `*CLOAD`, `*STATIC` |
| `beamp.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beamp.inp | C3D20R, forças de cisalhamento, `*SECTION PRINT` / `*SURFACE` — o “hello world” da suíte oficial |
| `planestress.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/planestress.inp | Objetivo oficial: **CPS8R**, `*DLOAD` P2, `*STATIC` |

Pasta destino sugerida: `examples/fase2-solidos-2d/`.

---

## Fase 3 — Cascas e vigas

**Tipo:** proposta.  
**Objetivo:** atender componentes de chapa e longarina sem solidificar tudo — S3/S4/S8/S8R e B31/B32, com `*SHELL SECTION` e `*BEAM SECTION`.

### Features / keywords

- `*ELEMENT` tipos S3, S4, S6, S8, S8R, B31, B32, B32R (priorizar S4/S8R e B31/B32, os mais usados).
- `*SHELL SECTION`, `*BEAM SECTION` (SECTION=RECT e, depois, GENERAL).
- Espessura nodal, offset e eixos locais, na medida em que os testes oficiais exigirem.

### Critério de aceite (proposta)

`shell1.inp` e `beammix.inp` contra o CCX 2.23 (U e S; rotação em vigas). O exemplo `b32.inp` do repositório CalculiX-Examples também exerce `*INCLUDE` (Fase 10); na Fase 3 pode-se colapsar os includes num único deck para o aceite do elemento.

### Riscos

No CCX, várias cascas/vigas são **expandidas internamente para sólidos** (B32 → C3D20R). Reproduzir essa semântica no FeniCS ou formular casca/viga nativa é uma decisão de arquitetura — risco alto, esforço **G**.

### Esforço e dependências

**G.** Depende das Fases 0–2 (especialmente se a estratégia for expansão para C3D20R).

### Exemplos (links verificados HTTP 200)

| Arquivo | Link | Cobre |
|---------|------|--------|
| `shell1.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/shell1.inp | Objetivo: **S8R**, espessura nodal, gradiente de temperatura (`*SHELL SECTION`, `*EXPANSION`, `*TEMPERATURE` — parte térmica é da Fase 5) |
| `beammix.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beammix.inp | Objetivo: **B32**, offset e seções; `*BEAM SECTION`, `*CLOAD`, `*STATIC` |
| `b32.inp` (CalculiX-Examples) | https://raw.githubusercontent.com/calculix/CalculiX-Examples/master/Test/BeamSections/b32.inp | B32 + `*INCLUDE` (`b32.msh`, `fixb32.nam`, `loadb32.nam`), `*BEAM SECTION, SECTION=RECT`, `*NODE FILE`, `*EL FILE` |

Pasta destino sugerida: `examples/fase3-cascas-vigas/`. Junto do `b32.inp` é preciso baixar também os três includes do mesmo diretório: https://github.com/calculix/CalculiX-Examples/tree/master/Test/BeamSections

---

## Fase 4 — Materiais avançados

**Tipo:** proposta.  
**Objetivo:** plasticidade metálica, elasticidade ortotrópica/anisotrópica e as outras hiperelasticidades que o CCX oferece — o passo natural depois do Neo-Hooke já validado.

### Features / keywords

- `*PLASTIC` (encruamento isotrópico primeiro; depois cinemático / combinado).
- `*ELASTIC, TYPE=ORTHOTROPIC` e `TYPE=ANISOTROPIC`.
- `*TRANSFORM` e, se aparecer em decks reais, `*ORIENTATION`.
- `*HYPERELASTIC` Ogden e Mooney-Rivlin (hoje recusados por nome).

### Critério de aceite (proposta)

U e tensões (e força de reação) vs. CCX 2.23 nos decks abaixo, na precisão de impressão; em plasticidade, também a curva carga–deslocamento nos incrementos.

### Riscos

Plasticidade + NLGEOM + incrementos automáticos é numericamente sensível (o próprio CCX, no relato do Mike, pode parar ~2×10⁻³ antes do equilíbrio com a tolerância padrão). Ortotrópico sem `*ORIENTATION` usa os eixos globais — conferir bem. **`*ORIENTATION`:** não foi encontrado um `.inp` oficial com esse nome (`orient.inp` etc. deram 404). Quando a Nitro ligar, procurar `*ORIENTATION` dentro do pacote 2.23.

### Esforço e dependências

**G.** Depende da Fase 0; os refs oficiais são C3D20R (Fase 2).

### Exemplos (links verificados HTTP 200)

| Arquivo | Link | Cobre |
|---------|------|--------|
| `beampd.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beampd.inp | Objetivo: **plasticity with kinematic hardening**; `*PLASTIC`, deslocamentos prescritos, C3D20R |
| `beamog.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beamog.inp | Objetivo: **Ogden (N=1)** em tração; `*HYPERELASTIC` |
| `aniso.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/aniso.inp | Objetivo: **fully anisotropic material**; `*ELASTIC, TYPE=ANISOTROPIC` |
| `beampo1.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beampo1.inp | Objetivo: **orthotropic material**; `*ELASTIC, TYPE=ORTHOTROPIC` |
| `beamptrans.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beamptrans.inp | `*TRANSFORM`, `*AMPLITUDE`, `*CLOAD`, C3D20R |

Pasta destino sugerida: `examples/fase4-materiais/`.

---

## Fase 5 — Térmico transiente e termo-mecânico

**Tipo:** proposta.  
**Objetivo:** sair da condução estacionária (já na Fase 0) para transiente, fluxos, filme e dilatação térmica acoplada ao estático.

### Features / keywords

- `*HEAT TRANSFER` transiente (hoje só `STEADY STATE`).
- `*SPECIFIC HEAT`, `*DENSITY` (capacidade térmica).
- `*DFLUX`, `*CFLUX`, `*FILM` (depois `*RADIATE`, se necessário).
- `*INITIAL CONDITIONS`, `*TEMPERATURE`.
- `*EXPANSION` em passo mecânico com campo de temperatura (acoplamento; hoje essa combinação é recusada).
- Mais adiante: `*COUPLED TEMPERATURE-DISPLACEMENT` (pode ficar para um incremento desta mesma fase ou para depois).

### Critério de aceite (proposta)

Campo T (mín/máx e nós de interface) e, nos casos acoplados, U e σ vs. CCX 2.23. Em transiente, comparar também instantes intermediários gravados.

### Riscos

Acoplamento forte vs. transferido (temperatura prescrita depois estática) são problemas diferentes; convém fechar o transferido primeiro (`beam8t`, `beamnlt`) e só então filme/rede de fluido (`beamhtfc` mistura *FILM* com elementos de rede — provavelmente grande demais para o primeiro corte).

`beamhtbs.inp` **não existe** na suíte oficial (404). O teste de body flux é `beamhtbf.inp`.

### Esforço e dependências

**G.** Depende das Fases 0 e 1 (`*DENSITY`).

### Exemplos (links verificados HTTP 200)

| Arquivo | Link | Cobre |
|---------|------|--------|
| `beam8t.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beam8t.inp | Viga C3D8 aquecida, dois materiais: `*EXPANSION`, `*INITIAL CONDITIONS`, `*TEMPERATURE`, `*STATIC` — termo-mecânico transferido, já no elemento da Fase 0 |
| `beamhtbf.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beamhtbf.inp | Objetivo: **heat transfer: body heating (BF)**; `*HEAT TRANSFER`, `*DFLUX`, `*CONDUCTIVITY`, `*SPECIFIC HEAT`, `*EXPANSION` |
| `beamnlt.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beamnlt.inp | Objetivo: temperatura + **NLGEOM**; `*EXPANSION`, `*TEMPERATURE`, `*STATIC` |
| `beamhtfc.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beamhtfc.inp | Objetivo: **forced convection** + `*FILM` + `*CFLUX` (e rede de fluido — recorte avançado) |

Pasta destino sugerida: `examples/fase5-termico-acoplado/`.

---

## Fase 6 — NLGEOM restante (carga seguidora e controles)

**Tipo:** proposta.  
**Objetivo:** completar o não linear geométrico: pressão que acompanha a deformação (`*DLOAD`/`*DSLOAD` com NLGEOM) e os controles de incremento ainda não espelhados.

### Features / keywords

- `*DLOAD` / `*DSLOAD` em passo com NLGEOM (pressão seguidora; hoje recusado de propósito).
- `*TIME POINTS` e refinamentos do `*STATIC` (DIRECT, corte/aumento de incremento — parte disso já existe no Newton da Fase 0; fechar paridade com o CCX).

### Critério de aceite (proposta)

`beamnlp.inp` (cisalhamento, `*STEP,NLGEOM`, `*CLOAD` — a parte SVK já deveria estar próxima da Fase 0, em C3D20R depois da Fase 2) e `beamnh.inp` (Neo-Hooke **com `*DLOAD`**, o caso seguidor) contra o CCX 2.23.

### Riscos

Pressão seguidora muda o residual e a jacobiana (contribuição de carga). É o ponto que, se for aproximado, quebra o contrato de “nada silencioso”.

### Esforço e dependências

**M**, se a Fase 0 do Newton e a Fase 1 da superfície já estiverem sólidas. Depende delas; `beamnh`/`beamnlp` oficiais pedem a Fase 2 (C3D20R). Um gêmeo C3D8 do `beam_hyper` com `*DLOAD` (em vez de CLOAD) pode aceitar a feature antes.

### Exemplos (links verificados HTTP 200)

| Arquivo | Link | Cobre |
|---------|------|--------|
| `beamnlp.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beamnlp.inp | Objetivo: **geometrically nonlinear calculation**; `*STEP,NLGEOM`, `*CLOAD`, C3D20R |
| `beamnlptp.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beamnlptp.inp | Mesmo problema com `*TIME POINTS` |
| `beamnh.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beamnh.inp | Neo-Hooke + `*STEP,NLGEOM` + `*DLOAD` P2 — pressão em passo não linear |

Pasta destino sugerida: `examples/fase6-nlgeom-seguidora/`.

---

## Fase 7 — Contato

**Tipo:** proposta.  
**Objetivo:** contato par-a-par com e sem atrito, o recurso que mais aparece em montagens e que hoje está inteiro fora do solver.

### Features / keywords

- `*SURFACE` (já na Fase 1), `*CONTACT PAIR`, `*SURFACE INTERACTION`, `*SURFACE BEHAVIOR`, `*FRICTION`.
- Começar por contato de penalidade sem atrito; depois atrito e, se necessário, mortar (há `contact4_mortar.inp` na suíte, não listado como aceite inicial).

### Critério de aceite (proposta)

`contact1.inp` e `beamcontact.inp`: U, pressão de contato e RF vs. CCX 2.23. Equilíbrio global das reações é obrigatório.

### Riscos

**G**, com folga. Convergência, linearização, pares tet × hex, ajustes de gap. É a fase de maior risco numérico depois da dinâmica explícita.

### Esforço e dependências

**G.** Depende das Fases 1 (`*SURFACE`) e, na prática, 6 (NLGEOM).

### Exemplos (links verificados HTTP 200)

| Arquivo | Link | Cobre |
|---------|------|--------|
| `contact1.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/contact1.inp | Objetivo: **contact**; dois cubos, C3D8 (elemento já da Fase 0), `*CONTACT PAIR`, `*SURFACE`, `*EQUATION` (uma parte dos vínculos pode ficar para a Fase 8 — se o deck não rodar sem `*EQUATION`, usar `beamcontact` primeiro ou aceitar os dois juntos) |
| `beamcontact.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beamcontact.inp | Objetivo: **contact**; viga entre duas placas, C3D20R + C3D8, `*CONTACT PAIR`, `*SURFACE`, `*CLOAD` |

Pasta destino sugerida: `examples/fase7-contato/`.

---

## Fase 8 — Vínculos: equação, tie, corpo rígido e MPC

**Tipo:** proposta.  
**Objetivo:** amarrar peças e impor relações entre DOFs sem contato — o outro caminho das montagens.

### Features / keywords

- `*EQUATION` (inclusive com NSET, recurso do CCX 2.23: `beamequset.inp`).
- `*TIE`.
- `*RIGID BODY`.
- `*MPC` (tipo BEAM, etc.).
- Depois: `*COUPLING` / `*KINEMATIC` / `*DISTRIBUTING` (há uma família `coupling*.inp`).

### Critério de aceite (proposta)

U e RF vs. CCX 2.23 em `achtel2`, `beamequset`, `beamptied1` e `beamrb`. Em `*EQUATION`, o DOF dependente não pode “vazar” reação no sentido errado (há `beampdepmpc.inp` na suíte para força em nó dependente — útil como teste extra).

### Riscos

A semântica de nós mestres/escravos e a transformação em grandes rotações (`*RIGID BODY` com NLGEOM) são traiçoeiras. `beamequset` exige CCX ≥ 2.23.

### Esforço e dependências

**G.** Depende da Fase 0; `*TIE` depende de `*SURFACE` (Fase 1).

### Exemplos (links verificados HTTP 200)

| Arquivo | Link | Cobre |
|---------|------|--------|
| `achtel2.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/achtel2.inp | Objetivo: **equations with 2 terms**; `*EQUATION`, C3D20R |
| `beamequset.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beamequset.inp | Objetivo: **`*EQUATION` involving a set** (NSET) — feature 2.23 |
| `beamptied1.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beamptied1.inp | Objetivo: **tied contact for a nodal slave surface**; `*TIE`, `*SURFACE` |
| `beamrb.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beamrb.inp | Objetivo: **rigid body option (rotation)**; `*RIGID BODY` |
| `beammpc.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beammpc.inp | Objetivo: **BEAM mpc**; `*MPC` |

Pasta destino sugerida: `examples/fase8-vinculos/`.

---

## Fase 9 — Modal, dinâmica e flambagem

**Tipo:** proposta.  
**Objetivo:** frequências naturais, resposta transiente e carga crítica — o que falta para deixar de ser “só estático”.

### Features / keywords

- `*FREQUENCY` (autovalores, participação).
- `*BUCKLE`.
- `*DYNAMIC` (implícito primeiro) e `*MODAL DYNAMIC`.
- `*DAMPING` / `*AMPLITUDE` no tempo.
- `*STEADY STATE DYNAMICS` pode ficar para um incremento posterior.

### Critério de aceite (proposta)

`beam8f.inp`: as 10 primeiras frequências vs. CCX 2.23 (o manual e relatos de terceiros falam em erro relativo típico &lt; 10⁻⁴; sugerimos exigir pelo menos 4 dígitos nas mais baixas). `beam8b.inp`: fatores de carga de flambagem. `beamdy1.inp`: histórico U(t) nos nós de interesse.

### Riscos

**G.** Autovalor esparso, massa consistente vs. lumped, amortecimento, passo de tempo, condições iniciais. `beamdy1` mistura `*FREQUENCY` e `*MODAL DYNAMIC`. Flambagem pede rigidez geométrica correta (liga com a Fase 6).

### Esforço e dependências

**G.** Depende da Fase 1 (`*DENSITY`, `*AMPLITUDE`). `beam8f` e `beam8b` já são C3D8 (Fase 0).

### Exemplos (links verificados HTTP 200)

| Arquivo | Link | Cobre |
|---------|------|--------|
| `beam8f.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beam8f.inp | Objetivo: **eigenfrequencies and eigenmodes with C3D8**; `*FREQUENCY`, `*DENSITY` |
| `beam8b.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beam8b.inp | Objetivo: **`*BUCKLE` com C3D8** (o par `beamb.inp` faz o mesmo em C3D20R: https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beamb.inp) |
| `beamdy1.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beamdy1.inp | Objetivo: **dynamic response to a constant impact; no damping**; `*AMPLITUDE`, `*FREQUENCY`, `*MODAL DYNAMIC`, C3D20R |

Pasta destino sugerida: `examples/fase9-dinamica-modal/`.

---

## Fase 10 — Compatibilidade total com um input do CalculiX

**Tipo:** proposta (meta final).  
**Objetivo:** qualquer `.inp` que o CCX 2.23 aceite ou roda no FeniCS com o mesmo resultado (nas features já implementadas), ou é rejeitado com erro explícito, cartão a cartão. O parser cobre a linguagem do deck: `*INCLUDE`, conjuntos `GENERATE`, malhas mistas, e a suíte oficial vira bateria de regressão.

### Features / keywords

- `*INCLUDE`.
- `*NSET`/`*ELSET` com `GENERATE` e união de conjuntos (`beamp2stage.inp`: set definido por dois `*NSET`).
- Tipos de elemento mistos na mesma malha (hoje recusado).
- Demais cartões da lista `NOT_IMPLEMENTED_KEYWORDS` que ainda restarem: ou implementados, ou recusados com mensagem que cita o cartão e a linha.
- Saídas completas (`*EL PRINT, GLOBAL=YES`, `COORD`, `ERR`, `*SECTION PRINT` como em `beamp.inp`).
- Rodar a bateria `compare` do pacote oficial (ou um subset estrutural, sem fluidos) e classificar cada deck: passa / recusa honesta / falha.

### Critério de aceite (proposta)

1. O pacote `ccx_2.23.test.tar.bz2` é a referência. Todo `.inp` estrutural ou passa no critério de precisão já usado, ou termina com “não implementado” e lista o motivo — zero crashes e zero aproximações.
2. Um deck real do escritório com `*INCLUDE` (e o `b32.inp` do CalculiX-Examples) roda sem colagem manual.
3. Não há keyword reconhecida pelo CCX 2.23 que o FeniCS engula em silêncio.

### Riscos

É um programa, não um sprint: a suíte oficial tem centenas de decks (fluidos, otimização, submodelo, eletromagnetismo, etc.). A meta “total” deve admitir um inventário público do que está fora do escopo EDSS (CFD, hidráulica, eletromagnetismo) e permanece em recusa honesta.

### Esforço e dependências

**G**, contínuo. Depende de todas as fases anteriores como regressão.

### Exemplos (links verificados HTTP 200)

| Arquivo | Link | Cobre |
|---------|------|--------|
| Pacote oficial 2.23 | https://www.dhondt.de/ccx_2.23.test.tar.bz2 | Bateria completa (`.inp` + `.dat.ref` / `.frd.ref`) — **este é o artefato a baixar na Nitro** |
| `b32.inp` + includes | https://raw.githubusercontent.com/calculix/CalculiX-Examples/master/Test/BeamSections/b32.inp | `*INCLUDE` de malha, apoios e carga |
| `beamp2stage.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beamp2stage.inp | Objetivo: **set defined by two `*NSET` cards** |
| `beamidset.inp` | https://raw.githubusercontent.com/Dhondtguido/CalculiX/v2.24/test/beamidset.inp | Objetivo: **element set and node set with the same name** |

Pasta destino sugerida: `examples/fase10-parser-suite/` para os casos-pontuais, e `examples/ccx-test-2.23/` para o pacote oficial descompactado (não versionar o tar inteiro no Git se for pesado demais; guardar o link e um manifesto dos decks classificados).

---

## Exemplos a baixar quando a Nitro ligar

Não baixar nada agora. Quando a Nitro estiver ligada, sugerida esta ordem:

1. Baixar o pacote da suíte com a qual o FemEDSS compara:

   ```bash
   # destino sugerido (Nitro, repo Fenics-EDSS)
   mkdir -p examples/ccx-test-2.23
   curl -L -o examples/ccx-test-2.23/ccx_2.23.test.tar.bz2 \
     https://www.dhondt.de/ccx_2.23.test.tar.bz2
   tar -xjf examples/ccx-test-2.23/ccx_2.23.test.tar.bz2 -C examples/ccx-test-2.23
   ```

   Opcional, só para conferência com a tag mais nova: https://www.dhondt.de/ccx_2.24.test.tar.bz2

2. Copiar (ou ligar com links simbólicos) os arquivos pontuais para as pastas de fase, a partir do pacote **ou** dos raw já verificados:

| Fase | Pasta destino sugerida | Arquivos |
|------|------------------------|----------|
| 0 | `examples/fase0-ccx-refs/` | `beam8p.inp`, `beam10p.inp` (e o `.dat.ref`). Os 0001–0008 já estão no repo. `beamnh.inp` só como marco de recusa. |
| 1 | `examples/fase1-cargas-corpo-superficie/` | `achtelg.inp`, `achtelc.inp`, `beamd3.inp`, `beamp2.inp`, `beamptrans.inp` |
| 2 | `examples/fase2-solidos-2d/` | `beam20p.inp`, `beamp.inp`, `planestress.inp` + filtrar `TYPE=C3D8R` no pacote |
| 3 | `examples/fase3-cascas-vigas/` | `shell1.inp`, `beammix.inp`, e de https://github.com/calculix/CalculiX-Examples/tree/master/Test/BeamSections o `b32.inp` + `b32.msh` + `fixb32.nam` + `loadb32.nam` |
| 4 | `examples/fase4-materiais/` | `beampd.inp`, `beamog.inp`, `aniso.inp`, `beampo1.inp`, `beamptrans.inp`; procurar `*ORIENTATION` no pacote |
| 5 | `examples/fase5-termico-acoplado/` | `beam8t.inp`, `beamhtbf.inp`, `beamnlt.inp`, `beamhtfc.inp` — **não** procurar `beamhtbs.inp` (não existe) |
| 6 | `examples/fase6-nlgeom-seguidora/` | `beamnlp.inp`, `beamnlptp.inp`, `beamnh.inp` |
| 7 | `examples/fase7-contato/` | `contact1.inp`, `beamcontact.inp` |
| 8 | `examples/fase8-vinculos/` | `achtel2.inp`, `beamequset.inp`, `beamptied1.inp`, `beamrb.inp`, `beammpc.inp` |
| 9 | `examples/fase9-dinamica-modal/` | `beam8f.inp`, `beam8b.inp`, `beamb.inp`, `beamdy1.inp` |
| 10 | `examples/fase10-parser-suite/` e `examples/ccx-test-2.23/` | pacote completo + `b32.inp` (includes) + `beamp2stage.inp` + `beamidset.inp` |

3. Não commitar segredos, tokens nem saídas de `env`/`docker inspect` nos logs dessas baixas. Os `.inp` oficiais não carregam credenciais.

---

## Fontes e método (fato)

- Código e capacidade atuais: https://github.com/EDSSBR/Fenics-EDSS/blob/424280588621cf8d9026144654df0dab0ea90ad2/src/inp_capabilities.py  
  Commit de produção citado: https://github.com/EDSSBR/Fenics-EDSS/commit/424280588621cf8d9026144654df0dab0ea90ad2
- Integração do app (perfil `fc`, `cg-gamg`/`lu`, rtol ≤ 1e−10, unidades `mm-N-MPa-t-s`, `resources.memory_gb` / `cpus` / `timeout_s`): `solver_config.py` e `app/static/solver-configs/exemplo-fenics.yaml` no FemEDSS-app (cópia na box).
- Registro das medições de 21/11/2026 (exemplos 0001–0008, rodas, C3D10, DLOAD, hiperelástico, `#PROD#`): nota do Alex em `docs-alex-20261122/secao-fenics-generico-2026-11-21.md` (o Alex não refez as medições; os números são os relatados pelo Mike).
- Suíte oficial: https://www.dhondt.de/ e https://github.com/Dhondtguido/CalculiX (tag `v2.24`).
- Exemplos comunitários com `*INCLUDE`: https://github.com/calculix/CalculiX-Examples
- Cópia local defasada, **não usada como Fase 0:** `/workspace/Fenics-EDSS` @ `ffc9336` (21/10/2026).

**O que esta tarefa não fez:** não ligou a Nitro, não baixou os `.inp` para a pasta de exemplos do repositório, não rodou o solver, não alterou código e não enviou mensagem a ninguém.
