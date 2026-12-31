# Fase 1 — Estática Completa (Memorial)

**Data:** 30/12/2026 (America/Sao_Paulo, UTC-3)  
**Branch:** `dev` (sobre `25c6091`; `GRAV`/`CENTRIF` já commitados em `a8d7847`; `*SURFACE`, `*DSLOAD`, `*AMPLITUDE` e `*INCLUDE` aprovados com ressalvas pelo Luiz em 30/12/2026 e corrigidos conforme a seção 7)  
**Plano de referência:** `docs/historico/PLANO_AGILE_CARTAS_CCX.md` v1.0

---

## 1. O que foi implementado

### 1.1 `*DLOAD` `GRAV` e `CENTRIF` (commit `a8d7847`)
- Implementadas em `src/fc_body.py` para estática linear em `C3D4`, `C3D8` e `C3D10`, aplicadas por `ELSET` ou ID de elemento, com normalização de direção/eixo, soma dentro do mesmo passo, substituição entre passos e limpeza por `OP=NEW` (conforme `bodyadd.f` do CCX 2.23).
- No `C3D4`, a força de corpo usa quadratura de 1 ponto, reproduzindo a formulação do CCX 2.23.
- Integrado agora com `AMPLITUDE=` e com a limpeza compartilhada de `OP=NEW` via `*DSLOAD`.

### 1.2 `*SURFACE` (`src/inp_parser.py`, `src/inp_capabilities.py`)
- Parâmetros suportados: `NAME=` (obrigatório) e `TYPE=ELEMENT` (padrão) ou `TYPE=NODE`.
- **Extensível:** múltiplas cartas `*SURFACE` com o mesmo `NAME` acumulam faces (em `TYPE=ELEMENT`) ou nós/NSETs (em `TYPE=NODE`); misturar `ELEMENT` e `NODE` no mesmo nome gera erro explícito.
- Em `TYPE=ELEMENT`, aceita linhas `<elset_ou_elem>, S1..S6` (mapeando `S1..S6` -> `P1..P6` na expansão de pressão). Em `C3D4` e `C3D10`, somente `S1..S4` são válidas (`P1..P4` em `*DLOAD`); as demais são recusadas antes do solve.
- Em `TYPE=NODE`, armazena IDs de nós e nomes de `NSET` (preparando o terreno para `*TIE`/`*COUPLING` na Fase 2 e contato na Fase 9).

### 1.3 `*DSLOAD` (`src/inp_parser.py`, `src/inp_capabilities.py`, `src/inp_units.py`)
- Parâmetros suportados: `OP=NEW|MOD` e `AMPLITUDE=`.
- Tipo suportado: pressão uniforme `P` sobre superfície `TYPE=ELEMENT`.
- **Semântica fiel ao CCX 2.23:** compartilha o estado de cargas distribuídas com `*DLOAD` (`OP=NEW` em `*DSLOAD` limpa tanto pressões anteriores quanto cargas de corpo `GRAV`/`CENTRIF` de passos anteriores — verificado diretamente contra o CCX 2.23 no caso `syn_ext_grav_opnew_c3d8`).
- Conversão de unidades (**D8**) aplicada também aos valores de `*DSLOAD`.
- Recusa explícita para: superfície inexistente, superfície `TYPE=NODE`, tipo diferente de `P`, uso com `NLGEOM` (carga seguidora -> Fase 8) ou em passo térmico.

### 1.4 `*AMPLITUDE` (`src/inp_parser.py`, `src/inp_capabilities.py`)
- Parâmetros suportados: `NAME=`, `TIME=STEP TIME` (padrão) ou `TIME=TOTAL TIME`, `SHIFTX=`, `SHIFTY=`.
- Interpolação linear por partes com *clamping* nas extremidades e deslocamentos `(t + SHIFTX, y + SHIFTY)`, idêntica a `amplitudes.f` e `tempload.f` do CalculiX 2.23.
- Em estática linear, avaliada no instante final do passo:
  - `TIME=STEP TIME`: usa o período do passo (`period`); no passo seguinte o valor final torna-se referência constante (sem reavaliar a curva).
  - `TIME=TOTAL TIME`: usa o tempo total acumulado (`t_total`) e permanece ativa nos passos seguintes.
