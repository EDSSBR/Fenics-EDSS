# Fase 6 — Térmica (memorial)

**Branch:** fase6 (worktree /home/valdir/mike-tmp/fenics-f6), criada a partir de dev 1f10178 (Fases 0–4).
**Data:** 30/12/2026 (America/Sao_Paulo, UTC-3). **Status:** implementada, aguardando validação do Luiz. Commits locais, sem push e sem merge.
**Referência:** CalculiX 2.23 (ubuntu-calculix:condaforge-2.23).

## 1. Retomada

O trabalho anterior parou por volta de 13:32 por falta de créditos, sem commit. Estavam alterados src/inp_units.py (fatores térmicos), src/fc_body.py (densidade exigida no transiente) e src/inp_parser.py (cartas térmicas, tabelas de temperatura, effective_steps), e havia o novo src/fc_thermal.py. src/inp_capabilities.py, src/run_thermal.py e src/run_from_inp.py estavam intactos. Todos os arquivos eram Python válido. O sigma_from_strain citado no plano não estava em fc_body.py; foi criado em StaticContext (run_from_inp.py).

## 2. Unidades (D8)

Sistema interno mm–N–t–s, pela tabela de unidades consistentes do CCX:
- condutividade: mW/(mm·K) = t·mm/(s³·K); de m–N–kg–s o fator é 1;
- calor específico: mm²/(s²·K); fator 1e6 a partir de m–N–kg–s;
- potência (*CFLUX, RFL): mW = N·mm/s; fator 1000;
- fluxo superficial (*DFLUX S, HFL) e coeficiente de filme: mW/mm² e mW/(mm²·K); fator 1e-3;
- fluxo volumétrico (*DFLUX BF): mW/mm³; fator 1e-6;
- Stefan-Boltzmann: fator 1e-3.
As tabelas de temperatura de condutividade, calor específico, densidade e elasticidade são convertidas linha a linha.

## 3. Implementado

(a) Condução permanente: *HEAT TRANSFER, STEADY STATE, *CONDUCTIVITY (inclusive tabela de temperatura, com Newton), *BOUNDARY no dof 11, *CFLUX, *DFLUX (S1..S6 e BF), *FILM (F1..F6), *INITIAL CONDITIONS, TYPE=TEMPERATURE. Saídas NT, HFL (média DG0 nos pontos do CCX) e RFL. Elementos C3D4, C3D6, C3D8, C3D10, C3D20 e C3D20R; C3D20/C3D20R usam a base serendipity nodal. Superfícies TYPE=ELEMENT são expandidas.

(b) Estática com carga térmica: *TEMPERATURE, *EXPANSION (ISO, ORTHO e ANISO, com ZERO= e tabela de temperatura), *INITIAL CONDITIONS, TYPE=TEMPERATURE. eps_th(T) = alpha(T)(T − T_zero) − alpha(T_init)(T_init − T_zero), como o CCX. A tensão gravada é C:(eps(u) − eps_th). Expansão ortotrópica/anisotrópica é girada pela *ORIENTATION (retangular ou cilíndrica). *ELASTIC isotrópico dependente de temperatura com campo de temperatura é interpolado na temperatura média dos nós do elemento (D10). As reações seguem o CCX: o vetor de reações usa a tensão total e o equilíbrio não conta a carga térmica equivalente como carga aplicada.

(c) Transiente: *HEAT TRANSFER, DIRECT com incremento fixo, *SPECIFIC HEAT (inclusive tabela), capacidade rho·cp com Euler implícito. Sem DIRECT o CCX aumenta o incremento automaticamente; esse caso é recusado (exit 2). *DENSITY e *SPECIFIC HEAT são obrigatórios no transiente (sem densidade padrão da água).

## 4. Recusado (exit 2, D1)

