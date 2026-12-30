# Fase 6 — Térmica (memorial)

**Branch:** fase6 (worktree /home/valdir/mike-tmp/fenics-f6), criada a partir de dev 1f10178 (Fases 0–4) e rebaseada sobre dev fb4cd44 (Fases 0–5 + F4.1) e depois sobre dev 607bbbb (Fase 7 incluída).
**Data:** 30/12/2026 (America/Sao_Paulo, UTC-3). **Status:** concluída e aprovada pelo Luiz em 30/12/2026 (1157f55), com os ajustes finais da seção 9; integrada ao dev.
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

- Transiente em C3D4/C3D8 difere do CCX em até 0,057 K (0,06% de 100 K), abaixo de 1%, mas não na precisão de impressão; provável diferença na matriz de capacidade. Investigar. (Causa real identificada pelo Luiz: ver seção 8.)
- Incremento automático do transiente (sem DIRECT) e DELTMX não implementados.
- Radiação não validada.
- Tensões térmicas com vínculos lineares da F2 recusadas.
- Tensões com ORIENTATION continuam gravadas como no dev atual; a F4.1 (cauchy_stress_local) entra por outro trabalho.

## 8. Correções da revisão do Luiz (ec9be63 reprovada)

Decks e scripts do Luiz em /home/valdir/mike-tmp/luiz-f6-decks. Diferença nodal máxima absoluta contra o CCX 2.23.

### 8.1 Temperatura usada por elemento no CCX

O CCX não usa a mesma temperatura em todos os elementos (e_c3d.f para a deformação térmica; resultstherm.f para a condutividade, que é gravada em xstiff e lida por e_c3d_th.f na montagem):

| Elemento | Temperatura usada pelo CCX | Fenics-EDSS |
|---|---|---|
| C3D8 (e C3D8I) | média aritmética dos 8 nós do elemento | média dos nós (DG0) |
| C3D20 (integração completa) | lintemp / lintemp_th: aproximação trilinear da interpolação quadrática, igual à projeção L2 de T sobre os trilineares do elemento (confere com a tabela a 1,2e-8) | projeção L2 em DG1 |
| C3D10 | interpolação pelas funções de forma quadráticas | sem alteração |
| C3D4, C3D6, C3D20R | interpolação pelas funções de forma | sem alteração |

linscal10 (aproximação linear pelos cantos) só é chamada quando lakon(4:6)='10T', isto é, para C3D10T, que está fora do escopo. Aplicá-la ao C3D10 piorava k(T) de ~5e-6 K para 0,3–0,4 K, por isso o C3D10 ficou com a interpolação.

### 8.2 Antes e depois

| Item | Caso | Antes | Depois |
|---|---|---|---|
| 1. Deformação térmica C3D8 com gradiente | iso_grad, deslocamento | 2,789e-2 mm (45%) | 4,986e-9 mm |
| 1. Deformação térmica C3D8 com gradiente | ortho_grad (ORTHO, 30°), deslocamento | 3,014e-2 mm (30%) | 1,688e-8 mm |
| 2. Transiente, temperatura anterior nos nós com *BOUNDARY dof 11 | trans_c3d8, t=5 | 4,739 K | 4,254e-6 K |
| 2. Idem | trans_c3d10, t=5 | 0,2848 K | 4,998e-6 K |
| 2 e 3. Idem + capacidade do C3D4 com 1 ponto | trans_c3d4, t=5 | 6,036 K | 4,788e-6 K |
| 2. Primeiro incremento (dt=0,25 até 0,3) | tr_c3d8_1inc / tr_c3d4_1inc / tr_c3d10_1inc | 22,76 / 39,93 / 19,92 K | 4,793e-6 / 4,542e-6 / 4,989e-6 K |
| 4. k(T) C3D8 | steady_c3d8_kconst (CFLUX, DFLUX, FILM), contra CCX com CONTROLS 1e-8 | 3,686e-2 K | 4,970e-6 K |
| 4. k(T) C3D8 | steady_c3d8_kT_plain, contra CCX com CONTROLS 1e-8 | 4,562e-6 K | 4,562e-6 K |
| 4. k(T) C3D10 | steady_c3d10_kconst / steady_c3d10_kT_plain, contra CCX com CONTROLS 1e-8 | 5,003e-6 / 4,998e-6 K | iguais |