- Suportada via `AMPLITUDE=` em `*CLOAD`, `*DLOAD` (pressão e `GRAV`/`CENTRIF`), `*DSLOAD` e `*BOUNDARY`.
- Recusa explícita para: referência a amplitude não definida, parâmetro `USER`, ou uso com `NLGEOM`.

### 1.5 `*INCLUDE` (`src/inp_parser.py`, `src/inp_units.py`)
- Parâmetro suportado: `INPUT=<caminho>`.
- **Regra:** no `*INCLUDE`, o Fenics-EDSS segue o critério do CalculiX 2.23: **includes aninhados são permitidos**, e o caminho relativo de `INPUT=`, em qualquer nível de aninhamento, parte da **pasta do deck raiz** (diretório de trabalho em que o CCX executa o deck). Não se usa a pasta do arquivo que contém o include aninhado, e não há busca alternativa nessa pasta. Regra confirmada por Valdir em 30/12/2026 às 11:17 (America/Sao_Paulo), conforme informado pelo Luiz.
- Exemplo válido: `job.inp` -> `*INCLUDE, INPUT=sub1/mesh.inc` -> `*INCLUDE, INPUT=sub1/sub2/mat.inc`. Já `INPUT=sub2/mat.inc` dentro de `sub1/mesh.inc` é recusado com `exit 2`, assim como o CCX falha ao abrir o arquivo.
- Detecção de inclusão circular e erro explícito se o arquivo referenciado não existir.
- Integrado também à detecção de unidades (`src/inp_units.py`).

---

## 2. Cartas e parâmetros cobertos e recusados

| Carta | Parâmetros aceitos | Recusados (erro explícito pré-solve, exit 2) |
|---|---|---|
| `*SURFACE` | `NAME=`, `TYPE=ELEMENT|NODE` | Qualquer outro parâmetro; `TYPE` diferente de `ELEMENT`/`NODE`; mistura de tipos no mesmo `NAME` |
| `*DSLOAD` | `OP=NEW|MOD`, `AMPLITUDE=` | Tipos != `P`; superfície inexistente ou `TYPE=NODE`; uso com `NLGEOM` ou passo térmico |
| `*AMPLITUDE` | `NAME=`, `TIME=STEP TIME|TOTAL TIME`, `SHIFTX=`, `SHIFTY=` | `USER` ou outros parâmetros; `TIME` inválido; uso com `NLGEOM` |
| `*INCLUDE` | `INPUT=` | Qualquer outro parâmetro; arquivo inexistente; inclusão circular |
| `*DLOAD` | `OP=NEW|MOD`, `AMPLITUDE=` (`P1..P6`, `GRAV`, `CENTRIF`) | Outros tipos; uso com `NLGEOM` ou passo térmico |
| `*CLOAD`, `*BOUNDARY` | `OP=NEW|MOD`, `AMPLITUDE=` | Amplitude inexistente; uso de `AMPLITUDE=` em `NLGEOM`; `*BOUNDARY, AMPLITUDE=` fora de `*STEP` |

---

## 3. Exemplos usados (originais do Luiz e adaptações em `/tmp`)

Nenhum arquivo original do Luiz foi alterado. As adaptações foram criadas em `/tmp/mike-mdf14-val` para os elementos atualmente suportados (`C3D8`, `C3D4`, `C3D10`) e rodadas tanto no **CalculiX 2.23** (`ubuntu-calculix:condaforge-2.23`) quanto no **Fenics-EDSS**:

