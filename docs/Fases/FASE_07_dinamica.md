# Fase 7 - Dinamica (Memorial)

Branch fase7, criada a partir de fase5 (4cd0b81) e depois rebaseada sobre fase5 (b894a1a). Reutiliza a montagem de K e M, a reducao por vinculos da Fase 2 e o solver SLEPc da Fase 5.

## 1. Resumo

| Carta | Situacao |
|---|---|
| *DYNAMIC, DIRECT implicito (HHT, ALPHA padrao -0,05 do CCX) | implementado, linear |
| *DAMPING, ALPHA=, BETA= (Rayleigh) em *DYNAMIC | implementado |
| *INITIAL CONDITIONS, TYPE=DISPLACEMENT/VELOCITY | implementado (IC nao nula com vinculos lineares e recusada) |
| *MODAL DYNAMIC (DIRECT padrao) apos *FREQUENCY, STORAGE=YES | implementado |
| *MODAL DAMPING Rayleigh e direto por modo | implementado |
| *STEADY STATE DYNAMICS harmonico | implementado |
| *AMPLITUDE no tempo (e em frequencia no SSD) | implementado |
| *DYNAMIC sem DIRECT (incremento automatico), *DYNAMIC, EXPLICIT | recusados (exit 2, D1) |
| *STEADY STATE DYNAMICS, HARMONIC=NO | recusado |
| *DASHPOT, *MASS, *BASE MOTION, *COMPLEX FREQUENCY, NLGEOM | seguem recusados |
| *BOUNDARY nao nulo ou com AMPLITUDE em passo dinamico | recusado |
| *DSLOAD em passo dinamico | recusado |

Saida: historico em <base>_dyn_history.csv (tempo, U e V de todos os nos) ou <base>_ssd_history.csv (frequencia, parte real e imaginaria de U), e VTU com o deslocamento final.

## 2. Formulacao (lida no fonte do CCX 2.23)

- HHT implicito (nonlingeo.c, calcresidual.c, prediction.c, iniparll.c): beta = (1-alpha)^2/4, gamma = 1/2 - alpha. A incognita e o incremento de aceleracao. Residuo: (1+alpha)(f - K u) no fim do incremento, menos alpha*(f - K u) no inicio, menos M a, com amortecimento (1+alpha) C v - alpha C v_inicio. Matriz efetiva M + (1+alpha)*beta*dt^2*K + (1+alpha)*gamma*dt*C. A aceleracao inicial resolve M a0 = f0 - K u0 - C v0, com a pequena rigidez beta*(dt/10)^2*(1+alpha)*K somada a M, como faz o CCX.
- Modal dynamic (dyna.c, fsub.f, fcrit.f, fsuper.f): integracao exata de cada equacao modal para carga linear por partes, incluindo modos de corpo rigido, amortecimento subcritico, critico e supercritico. zeta = (alpha + beta*omega^2)/(2*omega) no Rayleigh; no direto, o valor informado e o proprio zeta. O passo modal remove as cargas anteriores (passo de perturbacao).
- SSD (steadystate.c): grade de frequencias com os autovalores dentro da faixa como pontos fixos e distribuicao pelo bias (padrao 3, ndata padrao 20). Resposta modal (omega^2 - Omega^2 + i*fric*Omega), com fric = alpha + beta*omega^2 (Rayleigh) ou 2*omega*zeta (direto). Sem amortecimento, o ponto exatamente na ressonancia e singular; o CCX imprime nan ali.

## 3. Comparacao com o CCX 2.23

Criterio de erro: o maximo, no historico, da diferenca em U dividido pelo maximo de |U| do CCX. Detalhes na secao 6.