- *RADIATE e *VIEWFACTOR (o código de radiação existe em fc_thermal.py, mas não foi validado contra o CCX).
- *HEAT TRANSFER transiente sem DIRECT; parâmetro DELTMX.
- *COUPLED / *UNCOUPLED TEMPERATURE-DISPLACEMENT; passos mecânicos e térmicos no mesmo deck.
- *DENSITY dependente de temperatura.
- *ELASTIC ortotrópico/anisotrópico dependente de temperatura com campo de temperatura.
- *TEMPERATURE em passo térmico; *CFLUX/*DFLUX/*FILM fora de passo térmico.
- *TEMPERATURE em passo com *EQUATION/*SPRING/*RIGID BODY.
- *BOUNDARY com AMPLITUDE em transiente.
- *INITIAL CONDITIONS com TYPE diferente de TEMPERATURE.

## 5. Comparação com o CCX 2.23

Decks sintéticos em /home/valdir/mike-tmp/f6-work/syn. Diferença nodal máxima relativa à escala do campo.

| Caso | C3D4 | C3D8 | C3D10 | C3D20 |
|---|---|---|---|---|
| Barra, condução permanente (T 100 → 0) | 7e-16 | 1e-15 | 4e-15 | 2e-14 |
| Barra com *FILM na face x=L (h=5, T∞=0) | 7e-15 | 2e-15 | 3e-14 | 5e-14 |
| Barra presa nas pontas (só ux), ΔT=100, deslocamento | 1,2e-7 | 7e-8 | 2,4e-7 | 1,2e-7 |
| Idem, ortotrópico (*EXPANSION, TYPE=ORTHO) | 1,1e-7 | 1,7e-7 | 1,6e-7 | 3,7e-7 |
| Bloco totalmente preso, ΔT=100, σxx | −630,0 = CCX | −630,0 = CCX | −630,0 = CCX | −630,0 = CCX |
| Idem, ortotrópico, σxx | −678,4615 = CCX | −678,4615 = CCX | −678,4615 = CCX | −678,4615 = CCX |
| Transiente DIRECT, dt=0,5, até t=5 (diferença absoluta) | 5,7e-2 K | 2,8e-2 K | 6,8e-4 K | 5,2e-4 K |

No bloco totalmente preso, σ = −E/(1−2ν)·α·ΔT = −630 MPa (isotrópico).

Catálogo: 0007 t_max = 100; 0036 (*DFLUX), 0037 (*CFLUX) e 0038 (*FILM), todos C3D20R, NT igual ao .dat.ref na precisão de impressão (−2, −1, 0; 0037: −2,4, −1,2, 0); 0033 (*EXPANSION, dois materiais) deslocamento com erro máximo 5,0e-10 (relativo 5,3e-8).

## 6. Suíte e regressão

- Suíte no Docker edss/fenicsx:dev: 265 passaram, 0 falhas. Testes da F0/genérico ajustados: *EXPANSION com física térmica agora aceito; *ELASTIC isotrópico dependente de temperatura com campo de temperatura agora aceito; transiente sem *SPECIFIC HEAT recusado; *PHYSICAL CONSTANTS e *EXPANSION não são mais metadados ignorados.
- Regressão 0001–0006 e 0008: arquivos e passos idênticos à base. 0007: t_max = 100,0; mudam apenas a lista de campos honrados (agora NT, HFL, RFL) e os arquivos extras de HFL/RFL.
- Rodas (--profile fc --units mm-N-MPa-t-s --solver cg-gamg --rtol 1e-10): ALWHEEL 1.5246356158785555 e RODAGEN 0.35310747627628364, iguais às referências.

## 7. Pendências

- Transiente em C3D4/C3D8 difere do CCX em até 0,057 K (0,06% de 100 K), abaixo de 1%, mas não na precisão de impressão; provável diferença na matriz de capacidade. Investigar.
- Incremento automático do transiente (sem DIRECT) e DELTMX não implementados.
- Radiação não validada.
- Tensões térmicas com vínculos lineares da F2 recusadas.
- Tensões com ORIENTATION continuam gravadas como no dev atual; a F4.1 (cauchy_stress_local) entra por outro trabalho.