1. **`0013 - SURFACE_oneel20df2`** (original usa `C3D20R` [Fase 3] e `*DFLUX` térmico [Fase 6]):
   - Adaptado para variante estática mecânica no cubo `[0,1]³` com `*SURFACE, NAME=S1, TYPE=ELEMENT`, `*SURFACE, NAME=SN_FIX, TYPE=NODE` e `*DSLOAD` (`P=10,0`) em `C3D8`, `C3D4` e `C3D10`.
2. **`0014 - DSLOAD_beamd3`** (original usa `C3D20R` [Fase 3]):
   - Adaptado para viga engastada `8×1×1` com `*SURFACE, NAME=S_TOP` e `*DSLOAD` (`P=2,5`) em `C3D8`, `C3D4` e `C3D10`.
3. **`0015 - AMPLITUDE_FRICTION_friction3`** (original usa `*CONTACT PAIR`, `*FRICTION` [Fase 9] e `NLGEOM`):
   - Adaptado para variante estática linear em 2 passos (`C3D8`, `C3D4`, `C3D10`) testando `*AMPLITUDE` com `TIME=STEP TIME` em `*CLOAD`, `TIME=TOTAL TIME` + `SHIFTX=0,2` + `SHIFTY=0,1` em `*DSLOAD` (Passo 1) e em `*BOUNDARY` (Passo 2).
4. **`0016 - INCLUDE_opt3`** (original usa `C3D20R` [Fase 3] e `*SENSITIVITY` [Fase 11]):
   - Adaptado para variante estática linear em `C3D8`, `C3D4` e `C3D10` com `*INCLUDE, INPUT=mesh.inc` e inclusão aninhada `*INCLUDE, INPUT=sub/mat.inc` dentro de `mesh.inc`, combinada com `*SURFACE`, `*DSLOAD` e `*AMPLITUDE`.
5. **Deck sintético (`syn_ext_grav_opnew_c3d8`):**
   - `*SURFACE` estendida em duas cartas `*SURFACE, NAME=S_EXT` + `*DSLOAD` + `*DLOAD, AMPLITUDE=AG` (`GRAV`) no Passo 1, seguido de `*DSLOAD, OP=NEW` no Passo 2 (verificando limpeza conjunta de pressão e gravidade).
6. **Exemplos `0011 - DENSITY_achtelg` e `0012 - DLOAD_achtelc`:** validados em `tests/test_body_density_units.py` (commit `a8d7847`).

---

## 4. Tabela de comparação com o CalculiX 2.23 (`ubuntu-calculix:condaforge-2.23`)

Comparação nó a nó (`L_inf` relativo de `(Ux, Uy, Uz)` entre `.dat` do CCX 2.23 e `.vtu` do Fenics-EDSS):

| Caso | Passo | `max|U|` CCX 2.23 (mm) | `max|U|` Fenics-EDSS (mm) | Erro rel. máx. nodal | Status (D9 <= 1%) |
|---|---:|---:|---:|---:|---|
| `0013_surface_c3d8` | 1 | `1,321778e-04` | `1,321779e-04` | `0,000034%` | PASS |
| `0013_surface_c3d4` | 1 | `8,565071e-05` | `8,565071e-05` | `0,000006%` | PASS |
| `0013_surface_c3d10` | 1 | `1,554205e-04` | `1,554206e-04` | `0,000028%` | PASS |
| `0014_dsload_c3d8` | 1 | `5,118207e-02` | `5,118208e-02` | `0,000009%` | PASS |
| `0014_dsload_c3d4` | 1 | `1,016562e-02` | `1,016562e-02` | `0,000033%` | PASS |
| `0014_dsload_c3d10` | 1 | `6,955301e-02` | `6,955300e-02` | `0,000007%` | PASS |
| `0015_amplitude_c3d8` | 1 | `1,442362e-02` | `1,442361e-02` | `0,000032%` | PASS |
| `0015_amplitude_c3d8` | 2 | `8,827994e-03` | `8,827994e-03` | `0,000006%` | PASS |
| `0015_amplitude_c3d4` | 1 | `3,554389e-03` | `3,554389e-03` | `0,000008%` | PASS |
| `0015_amplitude_c3d4` | 2 | `7,675645e-03` | `7,675645e-03` | `0,000006%` | PASS |
| `0015_amplitude_c3d10` | 1 | `4,364147e-02` | `4,364147e-02` | `0,000011%` | PASS |
| `0015_amplitude_c3d10` | 2 | `1,403713e-02` | `1,403713e-02` | `0,000028%` | PASS |
| `0016_include_c3d8` | 1 | `3,041524e-03` | `3,041524e-03` | `0,000015%` | PASS |
| `0016_include_c3d4` | 1 | `7,916828e-04` | `7,916828e-04` | `0,000006%` | PASS |
| `0016_include_c3d10` | 1 | `4,158670e-03` | `4,158669e-03` | `0,000012%` | PASS |
| `syn_ext_grav_opnew_c3d8` | 1 | `3,801953e-03` | `3,801954e-03` | `0,000013%` | PASS |
| `syn_ext_grav_opnew_c3d8` | 2 | `1,267302e-03` | `1,267302e-03` | `0,000027%` | PASS |

