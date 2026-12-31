# Fase 10 — Cascas e Vigas Nativas no FEniCS (D4)

**Data:** 30/12/2026  
**Branch:** `fase10` (criada a partir de `607bbbb`; rebaseada sobre `dev` `3e1e978`, preservando F6 térmica, F7 dinâmica, F8 não linear e F9 contato)  
**Decisões aplicadas:** D1 (recusa estrita antes do solve), D4 (formulação nativa sem expansão para sólido), D8 (unidades mm–N–ton–s), D9 (critério da F10 definido com o Luiz: ≤5% contra a referência analítica ou benchmark).

---

## 1. Arquitetura e Formulação Nativa (D4)

O CalculiX 2.23 expande internamente cascas (`S3/S4/S6/S8/S8R`) e vigas (`B31/B32/B32R`) para elementos sólidos 3D (`C3D8I/C3D20/C3D20R`). Conforme a decisão **D4**, o Fenics-EDSS implementa **cascas e vigas nativas** com **6 DOFs globais por nó** `(ux, uy, uz, rx, ry, rz)`, sem expansão para sólido:

- **`src/fc_shells.py` — Cascas Reissner–Mindlin 3D nativas:**
  - `S3`: triângulo linear 3 nós com **DSG3** (*Discrete Shear Gap*, Bletzinger–Bischoff–Ramm 2000) + estabilização de cisalhamento Lyly–Stenberg ($\alpha_s = t^2 / (t^2 + 0.1 h_e^2)$), livre de *shear locking*.
  - `S4` / `S4R`: quadrilátero bilinear 4 nós com **MITC4** (Bathe–Dvorkin 1984), livre de *shear locking* e de modos espúrios de *hourglass*.
  - `S6`: triângulo quadrático 6 nós curvo com quadratura interior de 3 pontos + estabilização Lyly–Stenberg ($\alpha = 0.05$).
  - `S8`: quadrilátero *serendipity* 8 nós curvo com integração seletiva reduzida (**SRI**: 3×3 membrana/flexão, 2×2 cisalhamento).
  - `S8R`: quadrilátero *serendipity* 8 nós curvo com integração reduzida 2×2.
  - Estabilização de *drilling* (rotação em torno da normal $\theta_3$) pelo termo de Hughes–Brezzi invariante a movimentos de corpo rígido ($\alpha_d = 10^{-3}$).
  - Saída no VTU e CSV: `U`, `UR`, `RF`, `RM`, tensões globais nas faces superior, inferior e média (`S_top`, `S_bot`, `S_mid`, `von_Mises_top`, `von_Mises_bot`).
  - Suporte a `*NORMAL`, `*BOUNDARY` (DOFs 1–6), `*CLOAD` (forças e momentos DOFs 1–6), `*DLOAD` (`P`, `P1`, `P2`, `GRAV`), `*FREQUENCY` e `*BUCKLE`.

- **`src/fc_beams.py` — Vigas Timoshenko 3D nativas:**
  - `B31`: viga Timoshenko 2 nós (12 DOFs) com matriz de rigidez Timoshenko exata (fator $\Phi = 12 EI / (\kappa_s G A L^2)$), livre de *shear locking* para qualquer esbeltez $L/h$.
  - `B32` / `B32R`: viga Timoshenko quadrática 3 nós (18 DOFs, ordem CCX: nó 1 em $\xi=-1$, nó 2 no meio $\xi=0$, nó 3 em $\xi=+1$) com integração reduzida de Gauss 2 pontos.
  - Seções `*BEAM SECTION`: `RECT(a, b)`, `CIRC(a, b)` (diâmetros em $n_1, n_2$, convenção CCX 2.23) e `PIPE(r_o, t)` (raio externo e espessura, convenção CCX 2.23), com vetor de orientação `n1` ou `*NORMAL`.
  - Cargas: `*CLOAD` (forças e momentos DOFs 1–6), `*DLOAD` (`P1`, `P2` como pressão na largura projetada conforme CCX 2.23, e `GRAV`).
  - Saída no VTU e CSV: `U`, `UR`, `RF`, `RM` e esforços internos (`N`, `V1`, `V2`, `Mx`, `M1`, `M2`).
  - Suporte a `*FREQUENCY` e `*BUCKLE`.

- **`src/fc_structural.py`**: driver unificado acionado em `src/run_from_inp.py` apenas para modelos estruturais, preservando 100% intacto o caminho sólido 3D.

---

### 1.1 Convenção de normal e faces da casca

