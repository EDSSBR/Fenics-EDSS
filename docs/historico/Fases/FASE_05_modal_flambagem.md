# Fase 5 — Modal e Flambagem (Memorial)

**Data:** 30/12/2026 (America/Sao_Paulo, UTC-3)  
**Branch:** `fase5`, worktree `/home/valdir/mike-tmp/fenics-f5`, criada a partir de `0be51ed` (Fases 0–3 + exemplos 0009/0010).  
**Estado:** concluída e aprovada pelo Luiz em 30/12/2026, após os ajustes finais da seção 7; integrada em `dev`.  
**Plano de referência:** `docs/historico/PLANO_AGILE_CARTAS_CCX.md` v1.0, Fase 5: "Modal e flambagem: `*FREQUENCY`, `*BUCKLE`, `*MASS`".

---

## 1. Resumo

| Carta / Recurso | Situação | Observação |
|---|---|---|
| `*FREQUENCY` | **Implementada** | Autovalores com SLEPc 3.25.1 (`GHEP` + `SINVERT` com MUMPS LU). Suporta número de modos, faixa `[f_min, f_max]` em Hz, `STORAGE=YES|NO`, `SOLVER=...`, modos de corpo rígido (shift negativo adaptativo) e multiplicidade. |
| `*BUCKLE` | **Implementada** | Pré-carga estática linear (`*CLOAD`, `*DLOAD`, `*DSLOAD`, `GRAV`/`CENTRIF`) + matriz geométrica de tensão inicial `K_g`. Resolvido via SLEPc `GHEP` (`(-K_g) phi = (1/lambda) K_0 phi`, `ST=SHIFT`, MUMPS LU, com fallback `GHIEP+SINVERT` se `K_0` for semi-definida). |
| Elementos sólidos | **6 tipos suportados** | `C3D4`, `C3D8`, `C3D10`, `C3D20`, `C3D20R` e `C3D6`. |
| Vínculos F2 em modal/flambagem | **Implementados** | `*EQUATION`, `*RIGID BODY` (`REF NODE`/`ROT NODE`) e `*SPRING` (`SPRINGA`/`SPRING1`/`SPRING2`) via eliminação congruente `T^T K T`, `T^T M T`, `T^T (-K_g) T`. |
| Densidade (D7) | **Implementada** | Ausência de `*DENSITY` em passo `*FREQUENCY` aplica água (`1.0e-9 t/mm³`) com aviso explícito e `density_source="default_agua"` no manifesto. Densidade `<= 0` é recusada. |
| Saídas modais / flambagem | **Implementadas** | VTU/PVD por modo (`*_mode_001.pvd`...), PVD principal (modo 1), PVD consolidado (`*_modes.pvd`), frequências (Hz), fatores de flambagem, fatores de participação (X, Y, Z, RX, RY, RZ), massa modal efetiva, massa efetiva total e frações no `run_manifest.json`. |
| `*STEP, PERTURBATION` | **Recusado (D1)** | Análise modal/flambagem pré-tensionada em malha deformada continua recusada com exit 2 antes do solve. |
| `*COMPLEX FREQUENCY` | **Recusado (D1)** | Previsto para Fase 7; segue recusado com exit 2 antes do solve. |
| `*MASS` | **Recusado (D1)** | Elemento de massa concentrada (0021 - MASS_mass3, CAX8R) segue recusado com exit 2 antes do solve. |
| `*FREQUENCY` com `GLOBAL=`, `CYCMPC=`, `ALPHA=`, `SOLVER=MATRIXSTORAGE`, `NLGEOM`, `*HYPERELASTIC` | **Recusados (D1)** | Recusados antes do solve citando linha, carta e parâmetro. |

---

## 2. Implementação

Arquivos criados/alterados na branch `fase5`:

- `src/fc_eigen.py` (novo): núcleo de `*FREQUENCY` (`run_frequency_step`) e `*BUCKLE` (`run_buckle_step`), montagem da matriz de massa consistente, fatores de participação e massa modal efetiva, integração com `fc_constraints.py`, solver SLEPc e escrita de VTU/PVD por modo.
- `src/inp_parser.py`: leitura de `*FREQUENCY` (número de modos, `f_min`, `f_max`, `STORAGE=YES|NO`) e `*BUCKLE` (número de modos, precisão), com propagação em `effective_steps`.
- `src/inp_capabilities.py`: habilitação de `FREQUENCY` e `BUCKLE`; parâmetro `FREQUENCY` em `*EL PRINT`/`*NODE PRINT` (necessário para `0032/beam8b.inp` sem alterações); permissão de passos mecânicos mistos (`static` + `frequency` + `buckle`), mantendo recusa de mistura com `heat`; validações estritas D1.
- `src/fc_body.py`: ativação automática da regra D7 (água `1.0e-9 t/mm³` com aviso) para todos os elementos sólidos quando o deck contém passo `*FREQUENCY`.
- `src/run_from_inp.py`: despacho de passos `frequency` e `buckle` no laço de passos e registro dos resultados modais/flambagem no `run_manifest.json`.
- `tests/test_phase5_eigen.py` (novo): 16 testes cobrindo todos os 6 elementos sólidos, `0020`, `0032`, corpo rígido, multiplicidade, faixa de frequência, D7, `*RIGID BODY`, `*DSLOAD` e recusas D1.

### 2.1 Detalhes numéricos alinhados ao CCX 2.23

1. **Quadratura da matriz de massa (`C3D4`):** no CalculiX 2.23 (`e_c3d.f`), o `C3D4` usa `mint3d = 1` (1 ponto no centroide) tanto para rigidez quanto para massa. Usar 4 pontos (grau 2) no `C3D4` introduzia diferença de até 6,6% no 6º modo da viga em balanço; com `quadrature_degree=1` para massa em `C3D4` (e `ctx.dx` nos demais cinco elementos), todos os 6 elementos sólidos coincidem com o CCX na precisão de impressão (`1e-7` a `4,5e-7`).
2. **Normalização dos modos:** em `*FREQUENCY`, cada autovetor é normalizado para massa generalizada unitária (`phi^T M phi = 1,0`), idêntico ao CCX 2.23; em `*BUCKLE`, para `max(|phi_i|) = 1,0`.
3. **Formulação SPD em `*BUCKLE`:** em vez de `K_0 phi = lambda (-K_g) phi` (com `-K_g` indefinida), resolve-se `(-K_g) phi = mu K_0 phi` (`mu = 1/lambda`, `GHEP`, `LARGEST_MAGNITUDE`, `ST=SHIFT`, MUMPS LU), aproveitando que `K_0` é simétrica definida positiva — exatamente equivalente ao `arpackbu.c` do CCX. Para malhas subintegradas degeneradas (`C3D20R` 1×1 com modo de ampulheta), há fallback para `GHIEP+SINVERT`.
4. **Modos de corpo rígido:** shift negativo adaptativo `sigma = -clamp(1e-7 * median(K_ii/M_ii), 1e-2, 1e2)` torna `K - sigma M` estritamente SPD sem exigir vínculos artificiais.

---

## 3. Validação contra o CalculiX 2.23 e soluções analíticas

Referência executada no mesmo ambiente com a imagem `ubuntu-calculix:condaforge-2.23` (D9: tolerância 0,5% em frequência e 1–2% em flambagem na mesma malha; todos os casos abaixo ficaram na precisão de impressão do CCX, `< 0,00005%`, exceto corpo rígido livre-livre com `0,008%`).

### 3.1 Análise modal (`*FREQUENCY`)