Todos os 17 passos ficaram entre **`0,000006%` e `0,000034%`**, ou seja, exatamente dentro da precisão de impressão de 6 algarismos significativos do `.dat` do CalculiX 2.23 (**0 tentativas extras de ajuste** além da correção de `body_state` em `*DSLOAD, OP=NEW`).

Para `GRAV` e `CENTRIF` (commit `a8d7847`), os resultados contra o CCX 2.23 também ficaram na casa de `5e-11` a `5e-9` (ver tabela na seção 4.1 de `FASE_00_validador_density.md`).

---

## 5. Decisões aplicadas

- **D1:** validação estrita pré-solve de parâmetros e referências de `*SURFACE`, `*DSLOAD`, `*AMPLITUDE` e `*INCLUDE`.
- **D7:** densidade padrão da água (`1,0e-9 t/mm³`) com aviso quando `GRAV`/`CENTRIF` é usado sem `*DENSITY`.
- **D8:** conversão automática para `mm–N–t–s` inclui arquivos trazidos por `*INCLUDE` e pressões de `*DSLOAD`.
- **D9:** todos os 17 passos validados contra CCX 2.23 abaixo de `0,00004%` (limite: `1%`).

---

## 6. Limitações e itens para fases futuras

- **`*NODE, INPUT=`** (inclusão dedicada no cabeçalho de `*NODE`): permanece recusado; usar `*INCLUDE, INPUT=`.
- **Pressão seguidora em `NLGEOM` (`*DSLOAD`/`*DLOAD` com `NLGEOM`) e `*AMPLITUDE` com `NLGEOM`:** recusados explicitamente até a **Fase 8**.
- **`*DSLOAD` não uniforme (`PNU`, `TRVEC`, `TRSHR`):** recusados até demanda específica.
- **`*AMPLITUDE, USER` (sub-rotina Fortran):** recusado.
- **Usos de `*SURFACE` fora de `*DSLOAD`:** `*DFLUX` (Fase 6), `*TIE`/`*COUPLING`/`*KINEMATIC`/`*DISTRIBUTING` (Fase 2) e `*CONTACT PAIR` (Fase 9).
- **Elementos `C3D20R` dos originais `0013`, `0014` e `0016`:** entram na **Fase 3**.

---

## 7. Validação do Luiz e correções (30/12/2026)

Parecer do Luiz em **30/12/2026, 11:16 (America/Sao_Paulo)**: **Fases 0 e 1 aprovadas com ressalvas**, condicionando o commit à correção dos dois itens de gravidade média (inclusão aninhada e carga nula). Com a suíte e os testes novos verdes, o Luiz autorizou o commit das Fases 0 e 1 sem nova validação.