- Sem `*NORMAL`, a normal positiva `e3` segue a regra da mão direita aplicada à ordem dos nós do elemento: `e3 = normalize(g1 × g2)`. Por exemplo, os nós `(0,0,0)`, `(100,0,0)`, `(100,20,0)` e `(0,20,0)`, nessa ordem, dão `+z`. Inverter a ordem dos nós inverte a normal.
- `*NORMAL` aceita `elemento, nó, nx, ny, nz` ou `nó, nx, ny, nz`. A definição por elemento e nó tem prioridade sobre a definição por nó. Os vetores normalizados disponíveis nos nós do elemento são combinados pela média e normalizados. Se esse vetor aponta para o mesmo lado da normal da conectividade, ele passa a ser `e3`.
- A **face superior (`S_top`, `von_Mises_top`)** fica em `+t/2` no sentido de `e3`; a **face inferior (`S_bot`, `von_Mises_bot`)** fica em `-t/2`; a superfície média (`S_mid`) fica em zero. O `OFFSET` da seção é zero.
- Em `*DLOAD`, pressão positiva `P` ou `P1` atua no sentido `+e3`; `P2` positiva atua no sentido `-e3`.
- Para obter a normal `-z`, o teste usa `*NORMAL` `(0,0,-1)` junto com a conectividade invertida `1, 4, 3, 2`. Desde a F11a, na casca, informar em `*NORMAL` um vetor oposto ou perpendicular à normal da conectividade é recusado antes do solve (exit 2), citando a linha e `*NORMAL`; o CCX 2.23 também rejeita esse caso. Use `*NORMAL` no mesmo sentido da conectividade.
- Teste: `tests/test_phase10_shells_beams.py::test_shell_normal_defines_top_bottom_and_pressure`. Um S4 em balanço sob pressão positiva desloca-se no sentido da normal, comprime a face superior e traciona a inferior.

### 1.2 Diferenças conhecidas em relação ao CalculiX

- **S4:** a diferença do S4 contra o CCX depende da malha e das condições de contorno. Nos nossos casos, foi de **+7% e +13%**; no caso S4 16×16 do Luiz, foi de **+0,69%**. Luiz aprovou a física da F10 com essa ressalva. O critério da F10 continua sendo a comparação com soluções analíticas ou benchmarks (≤5%), pois o CCX expande cascas para sólidos.
- **PIPE em B31:** o Fenics-EDSS aceita e calcula `*BEAM SECTION, SECTION=PIPE` com B31 e emite um aviso no log informando que o CCX só aceita PIPE em B32R e que o deck não roda no CCX. Teste pela CLI: `test_pipe_b31_warns_ccx_incompatibility_cli`.

## 2. Escopo Recusado Explicitamente (D1, exit 2 antes do solve)

Continuam recusados com mensagem explícita citando carta, parâmetro e linha:
- `*NODAL THICKNESS` e parâmetro `NODAL THICKNESS` em `*SHELL SECTION`;
- `OFFSET != 0` em `*SHELL SECTION` e `OFFSET1 != 0` / `OFFSET2 != 0` em `*BEAM SECTION`;
- `COMPOSITE` e `ORIENTATION` em `*SHELL SECTION`;
- `*MEMBRANE SECTION`;
- Mistura de casca/viga com elementos sólidos 3D (ou casca + viga no mesmo modelo);
- `NLGEOM` em cascas e vigas;
- `*TIE`, `*CONTACT PAIR` e `*CLEARANCE` (implementados na F9 somente para sólidos) em modelos com cascas ou vigas; teste pela CLI: `test_structural_refuses_tie_and_contact_cli`.
- Materiais ortotrópicos/anisotrópicos ou hiperelásticos em cascas/vigas (apenas `*ELASTIC` isotrópico);
- Seções de viga fora de `RECT`, `CIRC`, `PIPE` (ex.: `BOX`, `GENERAL`);
- Procedimentos térmicos/dinâmicos temporais em cascas/vigas (apenas `*STATIC`, `*FREQUENCY`, `*BUCKLE`);
- `*PLASTIC` e saída `PEEQ`, `*TEMPERATURE`, `*INITIAL CONDITIONS` e fluxos térmicos em cascas/vigas, acrescentados à verificação após o rebase sobre F6/F8.

---

## 3. Validação Numérica (Analítico vs Fenics-EDSS Nativo vs CCX 2.23)

> **Critério da F10 (D9, decisão do Luiz):**
> - A referência **principal** é a solução analítica ou o benchmark (Navier, placa engastada de Timoshenko, Scordelis-Lo, viga de Timoshenko), com erro **≤5%**.
> - O CCX 2.23 expandido para sólido entra **somente como verificação cruzada**, também com **≤5%**.
> - A precisão de impressão vale **somente para a regressão interna**.

