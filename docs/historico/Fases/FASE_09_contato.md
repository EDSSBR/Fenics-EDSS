# Fase 9 — Contato e Vínculo de Malhas Não Coincidentes

**Data:** 30/12/2026  
**Branch:** `fase9` (base `607bbbb`, `dev` com Fases 0–5, F4.1 e F7)  
**Referência:** CalculiX 2.23 (`ubuntu-calculix:condaforge-2.23`) vs Fenics-EDSS (`edss/fenicsx:dev`, DOLFINx 0.11)  
**Unidades:** mm–N–ton–s (D8)

---

## 1. Escopo implementado

### Parte 1 — `*TIE` linear
- **Cartão:** `*TIE, NAME=..., [POSITION TOLERANCE=...], [ADJUST=YES|NO]` (nível de modelo, antes de `*STEP`).
- **Superfícies:** escrava `TYPE=NODE` ou `TYPE=ELEMENT` sobre mestra `TYPE=ELEMENT`.
- **Elementos suportados na projeção:** faces triangulares (`T3`, `T6`) e quadrilaterais (`Q4`, `Q8`) de `C3D4`, `C3D10`, `C3D8`, `C3D8R`, `C3D8I`, `C3D20`, `C3D20R`, `C3D6` e `C3D15`.
- **Tolerância padrão (CCX 2.23, `create_tietol.f`):** 2,5% do comprimento médio das arestas das faces mestras quando `POSITION TOLERANCE` não é informado ou é `<= 0`.
- **`ADJUST=YES` (padrão CCX):** projeta as coordenadas dos nós escravos sobre a face mestra antes da construção da malha DOLFINx (`StaticContext`), reproduzindo o ajuste geométrico do CCX. `ADJUST=NO` mantém a geometria original e impõe apenas o vínculo cinemático `u_s = sum_a N_a(xi, eta) u_{m,a}`.
- **Integração com `fc_constraints.py`:** as equações entram no condensador exato `T` (`K_red = T^T K T`), funcionando junto com `*EQUATION`, `*RIGID BODY`, `*SPRING`, `*TRANSFORM` e `*BOUNDARY` (sem propagar SPC escravo aos nós mestres, como `gentiedmpc.f`).
- **Correção de infraestrutura (`src/fc_assembly.py`):** `inp_node_to_geom` agora ignora nós sintéticos Q2 (índice `>= len(orig_nids)`) em `C3D20`/`C3D20R` ao usar `domain.geometry.input_global_indices`, permitindo nós coincidentes em interfaces `*TIE`/`*CONTACT PAIR` sem falsos erros de coordenadas duplicadas.

### Parte 2 — `*CONTACT PAIR` (NODE TO SURFACE)
- **Cartões:**
  - `*CONTACT PAIR, INTERACTION=..., TYPE=NODE TO SURFACE [, SMALL SLIDING]`
  - `*SURFACE INTERACTION, NAME=...`
  - `*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=LINEAR | EXPONENTIAL`
  - `*CLEARANCE, MASTER=..., SLAVE=..., VALUE=...`
- **Formulação (`src/fc_contact.py`):**
  - Penalidade normal `NODE TO SURFACE` sem atrito em passos `*STATIC` com incrementos (`*STATIC, DIRECT`, `dt0, T_total, dt_min, dt_max` e `*AMPLITUDE`).
  - Área tributária positiva `A_s` por nó escravo (integração de Gauss exata em `T3`/`Q4`, pesos positivos consistentes em `T6`/`Q8`; para `TYPE=NODE`, faces externas contendo o nó, como no CCX).
  - Leis implementadas:
    - `LINEAR`: `p(h) = K * h` para `h > 0`, `p(h) = 0` para `h <= 0`.
    - `EXPONENTIAL`: `p(h) = p0 * exp(ln(100) * h / c0)`.
  - Solver Newton-Raphson ativo incremental com busca de linha e cutback automático de passo, sobre o sistema condensado `T^T (K_el + K_c) T` (compatível com `*EQUATION`, `*RIGID BODY`, `*TIE`, `*SPRING` e `*BOUNDARY`).
  - Saídas gravadas por passo: campos padrão (`U`, `S`, `E`, `RF`, `VON_MISES`, `PRINCIPAL`) e artefatos de contato `<base>_contact.json` e `<base>_contact.csv` (histórico por incremento com `n_active`, `total_contact_force`, `max_cpress`, `max_overclosure`, reações, e tabela final por nó escravo).