Correções feitas:

1. **`*INCLUDE` aninhado** (`src/inp_parser.py`, `expand_includes`): todos os níveis resolvem caminhos relativos a partir da pasta do deck raiz, também na detecção de unidades. Conferido no CCX 2.23 (`ubuntu-calculix:condaforge-2.23`): `sub1/mesh.inc` -> `sub1/sub2/mat.inc` termina com `exit 0`; `sub1/mesh.inc` -> `sub2/mat.inc` termina com `exit 201` e `*ERROR in readinput: cannot open file sub2/mat.inc`. No segundo caso, o Fenics-EDSS termina com `exit 2` e mensagem que informa o caminho resolvido e a pasta do deck raiz.
2. **Pressão nula** (`src/fc_pressure.py`): pressão exatamente igual a zero não gera termo na forma UFL, depois de validar todas as faces. Antes, quando todos os termos eram nulos, a montagem dava `IndexError: list index out of range`. O sistema linear continua sendo resolvido normalmente.
3. **`*BOUNDARY, AMPLITUDE=` fora de `*STEP`**: recusado antes do solve com `exit 2`, citando linha, carta e parâmetro.
4. **Faces de tetraedros**: `C3D4` e `C3D10` aceitam somente `S1..S4` em `*SURFACE` e `P1..P4` em `*DLOAD`; as demais faces são recusadas antes do solve.
5. **Documentação da Fase 0**: esclarecido que `GLOBAL=` só é recusado em `*NODE FILE` e `*EL FILE` (`*EL PRINT, GLOBAL=YES` é aceito) e registrado o comportamento de linhas de dados sob `*OUTPUT`.

Testes novos em `tests/test_f01_review_fixes.py` (21 aprovados), com valores de referência do CCX 2.23:

| Caso | Passo | `max|U|` CCX 2.23 (mm) | `max|U|` Fenics-EDSS (mm) | Diferença | Status |
|---|---:|---:|---:|---:|---|
| `*INCLUDE` com 2 níveis de subpasta | 1 | `3,748472e-03` | `3,748472e-03` | `0,000005%` | PASS |
| GRAV + `*DSLOAD` P=10 | 1 | `1,321788e-04` | `1,321788e-04` | `0,000025%` | PASS |
| `*DSLOAD, OP=NEW` + `S_TOP,P,0.0` | 2 | `0` | `0` | `0` em todos os nós | PASS |

Suíte completa no Docker edss/fenicsx:dev, após as correções: **218 passed, 0 failed**.

## 8. Pendências / backlog

- **Ordem de `OP=NEW` dentro do mesmo passo (somente documentado):** em `effective_steps` (`src/inp_parser.py`), `OP=NEW` de `*DLOAD` ou `*DSLOAD` limpa as cargas distribuídas dos passos anteriores e mantém todas as cargas distribuídas definidas no passo atual, independentemente da ordem de aparição. Assim, se `OP=NEW` aparecer no meio do passo, uma carga `*DLOAD`, `*DSLOAD`, `GRAV` ou `CENTRIF` escrita **antes** dele no mesmo passo não é removida, ao contrário do CalculiX. Recomendação: colocar `OP=NEW` na primeira carta de carga distribuída do passo. Pendente: processar na ordem de aparição.
- **Linhas de dados sob `*OUTPUT`:** só geram erro com `profile_fc=True`; no perfil genérico são descartadas sem erro. Pendente: recusar também no perfil genérico, conforme D1.
- **Números de linha após `*INCLUDE`:** as mensagens de erro do parser referem-se ao deck expandido, e não ao arquivo incluído original.
- Detector de unidades: tolerar texto extra após uma lista de unidades reconhecida (cortar no primeiro `(`, `;` ou `. ` seguido de espaço), com aviso no log; lista ambígua continua recusada (D8). Combinado com o Luiz em 30/12/2026.
- Demais limitações de cobertura: ver seção 6.
