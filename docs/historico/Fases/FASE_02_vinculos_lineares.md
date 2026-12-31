# Fase 2 — Vínculos Lineares e Molas (Memorial)

**Data:** 30/12/2026 (America/Sao_Paulo, UTC-3)  
**Cópia isolada:** `/home/valdir/mike-tmp/fenics-f2` (patch em `/home/valdir/mike-tmp/fenics-f2/FASE2.patch`). Essa cópia partiu de um estado anterior das Fases 0 e 1 e **não continha** as correções do commit `6ad8810` em `fc_pressure.py`, `inp_parser.py` e `inp_capabilities.py`.  
**Commit:** a Fase 2 é commitada em `dev` a partir da working tree do repositório `/mnt/MAIN/001_EDSS/GIT_PJR/FemEDSS/Fenics-EDSS`, sobre `6ad8810`, com as correções das Fases 0 e 1 preservadas.  
**Plano de referência:** `docs/historico/PLANO_AGILE_CARTAS_CCX.md` v1.0

---

## 1. O que foi implementado e escolha arquitetural

### 1.1 Escolha da formulação no DOLFINx (eliminação via matriz de transformação `T`)
Foi criada a engine dedicada `src/fc_constraints.py` baseada em **eliminação algébrica exata por matriz de transformação esparsa `T`** (`u_ext = T u_ind + u_0`, `K_red = T^T K_ext T`, `f_red = T^T (f_ext - K_ext u_0)`), em vez de multiplicadores de Lagrange, por três motivos objetivos:
1. **Preserva simetria e positividade definida (SPD):** `K_red` é estritamente SPD e menor que `K_ext`, funcionando tanto com `LU` (MUMPS) quanto com o solver iterativo `CG+GAMG` (`KSPCG`) — validado nos testes automatizados em ambos os solvers. Multiplicadores de Lagrange produzem um sistema indefinido em ponto de sela, incompatível com `CG+GAMG`.
2. **Semântica idêntica ao CalculiX 2.23 (`mpc.f` / `remastruct.f`):** o próprio CCX elimina o DOF dependente da matriz de rigidez.
3. **Suporte nativo a nós auxiliares fora da malha sólida:** constrói espaço estendido `N_ext = N_solid + 3 * N_aux` que acomoda extremidades livres de `SPRINGA`/`SPRING2`, `REF NODE` e `ROT NODE` de `*RIGID BODY` (incluindo nós internos gerados automaticamente quando omitidos) e nós dummy prescritos de `*EQUATION` não homogênea.

Adicionalmente, o mapeamento de nós sólidos em `src/fc_assembly.py` (`inp_node_to_geom`) e `src/fc_constraints.py` foi evoluído para **mapeamento topológico exato** via `domain.geometry.input_global_indices` e correspondência célula-a-célula `geom_dofmap <-> V.dofmap`, eliminando ambiguidades em **interfaces com nós coincidentes** (ex.: dois blocos unidos por `*EQUATION`, como `0017 - EQUATION_achtel2`, e futuramente `*TIE`/contato). Modelos sem vínculos continuam no caminho rápido original, sem sobrecarga.

### 1.2 Cartas implementadas (ordem de prioridade da Fase 2)
1. **`*EQUATION`:**
   - Restrições lineares homogêneas (`sum c_j u_j = 0`) e não homogêneas (via nó auxiliar com `*BOUNDARY` prescrito, como no CCX 2.23).
   - Expansão automática quando o 1º termo referencia um `NSET` (uma equação por nó do conjunto, CCX sec. 7.56).
   - Suporte a `*EQUATION, REMOVE` e `*EQUATION, REMOVE ALL` dentro de `*STEP` (etapas 2+).
   - Resolução exata de cadeias de equações, eliminando sempre o 1º termo de cada `*EQUATION` (DOF dependente), sem trocar o pivô, com erro explícito para restrições incompatíveis (`0 = rhs`).
2. **`*SPRING` (elementos `SPRINGA`, `SPRING1`, `SPRING2`):**
   - Rigidez linear constante (`SPRING1`: 1 nó, 1 DOF aterrado; `SPRING2`: 2 nós, 2 DOFs; `SPRINGA`: 2 nós, mola axial 3D ao longo de `e = (X_2 - X_1)/||X_2 - X_1||`).
   - Segue a regra do CCX 2.23 sec. 7.122 (detecção de linha de DOFs inteiros vs rigidez real com ponto decimal).
   - Conversão automática de unidades (**D8**) da rigidez `k` por `F / L` em `src/inp_units.py` (ex.: `N/m -> N/mm`).
   - Recusa explícita (D1/D10) para `NONLINEAR`, `ORIENTATION=`, rigidez dependente de temperatura (>1 linha ou 3ª coluna), comprimento nulo em `SPRINGA`, uso em `NLGEOM` ou passo térmico.
