# Fase 0 — Validador Estrito, `*DENSITY` e Unidades (Memorial)

**Data:** 30/12/2026 (America/Sao_Paulo, UTC-3)  
**Branch:** `dev` (sobre `25c6091`; `*DENSITY`/GRAV/CENTRIF/unidades já commitados em `a8d7847`, validador estrito aprovado com ressalvas pelo Luiz em 30/12/2026; correções em `FASE_01_estatica_completa.md`, seção 7)  
**Plano de referência:** `docs/historico/PLANO_AGILE_CARTAS_CCX.md` v1.0

---

## 1. O que foi implementado

### 1.1 `*DENSITY`, cargas de corpo (`GRAV`/`CENTRIF`) e unidades (commit `a8d7847`)
- **`*DENSITY` (`src/inp_parser.py`, `src/fc_body.py`):** lida e armazenada no material e registrada no manifesto (`run_manifest.json`). Deixou de ser ignorada silenciosamente. Quando a análise exige massa (`GRAV`/`CENTRIF`) e o deck não define `*DENSITY`, aplica-se o padrão de água (`1,0e-9 t/mm³`) com aviso explícito (`density_source: default_agua`, decisão **D7**). Tabelas dependentes de temperatura (> 1 linha ou coluna de temperatura) ou parâmetros em `*DENSITY` são recusados antes do solve citando carta, material e linha (**D10**).
- **Unidades (`src/inp_units.py`, decisão D8):** o Fenics-EDSS resolve sempre em `mm–N–t–s` (MPa). Indicação explícita de outro sistema coerente (ex.: `m–N–kg–s`) converte a entrada com aviso no manifesto; indicação do próprio `mm–N–t–s` não gera aviso; indicações parciais ou ambíguas são recusadas com erro explícito.
- **Cargas de corpo `*DLOAD` `GRAV` e `CENTRIF` (`src/fc_body.py`):** implementadas para C3D4, C3D8 e C3D10 na estática linear (detalhadas também no memorial da Fase 1).