| Benchmark | Elemento / Malha | Analítico / Ref. | Fenics-EDSS (nativo) | Erro vs Analítico | CCX 2.23 (expandido) | Dif. Fenics vs CCX |
|---|---|---:|---:|---:|---:|---:|
| Placa quadrada apoiada (Navier, $w_c$, mm) | S4 (12×12) | 2,112422 | 2,111092 | −0,06% | 1,971237 | +7,10% *(diferença devida à expansão do CCX S4→C3D8I, não ao Fenics-EDSS)* |
| Placa quadrada apoiada (Navier, $w_c$, mm) | S8R (8×8) | 2,112422 | 2,113347 | +0,04% | 2,113006 | +0,02% |
| Placa quadrada apoiada (Navier, $w_c$, mm) | S8 (8×8) | 2,112422 | 2,113302 | +0,04% | — | — |
| Placa quadrada apoiada (Navier, $w_c$, mm) | S6 (8×8) | 2,112422 | 2,089101 | −1,10% | — | — |
| Placa quadrada apoiada (Navier, $w_c$, mm) | S3 (8×8) | 2,112422 | 1,994350 | −5,59% *(limitação conhecida, ver 3.1)* | — | — |
| Placa quadrada engastada (Timoshenko, $w_c$, mm) | S4 (12×12) | 0,657966 | 0,655869 | −0,32% | 0,579000 | +13,28% *(diferença devida à expansão do CCX S4→C3D8I, não ao Fenics-EDSS)* |
| Placa quadrada engastada (Timoshenko, $w_c$, mm) | S8R (8×8 / 12×12) | 0,657966 | 0,654446 / 0,659005 | −0,54% / +0,16% | 0,620317 *(8×8)* | +5,50% *(expansão do CCX para sólido: borda sólida engastada; não é erro do Fenics-EDSS)* |
| Placa quadrada engastada (Timoshenko, $w_c$, mm) | S6 (12×12) | 0,657966 | 0,652969 | −0,76% | — | — |
| Placa quadrada engastada (Timoshenko, $w_c$, mm) | S3 (12×12) | 0,657966 | 0,628459 | −4,49% | — | — |
| **Cilindro de Scordelis-Lo** ($u_z$ borda livre) | S4 (16×16) | −0,3024 | −0,299675 | −0,90% | *(over-constr. CCX)* | — |
| **Cilindro de Scordelis-Lo** ($u_z$ borda livre) | S8R (8×8) | −0,3024 | −0,304439 | +0,67% | *(over-constr. CCX)* | — |
| Viga balanço RECT 20×10, ponta ($u_z$, mm) | B31 / B32 (10 el.) | −23,816952 | −23,816952 | 0,000% | −23,55708 | +1,10% |
| Viga curta Timoshenko $L/h=5$ ($u_z$, mm) | B31 / B32 (10 el.) | −0,245524 *(EB −0,2381)* | −0,245524 | 0,000% | −0,242316 | +1,32% |
| Viga balanço RECT, carga `P1=1` ($u_z$, mm) | B31 / B32 (10 el.) | 893,228571 | 893,228571 | 0,000% | 880,4926 | +1,45% |
| Viga balanço CIRC $d=20$, ponta ($u_z$, mm) | B31 / B32 (10 el.) | −20,214598 | −20,214598 | 0,000% | −19,98081 | +1,17% |
| Viga balanço PIPE $r_o=20, t=2$, ponta ($u_z$, mm) | B31 / B32R (10 el.) | −3,682700 | −3,682700 | 0,000% | −3,635547 | +1,30% |
| Placa SS Modal ($f_{11}$, Hz) | S4 (10×10) | 49,1715 | 49,6746 | +1,02% | 49,1606 *(S8R)* | +1,05% |
| Placa SS Flambagem ($N_{cr}$, N/mm) | S4 (10×10) | 759,2003 | 768,6024 | +1,24% | — | — |
| Viga balanço Modal ($f_1$, Hz) | B31 (10 el.) | 8,3552 | 8,3545 | −0,008% | 8,4666 *(B32)* | −1,32% |
| Viga balanço Flambagem ($P_{cr}$, N) | B31 (10 el.) | 863,5904 | 863,5358 | −0,006% | 875,9494 *(B32)* | −1,42% |

### 3.1 Limitação conhecida: S3 (DSG3) em malha grossa

O triângulo linear **S3 (DSG3)** fica rígido demais em malhas grossas. Na placa 8×8 (cada célula dividida em dois triângulos), o erro supera 5%: −5,59% na placa apoiada e −11,30% na placa engastada. Isso é uma **limitação conhecida**. Recomenda-se ao usuário preferir **S4 ou S8R**; se usar S3, refinar a malha e verificar a convergência.