3. **`*RIGID BODY` (estática linear):**
   - Parâmetros `NSET=` ou `ELSET=` (mutuamente exclusivos), `REF NODE=` (padrão: origem `(0,0,0)`) e `ROT NODE=` (padrão: nó rotacional interno).
   - Cinemática linear de pequenas rotações: `u_p = u_ref + theta x (X_p - X_ref)`, onde os DOFs 1..3 de `ROT NODE` representam `(theta_x, theta_y, theta_z)` e `*CLOAD` em `ROT NODE` aplica momentos `(M_x, M_y, M_z)`.
   - Recusa explícita (D1) em `NLGEOM` (rotações finitas -> Fase 8), passo térmico, ou `ROT NODE` pertencente a elemento sólido (CCX sec. 7.113).
4. **`*MPC` (avaliação pelo manual CCX 2.23 sec. 7.92):**
   - Conforme o manual oficial do CCX 2.23 (seção 7.92), **`PLANE`, `STRAIGHT`, `BEAM` e `USER` são todos MPCs não lineares** que ativam automaticamente `NLGEOM` (a única exceção linear no CCX é `MEANROT`).
   - O parser lê `*MPC` e o validador recusa explicitamente (`exit 2`, D1) `PLANE`, `STRAIGHT`, `BEAM` e `USER` citando a seção 7.92 do CCX 2.23 (previstos para a Fase 8), e recusa `MEANROT` como ainda não implementado.

### 1.3 Equilíbrio global e reações
- Em cada passo resolvido por `fc_constraints.py` são verificados dois critérios numéricos antes de declarar sucesso:
  1. Equilíbrio no subespaço admissível: `||T^T (K_ext u_ext - f_ext)|| / ||f_red|| <= 1e-4`;
  2. Equilíbrio global de forças `R + F = 0` incluindo reações de `*BOUNDARY` (sólidos e auxiliares), forças de vínculos não homogêneos e reações ao solo de `SPRING1` / acoplamento cruzado de `SPRING2`.
- Deslocamentos e reações dos nós auxiliares (`REF NODE`, `ROT NODE`, nós de molas e nós dummy) são gravados em `run_manifest.json` (`aux_displacements`, `aux_reactions`, `constraints`).

---

## 2. Cartas e parâmetros aceitos e recusados

| Carta | Aceitos | Recusados (erro explícito pré-solve, exit 2) |
|---|---|---|
| `*EQUATION` | Definição pré-`*STEP` (homogênea, não homogênea via nó prescrito, `NSET` no 1º termo); `REMOVE` e `REMOVE ALL` em `*STEP` | DOF dependente com `*BOUNDARY`; mesmo DOF dependente em duas `*EQUATION`; DOFs fora de 1..3; coeficiente dependente nulo; nó/NSET inexistente; `NLGEOM`; passo térmico; sistema incompatível |
| `*SPRING` | `ELSET=` com elementos `SPRINGA`, `SPRING1`, `SPRING2` e rigidez linear constante | `NONLINEAR`; `ORIENTATION=`; rigidez dependente de temperatura (D10); rigidez negativa; `SPRINGA` de comprimento nulo; `NLGEOM`; passo térmico |
| `*RIGID BODY` | `NSET=` ou `ELSET=` (exclusivos), `REF NODE=`, `ROT NODE=` (opcionais) | Ambos ou nenhum de `NSET`/`ELSET`; `ROT NODE` em elemento sólido; `NLGEOM`; passo térmico |
| `*MPC` | Nenhum tipo na estática linear | `PLANE`, `STRAIGHT`, `BEAM`, `USER` (não lineares no CCX 2.23 sec. 7.92 -> Fase 8); `MEANROT` (ainda não implementado) |

---

## 3. Exemplos usados (adaptações em `/tmp/mike-mdf15-val`; originais intocados)