### 1.2 Validador estrito pré-solve (decisão D1 — etapa atual)
- **Whitelist de parâmetros por carta (`ALLOWED_PARAMS` em `src/inp_capabilities.py`):** toda carta suportada possui lista explícita de parâmetros permitidos. Qualquer carta fora de `IMPLEMENTED_KEYWORDS`/`IGNORED_KEYWORDS` ou qualquer parâmetro fora de `ALLOWED_PARAMS` é recusado **antes do solve** com `exit 2`, citando **linha, carta e parâmetro**.
- **Recusa de parâmetros antes ignorados sem erro (issue #3):**
  - `*NODE, SYSTEM=` e `*NODE, INPUT=`;
  - `*STEP, AMPLITUDE=`;
  - `*SOLID SECTION, ORIENTATION=`;
  - `*STATIC, DIRECT` e `*STATIC, SOLVER=`;
  - `*NODE FILE, FREQUENCY=` / `GLOBAL=` e `*EL FILE, FREQUENCY=` / `GLOBAL=`. Essa recusa de `GLOBAL=` vale somente para `*NODE FILE` e `*EL FILE`; `*EL PRINT, GLOBAL=YES` é aceito, corretamente, e `*EL PRINT, GLOBAL=NO` é recusado;
  - `*ELASTIC` dependente de temperatura (mais de uma linha de dados ou 3ª coluna de temperatura — **D10**).
- **Avaliação dos itens do deck do FreeCAD:**
  - `*HEADING`: texto descritivo (também usado pela detecção de unidades D8) — **aceito**.
  - `*STEP, INC=N`: **aceito somente em estática linear** (`N >= 1`, onde a solução é em um único sistema linear e o limite de incrementos não altera o resultado); **recusado em `NLGEOM`** ou com `INC < 1`.
  - `*OUTPUT, FREQUENCY=1`: **aceito somente para `FREQUENCY=1`** (saída no passo único da estática linear); qualquer outro valor é recusado.
  - **Linhas de dados sob `*OUTPUT`:** atualmente geram erro explícito somente com `profile_fc=True` (`--profile fc`). No perfil genérico, essas linhas são descartadas sem erro (`src/inp_parser.py`, tratamento de `key == "OUTPUT"`). Pendência registrada no backlog da Fase 1.
  - `*EXPANSION`: **aceito somente em deck puramente mecânico sem física térmica** (registrado em `ignored_items` no manifesto); **recusado** se houver qualquer carta térmica (`*HEAT TRANSFER`, `*TEMPERATURE`, `*INITIAL CONDITIONS`, `*DFLUX`, `*CFLUX`, `*FILM`, `*RADIATE`, acoplamento termo-mecânico).
  - `*PHYSICAL CONSTANTS`: **aceito somente em estática mecânica ou condução estacionária pura** (registrado em `ignored_items`); **recusado** se houver `*RADIATE`, `*FILM`, `*VIEWFACTOR` ou cartas de fluido/CFD.
- **Validação de campos de saída antes do solve (`IMPLEMENTED_OUTPUT_FIELDS`):** `NT`, `PEEQ`, `HFL`, `CSTRESS` etc. em `*NODE FILE`, `*EL FILE`, `*NODE PRINT` e `*EL PRINT` são validados em `validate_capabilities` antes do solve, com mensagem citando linha, campo e carta (removendo o falso aviso `"Perfil FC recusa a run"` fora do perfil FC).
- **Correção da mensagem de `C3D20R`:** elementos não implementados (como `C3D20R` com 20 nós em múltiplas linhas) não falham mais no parser como `"elemento ... incompleto (17 nos)"`; passam para `validate_capabilities` e reportam `L<n>: *ELEMENT, TYPE=C3D20R: elemento C3D20R nao implementado no FenicsEDSS`.
- **Recusa explícita de CFD e eletromagnetismo (D3):** mantida em `NOT_IMPLEMENTED_KEYWORDS`.

---

## 2. Cartas e parâmetros cobertos e recusados

### Cobertos na Fase 0 (`ALLOWED_PARAMS`)
| Carta | Parâmetros permitidos | Observação |
|---|---|---|
| `*NODE` | `NSET` | `SYSTEM=`, `INPUT=` recusados |
| `*ELEMENT` | `TYPE`, `ELSET` | `TYPE` apenas `C3D4`, `C3D8`, `C3D10` |
| `*NSET`, `*ELSET` | `NSET`/`ELSET`, `GENERATE` | — |
| `*HEADING` | nenhum | Texto + detecção de unidades (D8) |
| `*MATERIAL` | `NAME` | Container de propriedades (D10) |
| `*ELASTIC` | `TYPE` (`ISO`/`ISOTROPIC`) | 1 linha constante; tabela de temperatura recusada |
| `*DENSITY` | nenhum | 1 linha constante; tabela de temperatura recusada |
| `*CONDUCTIVITY` | `TYPE` (`ISO`/`ISOTROPIC`) | — |
| `*HYPERELASTIC` | `NEO HOOKE` / `NEO-HOOKE` / `NEOHOOKE` | Outras formas e >1 linha recusadas |
| `*SOLID SECTION` | `ELSET`, `MATERIAL` | `ORIENTATION=` recusado |
| `*BOUNDARY`, `*CLOAD`, `*DLOAD` | `OP` (`NEW`/`MOD`), `AMPLITUDE` | `AMPLITUDE` implementado na Fase 1; `*BOUNDARY, AMPLITUDE=` fora de `*STEP` recusado |
| `*STEP` | `NLGEOM` (`YES`/`NO`), `INC` | `INC` apenas em estática linear; `AMPLITUDE=` recusado |
| `*STATIC` | `NLGEOM` (ignorado como no CCX) | `DIRECT`, `SOLVER=` recusados |
| `*HEAT TRANSFER` | `STEADY STATE` (obrigatório) | Transiente recusado |
| `*END STEP` | nenhum | — |
| `*NODE FILE`, `*EL FILE` | nenhum | `FREQUENCY=`, `GLOBAL=` recusados (só nestas cartas) |
| `*NODE PRINT` | `NSET`, `TOTALS` (`YES`/`NO`/`ONLY`) | — |
| `*EL PRINT` | `ELSET`, `GLOBAL` (apenas `YES`) | `GLOBAL=NO` recusado |
| `*OUTPUT` | `FREQUENCY` (apenas `1`) | Outros valores recusados; linhas de dados sob `*OUTPUT` recusadas somente no perfil FC |
| `*EXPANSION` | `ZERO`, `TYPE` (`ISO`/`ISOTROPIC`) | Aceito só sem física térmica |
| `*PHYSICAL CONSTANTS` | `ABSOLUTE ZERO`, `STEFAN BOLTZMANN`, `NEWTON GRAVITY` | Aceito só sem radiação/convecção/CFD |

### Campos de saída permitidos antes do solve
- Estática mecânica: `U`, `S`, `E`, `RF`, `PRINCIPAL`, `VON_MISES`.
- Condução térmica estacionária: `NT`.
- Qualquer outro campo (`NT` em mecânica, `PEEQ`, `HFL`, `CSTRESS`, `U`/`S` em térmica etc.): recusado antes do solve com `exit 2`.

---

## 3. Exemplos e regressões verificados

- **Exemplos do repositório (`0001`–`0008`):** todos os 8 executados após as alterações com resultados idênticos à baseline `25c6091`.
- **Rodas de referência (montadas somente leitura):**
  - `ALWHEEL-STATIC-02.inp` (476.960 C3D4, `--profile fc --solver cg-gamg --rtol 1e-10`): `|U|_max = 1,524636 mm`, `RFy = +5000,000000 N` (`||r||/||b|| = 8,43e-11`) — idêntico.
  - `DEMO-RODAGEN-STATIC-02.inp` (3.019.484 C3D4, `--profile fc --solver cg-gamg --rtol 1e-10`): `|U|_max = 0,353107 mm` (`0,35310748 mm`), `RFy = +5000,000000 N` (`||r||/||b|| = 7,61e-11`) — idêntico à referência congelada (`0,353107 mm`).
- **Exemplos de `*DENSITY` / `GRAV` / `CENTRIF`:** `0011 - DENSITY_achtelg` e `0012 - DLOAD_achtelc` (adaptados a C3D4/C3D8/C3D10 em `tests/test_body_density_units.py` e validados contra o CCX 2.23).
- **Regressão da issue #3 (`tests/test_strict_validator_f0.py`):** 24 testes cobrindo todos os parâmetros ignorados, `*ELASTIC` dependente de temperatura, itens FreeCAD, campos de saída pré-solve, `C3D20R` e código de saída `2` na CLI.

---

## 4. Tabela de comparação com o CalculiX 2.23

### 4.1 `*DENSITY`, `GRAV`, `CENTRIF` e unidades (Nitro, CCX 2.23, commit `a8d7847`)
| Caso | C3D8 dif. U / RF | C3D4 dif. U / RF | C3D10 dif. U / RF |
|---|---|---|---|
| `GRAV` (`9810 mm/s²`, `rho=7,85e-9`) | `3,95e-10` / `4,17e-08` | `5,21e-11` / `3,09e-07` | `5,02e-10` / `4,98e-08` |
| `CENTRIF` (`omega²=1e6`, eixo `z`) | `4,89e-09` / `3,11e-05` | `4,93e-09` / `4,86e-05` | `5,17e-09` / `4,61e-05` |
| `GRAV` sem `*DENSITY` (D7 água `1e-9`) | `4,41e-11` / `4,94e-09` | `4,60e-11` / `4,29e-08` | `4,97e-11` / `4,99e-09` |
| `GRAV` em `m–N–kg–s` convertido (D8) | `3,95e-10` / `4,17e-08` | `5,04e-11` / `3,09e-07` | `4,99e-10` / `4,98e-08` |
| `CENTRIF` em `m–N–kg–s` convertido (D8) | `4,89e-09` / `3,11e-05` | `4,93e-09` / `4,86e-05` | `5,17e-09` / `4,61e-05` |

### 4.2 Regressão dos exemplos `0001`–`0008` e das duas rodas (após validador estrito)
| Modelo | Passo | `|U|_max` (mm) ou `T_max` | Status |
|---|---|---|---|
| `0001 - Beam_2elem` | 1 | `0,342419` mm | Idêntico |
| `0002 - Beam_dload` | 1 | `0,027659` mm | Idêntico |
| `0003 - Beam_hyper` | 1 | `30,848171` mm | Idêntico |
| `0004 - Beam_multimat` | 1 | `0,444563` mm | Idêntico |
| `0005 - Beam_multistep` | 1 / 2 | `0,117933` / `0,410903` mm | Idêntico |
| `0006 - Beam_nset` | 1 | `0,342419` mm | Idêntico |
| `0007 - Beam_thermal` | 1 | `T_max = 100,0` | Idêntico |
| `0008 - Simple_beam` | 1 | `0,655084` mm | Idêntico |
| `ALWHEEL-STATIC-02` (476k C3D4) | 1 | `1,524636` mm (`RFy = 5000,0 N`) | Idêntico |
| `DEMO-RODAGEN-STATIC-02` (3,02M C3D4) | 1 | `0,353107` mm (`RFy = 5000,0 N`) | Idêntico |

---

## 5. Decisões aplicadas

- **D1:** recusa explícita (`exit 2`, citando linha, carta e parâmetro) para qualquer carta, parâmetro ou campo de saída não implementado.
- **D3:** CFD e eletromagnetismo recusados explicitamente.
- **D7:** ausência de `*DENSITY` quando necessária cai no padrão de água (`1,0e-9 t/mm³`) com aviso explícito.
- **D8:** cálculo sempre em `mm–N–t–s`; unidade explícita diferente converte com aviso; ambígua é recusada.
- **D9:** tolerância <= 1% contra CCX 2.23, precisão de impressão do CCX como regressão interna na estática linear.
- **D10:** `*MATERIAL` aceita apenas propriedades isotrópicas constantes (`*ELASTIC`, `*DENSITY`, Neo-Hooke); tabelas de temperatura recusadas até a Fase 6.

---

## 6. Limitações e itens para fases futuras

- `*NODE, INPUT=` (inclusão específica de nós) permanece recusado na Fase 0; a inclusão genérica `*INCLUDE, INPUT=` foi entregue na Fase 1.
- `*NODE, SYSTEM=` e `*SOLID SECTION, ORIENTATION=` ficam para a **Fase 4** (sistemas locais de coordenadas).
- Tabelas de temperatura em `*ELASTIC`, `*DENSITY`, `*EXPANSION` e física termo-mecânica ficam para a **Fase 6**.
- Elementos `C3D20`/`C3D20R`/`C3D8R`/`C3D8I`/`C3D6`/`C3D15` e malhas mistas ficam para a **Fase 3**.
- `*STEP, INC=` em passos `NLGEOM` e `*STATIC, DIRECT`/`SOLVER=` ficam para a **Fase 8**.