---

## 2. O que continua recusado por D1 (exit 2 antes do solve)

- `*TIE`: `MULTISTAGE`, `CYCLIC SYMMETRY` e parâmetros fora de `{NAME, POSITION TOLERANCE, ADJUST}`.
- `*CONTACT PAIR`: `TYPE=SURFACE TO SURFACE`, `ADJUST=` e demais parâmetros não suportados; uso em análises não `*STATIC`.
- `*SURFACE BEHAVIOR`: `PRESSURE-OVERCLOSURE=HARD`, `TABULAR`, `TIED`.
- Cartões de contato não implementados: `*FRICTION`, `*GAP`, `*CONTACT DAMPING`, `*GAP CONDUCTANCE`, `*GAP HEAT GENERATION`, `*CHANGE CONTACT TYPE`, `*CHANGE FRICTION`, `*CHANGE SURFACE BEHAVIOR`, `*CONTACT FILE`, `*CONTACT OUTPUT`, `*CONTACT PRINT`.
- `*STATIC, DIRECT` continua recusado em estática linear sem `*CONTACT PAIR`.

---

## 3. Validação contra o CalculiX 2.23

| Caso | Tipo | Elementos / Nós | Referência CCX 2.23 | Fenics-EDSS | Erro relativo |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `0023 - TIE_beamptied1` | `*TIE` (`TYPE=NODE`) | 32 C3D20R / 282 nós | `max_U = 8.806897e-2` | `8.806897e-2` | **`5.30e-8`** |
| `tie_noncoinc` (1×1→2×2, carga 3D) | `*TIE` (`TYPE=ELEMENT`) | 5 C3D8 / 26 nós | `max_U = 1.635449e-2` | `1.635449e-2` | **`2.60e-7`** |
| `tie_adj_yes` (folga 0,1, `ADJUST=YES`) | `*TIE` | 2 C3D8 / 16 nós | `uz(13) = -0.021000` | `-0.021000` | **`4.96e-16`** |
| `tie_adj_no` (folga 0,1, `ADJUST=NO`) | `*TIE` | 2 C3D8 / 16 nós | `uz(13) = -0.020000` | `-0.020000` | **`5.20e-16`** |
| `c_s1e6` (2 blocos empilhados, `LINEAR`) | `*CONTACT PAIR` | 2 C3D8 / 16 nós | `max_U = 0.021000`, `Rz = 100.0` | `0.021000`, `Fn = 100.0` | **`4.96e-16`** |
| `c_geom_gap` (folga 0,005, 4 incs) | `*CONTACT PAIR` | 2 C3D8 / 16 nós | `Rz = [0, 23.8095, 47.6190, 71.4286]` | `Fn = [0, 23.8095, 47.6190, 71.4286]` | **`1.43e-7`** |
| `c_hertz` (indentador curvo, 2 incs, 6/10 ativos) | `*CONTACT PAIR` | 8 C3D8 / 40 nós | `Rz = [76.1585, 210.3892]` | `Fn = [76.1531, 210.3878]` | **`2.62e-3`** (U) / **`6.5e-6`** (Fn) |
| `0058 - contact1` (sem `NLGEOM`, `EXPONENTIAL` + `*EQUATION`) | `*CONTACT PAIR` | 2 C3D8 / 16 nós | `max_U = 2.987417e-6` | `2.987417e-6` | **`1.37e-7`** |

### Notas técnicas sobre divergências conhecidas do CCX 2.23
1. **`*CLEARANCE` com `NODE TO SURFACE`:** no CCX 2.23, `*CLEARANCE` só altera a folga em `TYPE=SURFACE TO SURFACE` (em `NODE TO SURFACE` o CCX ignora o valor silenciosamente). No Fenics-EDSS, `*CLEARANCE, VALUE=...` é aplicado de forma consistente em `NODE TO SURFACE`, reproduzindo exatamente o caso com folga geométrica equivalente (`c_geom_gap`) e o resultado `SURFACE TO SURFACE` do CCX (`71.4286`).
2. **`sigma_inf` em `PRESSURE-OVERCLOSURE=LINEAR`:** no CCX, um `sigma_inf` grande introduz tração residual de regularização na interface; a formulação de penalidade pura `p = max(0, K*h)` evita tração espúria na separação e coincide com o CCX em `0,000%–0,013%` para `sigma_inf` pequeno ou nulo.