1. **`0017 - EQUATION_achtel2`** (original usa `C3D20R` [Fase 3]): adaptado para dois blocos coincidentes unidos por `*EQUATION` em `C3D8`, `C3D4` e `C3D10` + deck sintético `syn_eq_nonhom_remove_c3d8` (`*EQUATION` não homogênea via nó dummy + `NSET` + `*EQUATION, REMOVE` no Passo 2).
2. **`0018 - MPC_beammpc`** (original usa `*MPC BEAM` + `C3D20R`): registrado que `BEAM` (assim como `PLANE` e `STRAIGHT`) é MPC não linear no CCX 2.23 sec. 7.92 e liga `NLGEOM`; validada a recusa explícita D1 em `tests/test_phase2_constraints.py`.
3. **`0019 - RIGID_BODY_beamrb`** (original usa `C3D20R` e `NLGEOM`): adaptado para viga engastada em estática linear (`C3D8`, `C3D4`, `C3D10`) com 2 passos — Passo 1 rotação prescrita em `ROT NODE` (`0,01 rad`) e Passo 2 momento aplicado em `ROT NODE` (`My = 500`) + cortante em `REF NODE` (`Fz = -100`).
4. **`0020 - SPRING_FREQUENCY_spring3`** (original tem Passo 1 `STATIC NLGEOM` + Passo 2 `FREQUENCY` [Fase 5]): usada a parte estática linear exata (`SPRINGA` + `C3D8` + `*EQUATION` de 5 termos), mais variantes `C3D4` e `C3D10`, e deck sintético `syn_spring1_2_oblique_c3d8` combinando `SPRING1`, `SPRING2` (DOFs cruzados 3 e 1) e `SPRINGA` oblíqua 3D.

---

## 4. Tabela de comparação com o CalculiX 2.23 (`ubuntu-calculix:condaforge-2.23`)

Comparação nó a nó (`L_inf` relativo de `(Ux, Uy, Uz)` em **todos os nós, incluindo auxiliares**):

| Caso | Passo | `max|U|` CCX 2.23 (mm) | `max|U|` Fenics-EDSS (mm) | Erro rel. máx. nodal | Status (D9 <= 1%) |
|---|---:|---:|---:|---:|---|
| `0017_equation_c3d8` | 1 | `1,644563e-02` | `1,644563e-02` | `0,000029%` | PASS |
| `0017_equation_c3d4` | 1 | `6,558270e-03` | `6,558270e-03` | `0,000008%` | PASS |
| `0017_equation_c3d10` | 1 | `5,238693e-02` | `5,238693e-02` | `0,000009%` | PASS |
| `syn_eq_nonhom_remove_c3d8` | 1 | `2,013872e-02` | `2,013872e-02` | `0,000003%` | PASS |
| `syn_eq_nonhom_remove_c3d8` | 2 | `2,000000e-02` | `2,000000e-02` | `0,000000%` | PASS |
| `0020_springa_c3d8` | 1 | `4,000707e-01` | `4,000707e-01` | `0,000012%` | PASS |
| `0020_springa_c3d4` | 1 | `3,200339e-01` | `3,200339e-01` | `0,000009%` | PASS |
| `0020_springa_c3d10` | 1 | `7,201355e-01` | `7,201355e-01` | `0,000007%` | PASS |
| `syn_spring1_2_oblique_c3d8` | 1 | `2,115425e-02` | `2,115424e-02` | `0,000023%` | PASS |
| `0019_rigid_body_c3d8` | 1 | `2,061553e-02` | `2,061553e-02` | `0,000020%` | PASS |
| `0019_rigid_body_c3d8` | 2 | `2,323630e-01` | `2,323630e-01` | `0,000017%` | PASS |
| `0019_rigid_body_c3d4` | 1 | `2,143173e-02` | `2,143174e-02` | `0,000022%` | PASS |
| `0019_rigid_body_c3d4` | 2 | `4,943425e-02` | `4,943425e-02` | `0,000010%` | PASS |
| `0019_rigid_body_c3d10` | 1 | `2,062303e-02` | `2,062303e-02` | `0,000022%` | PASS |
| `0019_rigid_body_c3d10` | 2 | `3,332870e-01` | `3,332870e-01` | `0,000015%` | PASS |

Todos os 15 passos ficaram entre **`0,000000%` e `0,000029%`** (exatamente a precisão de impressão de 6 algarismos do `.dat` do CCX 2.23). Regressão completa (`208 passed`, `0001`–`0008`, `ALWHEEL-STATIC-02` e `DEMO-RODAGEN-STATIC-02`) **idêntica bit a bit**.

---

## 5. Decisões aplicadas

- **D1:** recusa explícita de `*MPC` não lineares (`PLANE`, `STRAIGHT`, `BEAM`, `USER`), `*SPRING` não linear/orientação/temperatura, `*RIGID BODY` em `NLGEOM` e `*EQUATION` fora da estática linear.
- **D8:** rigidez de `*SPRING` convertida automaticamente por `F / L` para `mm–N–t–s` (testado em `m–N–kg–s`).
- **D9:** todos os 15 passos abaixo de `0,00003%` contra o CCX 2.23 (0 tentativas extras de ajuste).
- **D10:** apenas rigidez constante de mola; tabelas de temperatura recusadas até a Fase 6.