Causas reais do erro do transiente: (a) nos nós com *BOUNDARY no dof 11, a temperatura anterior ao primeiro incremento era a inicial, enquanto o CCX já aplica o valor prescrito antes do primeiro incremento; (b) a capacidade do C3D4 era integrada com a regra padrão do tetraedro, enquanto o CCX usa 1 ponto no centroide (mint3d=1, rho·cp·V/16 em cada entrada). O erro de 0,057 K registrado antes vinha de um salto de temperatura pequeno; com o salto de 20 para 120 K o erro chega a vários kelvin.

Sobre k(T): com a tolerância padrão, o CCX para a iteração com correção de temperatura de ~0,1%, e isso aparecia como diferença de 0,0068 K (plain) e 0,037 K (kconst). Com *CONTROLS, PARAMETERS=FIELD, 1e-8, o caso plain já batia antes da correção (4,6e-6 K); a correção da média aparece no caso com fluxo e filme (kconst).

Correção aplicada no transiente: antes do primeiro incremento, T anterior dos nós com *BOUNDARY dof 11 recebe o valor prescrito do deck. Correção da capacidade: termo rho·cp do C3D4 integrado com quadrature_degree=1, no caminho linear e no não linear.

### 8.3 Nome de saída com ponto (item 7)

O VTKFile do dolfinx troca a extensão a partir do último ponto do nome. Um job cp_0.5 gerava cp_0.vtu, e o arquivo de temperatura era sobrescrito pelo de RFL. Em job_io.step_output_base, os pontos do nome do job agora viram '_': cp_0.5 gera cp_0_5_1.pvd, cp_0_5_1_p0_000000.vtu (temperatura), cp_0_5_1_cell_* (HFL) e cp_0_5_1_rfl_* (RFL), distintos. step_output_base é comum a todas as fases, então a correção vale para todas; nomes sem ponto não mudam. cp_0.5 contra o CCX rodado com o próprio deck (cp=2,3e8): 4,520e-6 K. Observação: o job.inp da pasta ccx de cp_0.5 e de cpf05 do Luiz tem cp=4,6e8, diferente do deck (2,3e8); a referência usada aqui foi o CCX rodado com o deck real.

### 8.4 Testes novos

tests/test_phase6_luiz_fixes.py, com decks e referências CCX em tests/fixtures/f6_luiz:
- iso_grad e ortho_grad (deslocamento, tolerância 1e-6 mm);
- trans_c3d4, trans_c3d8, trans_c3d10 (temperatura final, tolerância 1e-4 K);
- steady_c3d8_kconst e steady_c3d8_kT_plain (referência CCX com CONTROLS 1e-8, tolerância 1e-4 K);
- cp_0.5: nomes de saída distintos e temperatura contra o CCX.
Tolerâncias acima do erro medido (≤ 1,7e-8 mm e ≤ 5e-6 K) e muito abaixo dos erros antes da correção.

### 8.5 Rebase, suíte e regressão