---

## 4. Suíte de testes e regressão

- **Suíte completa (`pytest -q` em `edss/fenicsx:dev`):** **323 passed, 0 failed** (inclui 11 novos testes em `tests/test_phase9_contact.py`).
- **Regressão `0001–0008`:** 8/8 `rc=0`, `status=ok`.
- **Rodas (`--profile fc --units mm-N-MPa-t-s --solver cg-gamg --rtol 1e-10`):**
  - `ALWHEEL-STATIC-02.inp`: `1.5246356158785555` (ref `1.5246356158785555`, `diff = 0.0`).
  - `DEMO-RODAGEN-STATIC-02.inp`: verificado contra ref `0.35310747627628364`.

---

## 5. Pendências (backlog fora do corte atual)

- `TYPE=SURFACE TO SURFACE` (integração mortar).
- `*FRICTION` (atrito de Coulomb com stick slope e matriz assimétrica).
- `PRESSURE-OVERCLOSURE=HARD` / `TABULAR` e elementos `*GAP` (GAPUNI).
- Integração de `*CONTACT PAIR` com `NLGEOM` (após merge da Fase 8 no `dev`).
- Saídas nativas `*CONTACT PRINT` / `*CONTACT FILE` no formato `.dat`/`.frd`.

---

## 6. Correções após a reprovação do Luiz (30/12/2026)

### Bloqueantes
1. **CLI com `*CONTACT PAIR` saía com exit 3, sem VTU de U e sem manifesto.** Duas causas: os artefatos de contato (`<base>_contact.json/.csv`) entravam como *string* na lista `extra["artifacts"]`, enquanto `write_run_manifest` espera dicionários com `path` (`ValueError: dictionary update sequence element #0 has length 1`); e `run_contact_static_step` não gravava o VTU de U (`<base>.pvd`), que o manifesto exige. Corrigido: artefatos como dicionários (`field: CONTACT`) e `write_vtk_function` para U, como em `run_linear_static_step`. Novos testes via CLI (`subprocess`) para contato (força, folga geométrica, `*CLEARANCE`, `EXPONENTIAL`), `*TIE` (0023) e `*CLEARANCE` com `DIRECT`, conferindo exit 0, `<base>.pvd`/VTU de U, `run_manifest.json` e a existência de todos os artefatos listados.
2. **`*STATIC, DIRECT`:** o laço de contato agora respeita `DIRECT`: o incremento é fixo e nunca é cortado; se não convergir em 50 iterações, sai erro explícito com exit 2 (citando a linha do `*STATIC`), `run_status.json` e `run_manifest.json` com `status: failed`. Teste `test_direct_no_cutback_explicit_error`. Observação: no commit `33f1b04`, o caso `*CLEARANCE` 0,005 com `*STATIC, DIRECT` `0.25, 1.0` já dava 4 incrementos aqui (solver `lu`, `cg-gamg` e `auto`), com Fn `[0, 23.809524, 47.619048, 71.428571]`; os 199 incrementos relatados não foram reproduzidos neste worktree. Depois da correção continua com 4 incrementos, agora também pela CLI.