| Caso / Exemplo | Elemento / Malha | Modos | Erro rel. máx. vs CCX 2.23 | MAC mín. vs CCX | Observações |
|---|---|---:|---:|---:|---|
| `0020 - SPRING_FREQUENCY_spring3` (passo 1 linear + passo 2 modal) | `C3D8` + `SPRINGA` + `*EQUATION` | 1 | `9,0e-09` | — | `63711,559 Hz` vs `63711,56 Hz`; fator part. X `7,899367e-6` e massa ef. `6,240000e-11` idênticos nos 7 dígitos. |
| Viga balanço `100×10×12` | `C3D8` (10×2×2) | 6 | `4,38e-07` | `1,0000000` | `f1 = 1001,95 Hz` |
| Viga balanço `100×10×12` | `C3D4` (8×2×2×6) | 6 | `2,19e-07` | `1,0000000` | Massa 1 ponto (`mint3d=1`), idêntico ao CCX. |
| Viga balanço `100×10×12` | `C3D10` (4×1×1×6) | 6 | `1,09e-07` | `1,0000000` | `f1 = 861,73 Hz` |
| Viga balanço `100×10×12` | `C3D20` (4×1×1) | 6 | `3,76e-07` | `1,0000000` | `f1 = 857,15 Hz` |
| Viga balanço `100×10×12` | `C3D20R` (4×2×2) | 6 | `2,58e-07` | `1,0000000` | `f1 = 838,91 Hz` (+0,43% vs Euler-Bernoulli `835,30 Hz`, +1,7% vs Timoshenko `824,5 Hz`). |
| Viga balanço `100×10×12` | `C3D6` (8×2×2×2) | 6 | `4,54e-07` | `1,0000000` | `f1 = 1088,91 Hz` |
| Bloco livre-livre `40×10×12` | `C3D8` (4×2×2) | 10 | `8,16e-05` | — | 6 modos de corpo rígido (`< 1 Hz`) + 4 modos elásticos (`35561,9` a `66341,6 Hz`). |
| Seção quadrada `100×10×10` (multiplicidade 2) | `C3D8` (10×2×2) | 6 | `4,22e-07` | — | Pares repetidos `1000,46 Hz` e `6085,65 Hz`. |
| Faixa `[2000, 12000] Hz` + `STORAGE=YES` | `C3D8` (10×2×2) | 3 | `6,24e-08` | — | Seleciona exatamente os 3 modos na faixa. |
| `*FREQUENCY` + `*RIGID BODY` (ponta rígida) | `C3D8` (8×2×2) | 4 | `2,89e-07` | — | `REF NODE` + `ROT NODE` acoplados via `T`. |
| D7 sem `*DENSITY` (água `1e-9 t/mm³`) | `C3D8` (6×2×2) | 3 | `1,12e-07` | — | Aviso + `density_source="default_agua"` no manifesto. |

### 3.2 Flambagem linear (`*BUCKLE`)

| Caso / Exemplo | Elemento / Malha | Modos | Erro rel. máx. vs CCX 2.23 | Observações |
|---|---|---:|---:|---|
| `0032 - BUCKLE_beam8b` (**deck original sem alterações**) | `C3D8` (256 elem.) | 10 | `2,34e-07` | Todos os 10 fatores (`53,53338` a `2992,558`) idênticos ao `beam8b.dat.ref`. |
| Coluna de Euler `200×10×10` (`P=1000 N`, analítico `10,7949`) | `C3D8` (20×2×2) | 4 | `2,79e-07` | `15,4393` (travamento linear esperado em C3D8). |
| Coluna de Euler `200×10×10` | `C3D20` (8×1×1) | 4 | `5,27e-08` | `10,9450` (+1,39% vs Euler analítico). |
| Coluna de Euler `200×10×10` | `C3D20R` (6×2×2) | 4 | `2,46e-07` | `10,84063` (+0,42% vs Euler analítico `10,7949`). |
| Coluna de Euler `200×10×10` | `C3D10` (8×1×1×6) | 4 | `3,40e-07` | `10,9823` (+1,74% vs Euler analítico). |
| Coluna de Euler `200×10×10` | `C3D6` (16×2×2×2) | 4 | `3,50e-07` | `13,1234` |
| Coluna `200×10×10` com `*DSLOAD` (`P=10 MPa`) | `C3D8` (12×2×2) | 4 | `7,78e-08` | `22,89548` vs `22,89548`. |

---

## 4. Suíte de testes e regressão

- **Suíte completa no Docker (`edss/fenicsx:dev`, `-v ...:/app`):** **261 passed, 0 failed** (48,66 s) — 245 testes da base `0be51ed` + 16 testes novos em `tests/test_phase5_eigen.py`.
- **Regressão exemplos `0001`–`0008`:** todos os 8 exemplos com `status=ok` e resultados idênticos à linha de base.
- **Regressão das duas rodas (`--profile fc --units mm-N-MPa-t-s --solver cg-gamg --rtol 1e-10`):**
  - `ALWHEEL-STATIC-02.inp`: `u_max = 1.5246356158785555` (diff `0.000e+00`).
  - `DEMO-RODAGEN-STATIC-02.inp`: `u_max = 0.35310747627628364` (diff `0.000e+00`).