---

## 6. Limitações e itens para etapas seguintes

- **Item 5 da Fase 2 (pendente para próxima rodada):** `*TIE`, `*COUPLING`, `*KINEMATIC` e `*DISTRIBUTING` (vínculos baseados em `*SURFACE`) e `*MPC MEANROT` ficaram para a continuação da Fase 2.
- **Malha apenas de molas (sem nenhum elemento sólido):** recusada hoje porque o pipeline cria malha DOLFINx a partir de `model.elements`; suportável depois se houver demanda.
- **`*MPC` (`PLANE`, `STRAIGHT`, `BEAM`), `*RIGID BODY` com `NLGEOM` e `*SPRING, NONLINEAR`:** ficam para a **Fase 8** (não linear).
- **`*SPRING, ORIENTATION=`:** fica para a **Fase 4** (sistemas locais).
- **`*SPRING` dependente de temperatura:** fica para a **Fase 6**.
- **`0020` Passo 2 (`*FREQUENCY`):** fica para a **Fase 5** (modal).

---

## 7. Parecer do Luiz e correções (30/12/2026, 11:55, America/Sao_Paulo, UTC-3)

Luiz aprovou a Fase 2 **com ressalvas**. Ele reproduziu seis passos, todos coincidindo com o CCX entre 3e-8 e 2,9e-7, e os 11 testes da Fase 2 passaram. Fora do Docker, 227 de 229 testes passaram, com as duas falhas de ambiente já conhecidas.

1. **[Médio] DOF dependente repetido — corrigido.** Pela seção 7.56 do manual do CCX 2.23, o primeiro termo de `*EQUATION` é o DOF dependente. Antes, `build_transformation` trocava o pivô e resolvia casos conflitantes. Agora `validate_capabilities` recusa antes do solve, com `exit 2`, citando linha, nó e DOF, e `build_transformation` também recusa sem trocar o pivô:
   - **Dependente com `*BOUNDARY`.** CCX 2.23: `*ERROR in cascade: the DOF corresponding to node 1 in direction 1 is detected on the dependent side of a MPC and a SPC` (exit 201). FenicsEDSS: `L23: *EQUATION no 1, DOF 1 e dependente (1o termo) da equacao e tambem esta prescrito por *BOUNDARY no passo 1. ...` (exit 2). Teste: `test_equation_dependente_com_boundary_recusado_antes_do_solve`.
   - **Mesmo DOF dependente em duas equações.** CCX 2.23: `*ERROR reading *EQUATION: the DOF corresponding to node 2 in direction 3 is detected on the dependent side of two different MPC's` (exit 201). FenicsEDSS: `L26: *EQUATION no 2, DOF 3 e dependente (1o termo) de mais de uma *EQUATION; a anterior esta em L23. ...` (exit 2). Teste: `test_equation_mesmo_dof_dependente_em_duas_equacoes_recusado_antes_do_solve`.
   - A verificação considera `NSET` expandido e o estado efetivo de cada passo. `*BOUNDARY` em termo independente, cadeias de equações e `*BOUNDARY` aplicado depois de remover a equação continuam aceitos.
   - Se o conflito com `*BOUNDARY` surge somente a partir do segundo passo, o CCX 2.23 termina com exit 0 e, no teste feito, manteve o resultado da equação sem aplicar o `*BOUNDARY`. O FenicsEDSS recusa esse caso antes do primeiro passo (D1).
   - A correção vale para `*EQUATION`. As molas entram na matriz de rigidez e não geram equações. As equações internas de `*RIGID BODY` mantiveram o comportamento anterior. Verificou-se que o CCX 2.23 também recusa um `*RIGID BODY` com `*BOUNDARY` em nó do corpo e um `*EQUATION` cujo dependente pertence a um `*RIGID BODY`; o FenicsEDSS ainda aceita combinações desse tipo. Fica como pendência para o backlog.
2. **[Baixo] Origem do código — corrigido** no cabeçalho deste memorial.

Após as correções: suíte completa em `edss/fenicsx:dev` com **232 passed** (229 anteriores + 3 novos). Os 15 passos contra o CCX 2.23, incluindo `0019` e `0020`, repetiram exatamente a tabela da seção 4 (diferença máxima de `0,000029%`), com deslocamentos e reações idênticos aos da validação anterior.
