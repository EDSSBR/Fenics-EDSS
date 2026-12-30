# Fase 7 - Dinamica (Memorial)

Branch fase7, criada a partir de fase5 (4cd0b81). Reutiliza a montagem de K e M, a reducao por vinculos da Fase 2 e o solver SLEPc da Fase 5.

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

Erro = maior diferenca no historico de U, dividida pelo maximo |U| do CCX no historico.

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
5. Rebase sobre dev quando a Fase 5 for aprovada e integrada.