---

## 5. Limitações e pendências

1. **`*MASS`** (elemento de massa concentrada, exemplo `0021 - MASS_mass3` em `CAX8R`): não implementado; segue recusado por D1.
2. **`0020 - SPRING_FREQUENCY_spring3` original:** o passo 1 do deck original traz `*STEP, NLGEOM` com `SPRINGA` e `*EQUATION`, combinação recusada na Fase 2 (molas/equações com NLGEOM ficam para a Fase 8). Removendo `NLGEOM` do passo 1, os dois passos rodam e o passo 2 (`*FREQUENCY`) bate com `spring3.dat.ref` na precisão de impressão.
3. **`C3D20R` em malha 1×1 na seção transversal:** devido à integração reduzida 2×2×2, uma única camada de elementos `C3D20R` apresenta modos de ampulheta (também visíveis no próprio CCX em `buckle_c3d20r`). Com malha `>= 2×2` na seção transversal, tanto `*FREQUENCY` quanto `*BUCKLE` batem com o CCX com erro `2,5e-7` e `MAC = 1,0000000`.
4. **Rebase futuro:** a branch `fase5` partiu de `0be51ed` (Fases 0–3). Quando a Fase 4 (`fase4`) entrar em `dev`, `fase5` deverá ser rebaseada sobre o novo `dev` (atenção à compatibilidade de `StaticContext` com materiais ortotrópicos/anisotrópicos e `*ORIENTATION`/`*TRANSFORM` da F4).

---

## 6. Parecer do Luiz sobre 4cd0b81 e correções (30/12/2026)

**Parecer:** APROVADA COM RESSALVA. Frequências, modos e fatores de flambagem batem com o CCX 2.23. Duas correções pedidas antes do merge.