| Placa | Elemento / Malha | Referência (mm) | Fenics-EDSS S3 (mm) | Erro | Critério |
|---|---|---:|---:|---:|---|
| Apoiada (Navier) | S3 (8×8) | 2,112422 | 1,994350 | −5,59% | informativo (malha grossa) |
| Apoiada (Navier) | S3 (16×16) | 2,112422 | 2,083927 | −1,35% | ≤5%, atende |
| Apoiada (Navier) | S3 (32×32) | 2,112422 | 2,106469 | −0,28% | ≤5%, atende |
| Engastada (Timoshenko) | S3 (8×8) | 0,657966 | 0,583604 | −11,30% | informativo (malha grossa) |
| Engastada (Timoshenko) | S3 (16×16) | 0,657966 | 0,642920 | −2,29% | ≤5%, atende |
| Engastada (Timoshenko) | S3 (32×32) | 0,657966 | 0,655826 | −0,33% | ≤5%, atende |

O erro diminui a cada refino. O teste `test_s3_plate_convergence` exige erro ≤5% a partir de 16×16 e redução monotônica do erro nas duas placas.

---

## 4. Suíte de Testes e Regressão

### Resultados iniciais (antes do rebase)

- **Suíte completa no Docker (`edss/fenicsx:dev`):** **337 passed, 0 failed** (312 anteriores + 25 novos em `tests/test_phase10_shells_beams.py`).
- **Regressão exemplos 0001–0008:** todos os 8 exemplos passaram com resultados idênticos à linha de base.
- **Regressão RODAS (`--profile fc --units mm-N-MPa-t-s --solver cg-gamg --rtol 1e-10`):**
  - `ALWHEEL-STATIC-02.inp`: `u_max = 1.5246356158785555` (ref `1.5246356158785555`, diff `0.000e+00`).
  - `DEMO-RODAGEN-STATIC-02.inp`: `u_max = 0.35310747627628364` (ref `0.35310747627628364`, diff `0.000e+00`).

### Verificação após rebase sobre dev b9e89b0

Conflitos do rebase em src/inp_capabilities.py, src/inp_parser.py e src/run_from_inp.py, resolvidos mantendo F6, F7, F8 e F10.

- **Suíte completa no Docker (edss/fenicsx:dev, montagem em /app):** **379 passed, 0 failed** (348 da dev + 31 da Fase 10, incluindo 6 novos nesta rodada).
- **Regressão exemplos 0001–0008:** 8/8 com exit 0; passos, VTU e reações idênticos à referência da dev b9e89b0.
- **Rodas (--profile fc --units mm-N-MPa-t-s --solver cg-gamg --rtol 1e-10):**
  - ALWHEEL-STATIC-02.inp: u_max = 1.5246356158785555 (idêntico).
  - DEMO-RODAGEN-STATIC-02.inp (refino): u_max = 0.35310747627628364 (idêntico).

---

### Verificação após rebase sobre dev 3e1e978 (F9)

Conflitos em `src/inp_capabilities.py`, `src/inp_parser.py` e `docs/historico/PLANO_AGILE_CARTAS_CCX.md`, resolvidos mantendo F6, F7, F8, F9 e F10.

- **Suíte completa no Docker:** **410 passed, 0 failed** (10 testes novos: recusas, aviso de PIPE e convenção de normal).
- **Regressão exemplos 0001–0008:** 8/8 com exit 0; passos, VTU e reações idênticos à referência do dev com F8 (`mdf24/reg`).
- **Rodas:** ALWHEEL-STATIC-02 `u_max = 1.5246356158785555`; DEMO-RODAGEN-STATIC-02 (refino) `u_max = 0.35310747627628364`. Ambas idênticas.

---

## 5. Pendências / Backlog

- Treliças (`T3D2`, `T3D3`), `*NODAL THICKNESS`, `OFFSET != 0`, casca composta (`COMPOSITE`), `*MEMBRANE SECTION`, conexão casca + sólido e `NLGEOM` estrutural permanecem recusados por D1 para fases futuras.
- Validação final do Luiz e merge da branch `fase10` em `dev`.
- Incluir `S_mid` no CSV de cascas (atualmente disponível no VTU).
- Gravar tensões nos pontos da seção de viga (equivalente a `*EL PRINT, S`).
- Implementar `*TIE` e `*CONTACT PAIR` para cascas e vigas; por enquanto, essas combinações são recusadas.
- Resolvido na F11a: `*NORMAL` oposto à conectividade da casca é recusado antes do solve com exit 2.