- Rebase de fase6 sobre dev fb4cd44. Conflitos em run_from_inp.py, inp_parser.py, inp_capabilities.py e na matriz resolvidos mantendo *FREQUENCY/*BUCKLE da F5 e as cartas térmicas da F6.
- Suíte no Docker: 307 passaram, 0 falhas.
- Novo rebase de fase6 sobre dev 607bbbb, que já contém a Fase 7 (dinâmica). Conflitos em run_from_inp.py, inp_parser.py e inp_capabilities.py resolvidos mantendo *DYNAMIC, *MODAL DYNAMIC, *STEADY STATE DYNAMICS e as cartas térmicas.
- Na integração, o tratamento da F6 de *INITIAL CONDITIONS consumia também TYPE=DISPLACEMENT e TYPE=VELOCITY, e a validação da F6 recusava esses tipos, o que quebrava 0042 (2 falhas). Correção: a F6 trata só TYPE=TEMPERATURE; DISPLACEMENT e VELOCITY seguem para a F7, que os valida (só em dinâmica).
- Suíte no Docker após esse rebase: 320 passaram, 0 falhas.
- Regressão contra dev 607bbbb: 0001–0006 e 0008 com passos e arquivos idênticos; 0007 com o mesmo VTU de temperatura (mudam só os campos honrados e os arquivos extras, como já na F6 original). Rodas: ALWHEEL 1.5246356158785555 e RODAGEN 0.35310747627628364, idênticas.
- Casos do Luiz rerodados após o rebase sobre 607bbbb: mesmos erros contra o CCX da tabela acima (iso_grad 4.986e-9 mm, ortho_grad 1.688e-8 mm, transientes 4.3e-6 a 5.0e-6 K, k(T) C3D8 4.970e-6 K, cp_0.5 4.520e-6 K com saídas cp_0_5_1*).
- Regressão contra dev fb4cd44: 0001–0006 e 0008 com passos e arquivos idênticos; 0007 com o mesmo VTU de temperatura (mudam só os campos honrados NT, HFL, RFL e os arquivos extras, como já na F6 original). Rodas: ALWHEEL 1.5246356158785555 e RODAGEN 0.35310747627628364, idênticas.
- 0036, 0037 e 0038 idênticos byte a byte à F6 original; 0033 com deslocamento igual a 4e-16.

### 8.6 Observação fora dos itens pedidos (resolvida na seção 9)

trans_c3d20 (C3D20 térmico) sai com exit 2 "BOUNDARY referencia no inexistente ou fora da malha: 127", tanto na F6 original quanto depois das correções. O nó 127 é nó de meio de aresta do nset HOT. Não foi alterado aqui.

## 9. Aprovação do Luiz e ajustes finais

Em 30/12/2026 o Luiz aprovou a F6 em 1157f55 e aceitou o merge no dev, condicionado aos ajustes abaixo.
Referências novas: CalculiX 2.23.

1. Teste SSD da F7, test_ssd_ignora_damping_do_material: falhou uma vez no box do Luiz, perto da ressonância. Antes o deck varria 300 a 1500 Hz e atravessava as ressonâncias de 599,99 Hz e 696,49 Hz; o teste descartava pontos singulares conforme os valores de saída. Agora o deck tem dois passos SSD, de 300 a 500 Hz e de 800 a 1500 Hz (a terceira ressonância está em 3719,75 Hz), com nova referência do CCX 2.23. Os 16 pontos são comparados, todos precisam ser finitos, e a tolerância continua 1e-6 (TOL da F7). Erro normalizado: 3,347e-7. O teste passou 6 vezes consecutivas, uma delas com OMP_NUM_THREADS=1. Se o amortecimento do material fosse aplicado nessas frequências, o erro normalizado seria 3,78% (conferido com *MODAL DAMPING, RAYLEIGH equivalente), então o teste continua detectando esse erro.
2. Nome de saída: job_io.step_output_base emite uma vez por job, no primeiro passo, um AVISO no log quando a sanitização muda o nome, por exemplo cp_0.5 -> cp_0_5. cp_0.5 e cp_0_5 geram os mesmos arquivos na mesma pasta. Nomes sem ponto não geram aviso. Teste: test_aviso_nome_de_job_sanitizado, com os dois nomes.
3. trans_c3d20 corrigido pelo Luiz (321 nós): o deck e as temperaturas do CCX em t=5 s entraram em tests/fixtures/f6_luiz. A diferença máxima nos 321 nós é 4,216e-6 K, com a mesma tolerância dos outros transientes (1e-4 K). O deck anterior, que falhava por referenciar o nó 127, foi substituído pelo corrigido.

Suíte completa no Docker edss/fenicsx:dev: 323 passaram, 0 falhas.
Regressão de 0001–0008 e das rodas (--profile fc --units mm-N-MPa-t-s --solver cg-gamg --rtol 1e-10): idêntica à F6 aprovada (1157f55). Contra o dev 607bbbb, permanece apenas a diferença já conhecida do 0007. Rodas: ALWHEEL 1.5246356158785555 e RODAGEN 0.35310747627628364.