**Rebase:** fase5 rebaseada sobre dev 9aa0a1f (F4 + F4.1). Conflitos em docs/historico/PLANO_AGILE_CARTAS_CCX.md (mantida a linha da F4 implementada e a linha da F5 implementada) e em src/inp_capabilities.py (mantidos ORIENTATION/TRANSFORM e GLOBAL em *NODE FILE/*EL FILE/*NODE PRINT/*EL PRINT da F4/F4.1, e acrescentados FREQUENCY/BUCKLE e o parâmetro FREQUENCY de impressão da F5). A F4.1 (cauchy_stress_local/strain_local, GLOBAL por passo) foi preservada.

### 6.1 Ressalva 2 — participação e massa efetiva rotacional em torno da origem global (corrigida)

O código calculava os vetores de corpo rígido RX, RY e RZ em torno do centro de massa. O effectivemodalmass.f do CCX usa a **origem global**. Agora u = omega x x, com x medido a partir da origem global; o centro de massa continua apenas informado no manifesto. **A participação rotacional segue o CCX (origem global).**

Viga engastada C3D8 (f5-proto/val/ccx_freq_c3d8), fatores de participação:

| Modo | Grandeza | CCX 2.23 | Fenics-EDSS |
|---|---|---:|---:|
| 1 | RX | 0,04554641 | 0,04557891 |
| 1 | RY | ~0 | ~0 |
| 1 | RZ | −0,5527305 | −0,5527387 |
| 2 | RY | 0,5530481 | −0,5530598 (sinal do modo) |
| — | massa efetiva total RX / RY / RZ | 0,007150827 / 0,3182202 / 0,3169307 | 0,007150827 / 0,3182202 / 0,3169307 |

(O valor −0,5909 citado no parecer refere-se ao deck de viga usado pelo Luiz; neste deck de referência o modo 1 tem RZ = −0,5527, e a coincidência com o CCX vale para as três rotações.)

### 6.2 Ressalva 1 — fallback GHIEP do *BUCKLE (parte obrigatória corrigida)

Deck f5-proto/val/ccx_buckle_c3d20r/buckle_c3d20r.inp (coluna 200×10×10, C3D20R, 8 elementos, 1×1 na seção). Antes: exit 0, status ok, sem fatores, manifesto GHEP-buckle.

Agora:
- cada tentativa do eigensolver fica registrada em solver_info.solver_attempts (solver, convergidos, razão ou erro) e solver_info.fallback_used; solver_info.problem traz o solver efetivamente usado;
- a troca GHEP para GHIEP+SINVERT é impressa no log ([F5 *BUCKLE] ...);
- se nenhuma tentativa convergir, o job sai com **exit 2** (FCProfileError, D1) e mensagem clara; run_status.json fica failed.

Resultado obtido (antes do rebase; repetir depois):

    [F5 *BUCKLE] GHEP nao convergiu (SystemError: ... returned a result with an exception set); fallback para GHIEP+SINVERT.
    [F5 *BUCKLE] tentativa GHIEP-buckle (ST=SINVERT, alvo 0): convergiu 0, razao -3
    ERRO INP: Passo *BUCKLE: nenhum fator de flambagem convergiu em 2 tentativa(s) ... Resultado recusado (D1) ...
    exit=2

**Pendente (ideal, não obrigatório):** chegar aos fatores do CCX nesse deck. CCX 2.23 nesse deck: 1,835306 / 8,629008 / 10,89973 / 96,73709. Os valores 2,610099 / 4,808073 / 10,22688 / 10,89973 citados no parecer não correspondem a este deck; o deck do Luiz não foi localizado. Não foram tentados outros shifts/ST por limite de tempo.

### 6.3 Backlog do parecer (não bloqueia o merge)

3. Participação translacional em C3D8: difere do CCX de 4e-4 a 2,1% nos modos 6 e 8 da viga; o cálculo independente do Luiz com massa consistente bate com o Fenics-EDSS. Investigar que massa o CCX usa nessa conta e documentar.
4. Com *RIGID BODY, a participação do CCX não fecha com os próprios modos dele (Y = 1,26e-2 num modo de flexão em Z). Divergência conhecida.
5. Na faixa em Hz, o CCX lista a participação de todos os modos calculados; hoje listamos só os modos da faixa. Alinhar ou documentar.
6. Saída .dat/.frd no formato do CCX fica para uma fase futura.
7. O memorial passa a dizer que a participação rotacional segue o CCX (origem global) — feito na seção 6.1.

Tentativas extras (cópias temporárias, não incorporadas; limite de 4 tentativas):
- GHIEP+SINVERT com alvo 2: converge 17 pares, mas os menores são ~1e-10 (modos espúrios de energia quase nula) e depois 10,89973 (duplo) e 96,74274 (duplo); 1,835306 e 8,629008 não aparecem.
- GHIEP denso (LAPACK, espectro completo, 288 DOFs livres): menores valores não nulos 10,89816 / 10,90207 / 96,68055 / 96,78469; também não há 1,835306 nem 8,629008. Portanto, com a formulação atual de K_g, esses dois fatores do CCX não aparecem como autovalores; fica para investigação posterior. Mantida a saída de erro explícito (exit 2).

### 6.4 Verificação após o rebase (commit das correções sobre 9aa0a1f)

- Suíte completa no Docker (edss/fenicsx:dev): **295 passed**, 0 failed.
- Regressão 0001–0008: 8/8 exit 0, idênticos à linha de base (steps_exact=True, different_files=[]).
- Rodas (--profile fc --units mm-N-MPa-t-s --solver cg-gamg --rtol 1e-10): ALWHEEL u_max = 1.5246356158785555; RODAGEN u_max = 0.35310747627628364; idênticas.
- C3D20R 1×1: exit 2 com a mensagem de recusa; viga C3D8: participação rotacional igual à da seção 6.1.
- Sem merge e sem push; aguarda reconferência do Luiz (pontos 1 e 2).

## 7. Reconferência do Luiz sobre b894a1a e ajustes finais (30/12/2026)

As correções anteriores (ressalvas 1 e 2) foram aceitas pelo Luiz. Aceite do merge condicionado aos ajustes abaixo.

### 7.1 Fatores negativos no *BUCKLE

Antes, os fatores eram ordenados por |λ|, e um fator negativo (por exemplo −42,95) podia aparecer numerado como modo. Agora somente os fatores positivos são numerados como modos (1, 2, 3, ...), em ordem crescente, tanto em `buckling_factors` quanto nos modos e nos arquivos VTU/PVD.

Os fatores negativos (flambagem com a carga invertida) ficam em `steps[].negative_buckling_factors`, do menor para o maior módulo, e geram aviso no log e em `warnings` do manifesto. São registrados os fatores negativos convergidos cujo módulo não excede o maior fator positivo selecionado; se não houver fatores positivos em quantidade suficiente, são registrados todos os negativos convergidos. Sem fatores negativos, o campo é uma lista vazia.

Se nenhum fator positivo convergir (por exemplo, coluna sob tração pura), o job sai com exit 2 e grava o manifesto de falha com os fatores negativos encontrados.

### 7.2 Manifesto quando o *BUCKLE falha

Quando o eigensolver do *BUCKLE falha, o `run_manifest.json` é gravado com `status: failed`, a mensagem de erro, `fallback_used` e `solver_attempts` (no nível principal, em `solver` e no passo). Esse manifesto substitui um eventual manifesto antigo no mesmo diretório. O processo continua saindo com exit 2 e o `run_status.json` fica `failed`.

### 7.3 Divergência conhecida: colunas esbeltas C3D20/C3D20R

Em colunas esbeltas **C3D20/C3D20R**, quando o menor fator de flambagem fica abaixo de ~0,5 com a carga aplicada, o **CCX 2.23 perde o modo físico mais baixo** por causa do shift **σ = 1** do `arpackbu.c`. A matriz geométrica **K_g usa os mesmos 8 pontos de integração nos dois** solvers; a diferença vem do solver de autovalores. O Fenics-EDSS encontra o modo físico mais baixo.

Coluna engastada-livre 200 × 10 × 3 mm (h = 3), C3D20R 8 × 2 × 2 (`coluna_fina_C3D20R_h3`):

| Carga | Fenics-EDSS (modo 1) | Euler | CCX 2.23 (modo 1) |
|---|---:|---:|---:|
| P = 1000 N | 0,293637 | 0,291 | 2,641164 (na realidade, o segundo modo) |
| P = 100 N | 2,936374 | 2,9146 | 2,936374 |

**Decisão do Luiz:** onde o CCX tem limitação do solver de autovalores, vale o resultado físico correto, documentado. Não imitamos o erro.

### 7.4 C3D20R 1×1: hourglass espúrio

O caso **C3D20R 1×1** (um único elemento na seção) apresenta **hourglass espúrio**: o CCX muda os fatores de flambagem conforme o número de modos pedido. Por isso, **esse caso não serve de referência**. O Fenics-EDSS mantém a recusa explícita (exit 2). Isso encerra a pendência registrada nas seções anteriores.

### 7.5 Teste de regressão

`tests/test_phase5_buckle_final.py`, com cópias dos decks do Luiz e das saídas do CCX em `tests/fixtures/f5/`:

- `test_coluna_fina_C3D20R_h3_euler_e_ccx_p100`: compara o primeiro fator com Euler, P_cr = pi² EI/(4 L²), e os quatro fatores com o CCX em P = 100 N. Também verifica que, em P = 1000 N, os modos 2 a 4 correspondem aos modos que o CCX lista a partir do primeiro.
  - Euler: erro medido de **0,746%** (0,293637 contra 0,291462). Tolerância **1%**, acima do erro de discretização medido (8 elementos no comprimento) e dentro dos 5% de D9 para soluções analíticas.
  - CCX: maior erro medido entre os fatores comparáveis **1,43e-7**, compatível com o arredondamento dos 7 algarismos impressos pelo CCX (até 5e-7 relativo). Tolerância **1e-6** (0,0001%), bem abaixo dos 1–2% de D9.
- `test_fatores_negativos_separados_dos_modos_positivos`: carga transversal, separação e aviso dos fatores negativos.
- `test_somente_fatores_negativos_falha_com_manifesto`: tração pura.
- `test_falha_do_eigensolver_grava_manifesto_exit_2`: C3D20R 1×1, exit 2, manifesto e status de falha.

### 7.6 Verificação final

- Suíte completa no Docker (`edss/fenicsx:dev`): **299 passed**, 0 failed.
- Regressão 0001–0008: 8/8 exit 0, idênticos à linha de base (steps_exact=True, different_files=[]).
- Rodas (--profile fc --units mm-N-MPa-t-s --solver cg-gamg --rtol 1e-10): ALWHEEL u_max = 1.5246356158785555; RODAGEN u_max = 0.35310747627628364; idênticas.