| Caso | Procedimento | Pontos | Erro max. |
|---|---|---:|---:|
| 0042 dyncube (cubo rigido por *EQUATION, livre) | *DYNAMIC, DIRECT | 3 | ~1e-10 (0,5 / 2,0 / 4,5, igual ao .frd.ref) |
| 0045 dashpot6 (mola + massa, Rayleigh ALPHA=160256,4) | *DYNAMIC, DIRECT | 10 | 7,3e-8 |
| 0043 sem o dashpot | *MODAL DYNAMIC | 40 | 6,1e-8 |
| idem + *MODAL DAMPING, RAYLEIGH (alpha=2000, beta=1e-7) | *MODAL DYNAMIC | 40 | 6,3e-8 |
| idem + *MODAL DAMPING direto (modo 1, zeta=0,05) | *MODAL DYNAMIC | 40 | 6,7e-8 |
| idem + *CLOAD, AMPLITUDE triangular | *MODAL DYNAMIC | 40 | 1,1e-7 |
| mola + massa, 40-90 kHz, sem amortecimento | *STEADY STATE DYNAMICS | 11 | 6,1e-8 (fora da ressonancia exata) |
| idem, zeta=0,02 no modo 1 | *STEADY STATE DYNAMICS | 11 | 2,2e-7 (inclui a ressonancia) |

Todos na precisao de impressao do .dat/.frd do CCX, bem abaixo de 1% (D9).

## 4. Suite e regressao

- Suite completa no Docker edss/fenicsx:dev: 261 passed.
- Exemplos 0001-0008: status=ok, u_max identico ao da branch fase5.
- Rodas (--profile fc --units mm-N-MPa-t-s --solver cg-gamg --rtol 1e-10): ALWHEEL 1.5246356158785555 e RODAGEN 0.35310747627628364, identicas as referencias.

## 5. Pendencias

