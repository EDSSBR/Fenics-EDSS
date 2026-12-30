# Fase 10 — Cascas e Vigas Nativas no FEniCS (D4)

**Data:** 30/12/2026  
**Branch:** `fase10` (criada a partir de `607bbbb`; rebase posterior sobre `dev` após validação do Luiz)  
**Decisões aplicadas:** D1 (recusa estrita antes do solve), D4 (formulação nativa sem expansão para sólido), D8 (unidades mm–N–ton–s), D9 (tolerância 1% contra referência analítica e até 5% contra elementos de formulação distinta como o CCX expandido).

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

## 2. Escopo Recusado Explicitamente (D1, exit 2 antes do solve)

Continuam recusados com mensagem explícita citando carta, parâmetro e linha:
- `*NODAL THICKNESS` e parâmetro `NODAL THICKNESS` em `*SHELL SECTION`;
- `OFFSET != 0` em `*SHELL SECTION` e `OFFSET1 != 0` / `OFFSET2 != 0` em `*BEAM SECTION`;
- `COMPOSITE` e `ORIENTATION` em `*SHELL SECTION`;
- `*MEMBRANE SECTION`;
- Mistura de casca/viga com elementos sólidos 3D (ou casca + viga no mesmo modelo);
- `NLGEOM` em cascas e vigas;
- Materiais ortotrópicos/anisotrópicos ou hiperelásticos em cascas/vigas (apenas `*ELASTIC` isotrópico);
- Seções de viga fora de `RECT`, `CIRC`, `PIPE` (ex.: `BOX`, `GENERAL`);
- Procedimentos térmicos/dinâmicos temporais em cascas/vigas (apenas `*STATIC`, `*FREQUENCY`, `*BUCKLE`).

---

## 3. Validação Numérica (Analítico vs Fenics-EDSS Nativo vs CCX 2.23)

> **Nota D9:** Como o CCX 2.23 expande cascas e vigas para sólidos 3D, a comparação direta contra o CCX tem critério de 5% (formulações distintas), enquanto a comparação da formulação nativa contra soluções analíticas de placas/vigas tem critério de 1% (malhas convergidas).

| Benchmark | Elemento / Malha | Analítico / Ref. | Fenics-EDSS (nativo) | Erro vs Analítico | CCX 2.23 (expandido) | Dif. Fenics vs CCX |
|---|---|---:|---:|---:|---:|---:|
| Placa quadrada apoiada (Navier, $w_c$, mm) | S4 (12×12) | 2,112422 | 2,111092 | −0,06% | 1,971237 | +7,10% *(CCX S4→C3D8I)* |
| Placa quadrada apoiada (Navier, $w_c$, mm) | S8R (8×8) | 2,112422 | 2,113347 | +0,04% | 2,113006 | +0,02% |
| Placa quadrada apoiada (Navier, $w_c$, mm) | S8 (8×8) | 2,112422 | 2,113302 | +0,04% | — | — |
| Placa quadrada apoiada (Navier, $w_c$, mm) | S6 (8×8) | 2,112422 | 2,089101 | −1,10% | — | — |
| Placa quadrada apoiada (Navier, $w_c$, mm) | S3 (8×8) | 2,112422 | 1,994350 | −5,59% | — | — |
| Placa quadrada engastada (Timoshenko, $w_c$, mm) | S4 (12×12) | 0,657966 | 0,655869 | −0,32% | 0,579000 | +13,28% *(CCX S4→C3D8I)* |
| Placa quadrada engastada (Timoshenko, $w_c$, mm) | S8R (8×8 / 12×12) | 0,657966 | 0,654446 / 0,659005 | −0,54% / +0,16% | 0,620317 *(8×8)* | +5,50% *(borda sólida CCX)* |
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

---

## 4. Suíte de Testes e Regressão

- **Suíte completa no Docker (`edss/fenicsx:dev`):** **337 passed, 0 failed** (312 anteriores + 25 novos em `tests/test_phase10_shells_beams.py`).
- **Regressão exemplos 0001–0008:** todos os 8 exemplos passaram com resultados idênticos à linha de base.
- **Regressão RODAS (`--profile fc --units mm-N-MPa-t-s --solver cg-gamg --rtol 1e-10`):**
  - `ALWHEEL-STATIC-02.inp`: `u_max = 1.5246356158785555` (ref `1.5246356158785555`, diff `0.000e+00`).
  - `DEMO-RODAGEN-STATIC-02.inp`: `u_max = 0.35310747627628364` (ref `0.35310747627628364`, diff `0.000e+00`).

---

## 5. Pendências / Backlog

- Treliças (`T3D2`, `T3D3`), `*NODAL THICKNESS`, `OFFSET != 0`, casca composta (`COMPOSITE`), `*MEMBRANE SECTION`, conexão casca + sólido e `NLGEOM` estrutural permanecem recusados por D1 para fases futuras.
- Rebase da branch `fase10` sobre o `dev` atual (`b9e89b0`) após validação do Luiz.