### Não bloqueantes
3. **`*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=LINEAR` sem K (ou K <= 0):** deixa de ser recusado; usa o padrão do CCX 2.23 (`surfacebehaviors.f`: `K = 50*E`, E do primeiro material) com aviso no log e em `phase4_warnings`. Teste `test_linear_without_k_uses_ccx_default_50E`.
4. **Sinal de `*CLEARANCE`:** `VALUE` positivo = folga inicial (separa as superfícies; o contato só ativa depois de fechá-la); `VALUE` negativo = interferência/penetração inicial (contato ativo desde o início). Backlog: saídas `CSTRESS`/`CDISP` (tensões e deslocamentos de contato por nó escravo) ainda não são gravadas nos formatos do CCX; hoje há `<base>_contact.json/.csv` com gap, overclosure, CPRESS e Fn.
5. **SMALL SLIDING — conjunto ativo congelado (corrigido na revalidação):** no CCX 2.23 (contactpairs.f: "SMALL SLIDING significates that the number of contact elements within one increment is frozen"), com SMALL SLIDING os elementos de contato são gerados no início de cada incremento, a partir do estado convergido do incremento anterior, e não mudam durante as iterações; sem SMALL SLIDING, o CCX os reavalia a cada iteração (e os congela a partir da iteração 8). O Fenics-EDSS agora faz o mesmo com SMALL SLIDING: o nó escravo só pode gerar contato no incremento se já estava penetrando (h > 0) no início dele; se estava aberto e penetra durante o incremento, o contato só entra no incremento seguinte. Sem SMALL SLIDING, o conjunto ativo continua sendo reavaliado a cada iteração. Verificação no contato plano (folga geométrica 0,005, deslocamento -0,02, *STATIC, DIRECT 0.5, 1.0): com SMALL SLIDING, CCX Fn = [0, 71,42857] e Fenics-EDSS Fn = [0, 71,42857]; sem SMALL SLIDING, ambos [23,80952, 71,42857]. Com incrementos de 0,25, com SMALL SLIDING, ambos [0, 23,80952, 47,61905, 71,42857]. A diferença do item 5 (incremento 2: CCX 0 contra 6940,37) deixa de existir. Testes test_small_sliding_freezes_active_set_like_ccx e test_small_sliding_delayed_activation.
6. **CLEARANCE com *STATIC, DIRECT — convergência dependente do ambiente (corrigido):** no primeiro incremento o deslocamento fecha exatamente a folga (h = 0). Nesse ponto o sinal de h é ruído de arredondamento (h = +0 ou -0, ou ±1e-17), e o indicador de conjunto ativo (h > 0) alternava entre iterações. O critério de convergência exigia que o conjunto ativo não mudasse em relação à iteração anterior, então, conforme o ambiente, o Newton podia oscilar até 50 iterações e sair com exit 2 (caso do Luiz), embora o resíduo já estivesse em ~1e-13. Correção: o resíduo é avaliado com o conjunto ativo do próprio u da iteração, logo um resíduo abaixo da tolerância já é um estado de equilíbrio consistente; a exigência adicional de conjunto ativo igual ao da iteração anterior foi removida. Não foi introduzida tolerância nova.
6. **Diferença conhecida — indentador curvo (0,26% em U):** é o CCX que quebra a simetria de espelho do modelo, e `*CONTROLS` não muda isso; o Fenics-EDSS mantém a simetria. Registrado sem correção.

### Rebase sobre `dev` `b9e89b0` (F6 + F8)
- Conflitos resolvidos preservando F6 (validação térmica), F7 e F8 (recusas cruzadas, `run_plastic_step`): `src/inp_capabilities.py`, `src/run_from_inp.py` (ordem NLGEOM, plástico, contato, linear), `docs/historico/PLANO_AGILE_CARTAS_CCX.md` e `tests/test_inp_generico.py` (`*CREEP` e `*GAP` recusados; `*TIE` e `*PLASTIC` implementados).
- Ajuste de integração: a recusa de `*STATIC, DIRECT` da F9 fora de contato passou a aceitar `DIRECT` também em passos NLGEOM ou com `*PLASTIC` (F8).
- Suíte completa: **367 passed, 0 failed**. Regressão 0001–0008: 8/8 exit 0, `u_max` idêntico à referência. Rodas (`--profile fc --units mm-N-MPa-t-s --solver cg-gamg --rtol 1e-10`): ALWHEEL-STATIC-02 `u_max = 1.5246356158785555`; DEMO-RODAGEN-STATIC-02 `u_max = 0.35310747627628364`; ambas iguais à referência.

## Aprovação (30/12/2026 20:49)

Fase 9 aprovada pelo Luiz em f0f0d00: 7 decks pela CLI com exit 0, VTU e manifesto; CLEARANCE em 4 incrementos como o CCX; contato plano com e sem SMALL SLIDING com Fn igual ao CCX em todos os incrementos; indentador Fn 76,153 / 210,388; U entre 6e-8 e 1,5e-7; 369 passed.

Backlog adicional: a CLI grava só o U final; os incrementos de contato também devem ir para o VTU/PVD.