1. *DYNAMIC, EXPLICIT e incremento automatico nao implementados.
2. IC nao nula junto com *EQUATION/*SPRING/*RIGID BODY recusada.
3. 0043 original usa *DASHPOT (recusado); 0044 e casca S8 (nao suportada).
4. Tensoes nao sao gravadas no VTU da dinamica; o historico traz U e V.
5. Rebase feito sobre fase5 b894a1a (que inclui dev 9aa0a1f); merge e push aguardam a validacao do Luiz.

## 6. Rebase e testes de regressao

A branch fase7 foi rebaseada sobre fase5 (b894a1a), que inclui a F4.1 do dev (9aa0a1f). Foram preservados as saidas locais e GLOBAL, as correcoes da Fase 5 e a dinamica.

Ajustes de integracao encontrados depois do rebase:
- *CLOAD em passo dinamico agora converte as componentes locais para globais quando o no tem *TRANSFORM, como na estatica. No 0042, uma carga local que aponta para +Y global resulta em U2 = 0,5 / 2,0 / 4,5, igual ao CCX 2.23. As condicoes iniciais continuam globais, tambem como no CCX 2.23.
- *INITIAL CONDITIONS de tipo nao suportado (por exemplo TEMPERATURE) volta a ser recusado pelo validador com a mensagem correspondente, preservando a recusa da Fase 4.

### Criterio de erro

O erro de cada caso e o maximo, no historico, da diferenca em U dividido pelo maximo de |U| do CCX:

    erro = max_k |U_Fenics(k) - U_CCX(k)| / max_k |U_CCX(k)|

k percorre todos os instantes (ou frequencias, no harmonico) impressos pelo CCX e as componentes armazenadas. No 0042 e na sua variante com *TRANSFORM, comparam-se U1, U2 e U3 do no 1; nos demais, U1 do no 2. No harmonico, as partes real e imaginaria entram como componentes separadas. Usa-se essa normalizacao para nao dividir por valores de U que passam perto de zero.

No harmonico sem amortecimento, somente a frequencia exatamente igual a ressonancia fica fora da comparacao, porque o CCX imprime NaN nesse ponto singular. O Fenics-EDSS ainda grava ali um valor finito muito grande (cerca de -2,1e15 no caso testado); esse ponto continua como limitacao conhecida. No harmonico com amortecimento, a ressonancia tambem e comparada.

### Testes e tolerancia

tests/test_phase7_dynamics.py executa 9 casos: os 8 da tabela da secao 3 e o 0042 com *TRANSFORM. Os decks e os valores de referencia do CCX 2.23 estao em tests/fixtures/f7/. As referencias do 0042 e do 0045 foram conferidas executando novamente os decks no CCX 2.23.

Tolerancia interna de regressao: **1e-6** no erro normalizado acima. Depois do rebase, os erros medidos foram:
- 0042: 6,67e-11; 0042 com *TRANSFORM: 6,67e-11;
- 0045: 7,27e-8;
- 0043 sem dashpot: sem amortecimento 6,07e-8; Rayleigh 6,33e-8; zeta por modo 6,74e-8; AMPLITUDE 1,12e-7;
- harmonico: sem amortecimento 6,10e-8; zeta 0,02: 2,16e-7.

O maior erro medido e 2,16e-7. Esses erros sao compativeis com o arredondamento da saida impressa pelo CCX. O limite de 1e-6, sugerido pelo Luiz, fica cerca de 4,6 vezes acima desse maior erro e 10.000 vezes abaixo do criterio de 1% da D9 para deslocamentos. Ele se aplica somente a estes testes internos de regressao contra a impressao do CCX (D9) e nao altera os criterios gerais da D9.

### Verificacao apos o rebase

- Suite completa no Docker edss/fenicsx:dev: **304 passed**, 0 failed, incluindo os 9 testes da Fase 7.
- Exemplos 0001-0008: 8/8 status=ok; VTU, reacoes e valores do manifesto identicos aos da linha de base.
- Rodas (--profile fc --units mm-N-MPa-t-s --solver cg-gamg --rtol 1e-10): ALWHEEL 1.5246356158785555 e RODAGEN 0.35310747627628364, identicas as referencias.

## 7. Ressalvas do Luiz sobre 6dea2ff

1. *DAMPING Rayleigh do material sem *MODAL DAMPING: em *MODAL DYNAMIC e *STEADY STATE DYNAMICS o Fenics-EDSS agora ignora o *DAMPING do material, como o CCX 2.23, e grava um AVISO no log citando a linha. No *DYNAMIC direto o *DAMPING continua valendo. No deck do Luiz (md_damping), o U3 do no 13 diferia 3,6% antes e difere 2,7e-7 depois. No SSD com apenas o *DAMPING do material, as partes real e imaginaria de U3 batem com o CCX em 2,5e-7 fora das duas ressonancias exatas, que sao singulares sem amortecimento.
2. *AMPLITUDE, DEFINITION=PERIODIC: recusado antes do solve com exit 2 e a mensagem "L1: *AMPLITUDE 'SEN', DEFINITION=PERIODIC nao suportado", citando linha e cartao. Outras DEFINITION diferentes de TABULAR tambem sao recusadas assim.
3. *NODE PRINT com ENER: o CCX 2.23 avisa "label not applicable or unknown" e continua (exit 0). O Fenics-EDSS faz o mesmo: AVISO no log citando a linha, e U e V seguem gravados.
4. Manifesto: os passos *DYNAMIC e *MODAL DYNAMIC declaram honored ["U", "V"], e honored_fields passa a ser ["U", "V"] quando ha historico *_dyn_history (que grava U e V). O SSD, cujo CSV traz U real e imaginario, continua ["U"].

Backlog: saida de aceleracao A, *DYNAMIC EXPLICIT, incremento automatico e NaN (ou valor enorme) na ressonancia exata sem amortecimento.

Verificação após o rebase sobre dev fb4cd44 (F5 final): suíte completa no Docker edss/fenicsx:dev com 312 passed, 0 failed, incluindo os 13 testes da Fase 7. Exemplos 0001-0008 e rodas (ALWHEEL 1.5246356158785555, RODAGEN 0.35310747627628364) idênticos à linha de base, VTU e reações byte a byte. No rebase, o conflito em src/run_from_inp.py foi resolvido mantendo negative_buckling_factors da F5 e os campos de histórico da F7.
