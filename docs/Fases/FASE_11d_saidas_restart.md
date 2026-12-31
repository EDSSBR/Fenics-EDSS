# Fase 11d — saídas completas e *RESTART

Última fase do plano de cartas do CCX. Branch local `fase11d`, criada a partir de `dev` `fd270a5` (F11b integrada). Sem merge e sem push. A árvore principal continua em `dev`. A F11c (CAX) segue na branch `fase11c` e não foi tocada.

## 1. Levantamento das saídas do CCX 2.23

Fonte: `nodeprints.f`, `elprints.f`, `noelfiles.f`, `outputs.f`, `sectionprints.f`, `contactprints.f`, `printoutelem.f` e `printoutint.f` do CCX 2.23.

| Carta | Variáveis do CCX | Situação no Fenics-EDSS após a F11d |
|---|---|---|
| `*NODE PRINT` | U, RF, NT, RFL, V, PN, MF, VF, PSF, TSF, DEPF, TS, fluidas | U e RF já gravados (VTU/CSV, totais de RF por NSET). As demais são de contato, fluido ou rede e seguem recusadas com D1. |
| `*NODE FILE` | U, RF, NT, V, SEN, PU, PT, MF e outras de contato/fluido | U e RF já gravados. SEN/PU (sensibilidade) e as demais seguem recusadas. |
| `*EL PRINT` | S, E, ME, PEEQ, ENER, ELSE, ELKE, EVOL, EMAS, CENT, HFL, SDV, CEEQ, PE, COOR | S, E, PEEQ já cobertos. **CENT e EVOL implementados** (estática linear de sólidos 3D). ENER/ELSE recusados (ver 2.2). ELKE, SDV, PE, CEEQ, EMAS, EBHE seguem recusados. |
| `*EL FILE` | S, E, NOE, ENER, THE, ERR, SDV, PE, MAXS, ME, HFL | S e E já cobertos. **THE implementado** (estática linear de sólidos 3D). NOE em sólidos, ERR, SDV, PE seguem recusados; NOE já era aceito em CPS/CPE. |
| `*SECTION PRINT` | SOF, SOM, FLUX, DRAG | Recusado com D1 (ver 2.3). |
| `*CONTACT PRINT` / `*CONTACT FILE` / `*CONTACT OUTPUT` | CDIS, CSTR, CELS, forças e energia de contato | Recusados com D1. |
| `*OUTPUT` (+ `*NODE OUTPUT`/`*ELEMENT OUTPUT`) | FIELD/HISTORY, FREQ | `*OUTPUT, FREQUENCY=1` já aceito; FIELD/FREQ de sensibilidade recusados (otimização fora do escopo). |

As saídas novas vão para `{base}_extra_output.dat`, em texto no formato do `.dat` do CCX (pontos de integração do CCX). O arquivo só é gerado quando um desses campos é pedido, então os arquivos já existentes não mudam.

## 2. Decisões

### 2.1 Implementado (estática linear, sólidos 3D C3D4/C3D6/C3D8/C3D10/C3D20/C3D20R, sem NLGEOM, sem *PLASTIC, sem contato)

| Campo | Definição no CCX | Verificação |
|---|---|---|
| CENT (`*EL PRINT`) | `printoutelem.f`: "centrifugal force(element,omega square)", o omega^2 da carga `*DLOAD CENTRIF` do elemento (0 se não houver) | achtelc: 1,0 em todos os elementos, igual ao `.dat.ref`; achtelp: 0, igual ao `.dat.ref` |
| EVOL (`*EL PRINT`/`*EL FILE`) | volume do elemento, soma de weight*xsj | achtelp com `S,EVOL`: 1,250000E-01 por elemento, igual ao CCX 2.23 |
| THE (`*EL FILE`) | deformação térmica = deformação total − mecânica | beamt: 2,070000E-04 = 1e-6·(500−293); CCX `.frd.ref` 2,06992E-04 |

Os três campos passam a constar em `honored_fields` do manifesto quando pedidos. Fora desse escopo (NLGEOM, plasticidade, contato, cascas, vigas, 2D, outros procedimentos, CENT fora do `*EL PRINT`) continuam recusados com exit 2 antes do solve.

### 2.2 ENER e ELSE recusados

A fórmula foi conferida (ENER = 1/2·sigma_mec : eps_mec nos pontos de integração; ELSE = integral de ENER no volume), mas o único deck oficial recusado só por ENER/ELSE é o `beam20t`, que tem `*ELASTIC` e `*EXPANSION` dependentes da temperatura. Nele o deslocamento do Fenics-EDSS difere do CCX em 4,15% (limite D9 de 1% para mesma malha e formulação). Aceitar ENER/ELSE transformaria esse RECUSADO em FALHA. Por isso ENER e ELSE continuam recusados com D1 até a correção da dependência de temperatura.

### 2.3 *SECTION PRINT recusado

SOF/SOM exigem tensões extrapoladas aos nós e integração sobre as faces da superfície (normal, centro de gravidade, força normal, cortante, torque e momento); FLUX exige o fluxo térmico nas faces. Não foi implementado nesta fase; continua recusado com exit 2 citando linha e carta.

### 2.4 *RESTART recusado

`*RESTART` continua recusado com D1, citando linha e carta. Motivos:
- Os decks `READ` oficiais (`beamread*`, `beamhtfc2`) não têm malha: o CCX lê o modelo e o estado do arquivo binário `jobname.rin`, em formato próprio. Um READ compatível com o CCX exigiria ler esse binário.
- Os decks `WRITE` oficiais (`beamwrite*`) são NLGEOM com `*DLOAD` seguidora ou dinâmica NLGEOM, casos ainda não suportados; gravar um reinício próprio não tornaria nenhum deles executável.
- Um reinício robusto teria de salvar e restaurar deslocamento, estado plástico (eps_p, PEEQ por ponto de integração), estado de contato, cargas efetivas com amplitude e histórico de passos, com verificação de compatibilidade da malha. Um reinício parcial poderia continuar de um estado errado sem aviso, o que contraria a prioridade de robustez.

## 3. Testes

- `tests/test_phase11d_outputs_restart.py`: 10 testes (CENT com e sem CENTRIF, EVOL, THE, recusas de `*RESTART`, `*SECTION PRINT`, ENER, ELSE, CENT no `*EL FILE`, e ausência do arquivo extra quando nada é pedido). Todos passaram.
- Suíte completa: **496 passaram** (486 anteriores + 10 da fase).
- Regressão 0001–0008: arquivos VTU/VTK/CSV **idênticos** à referência `mdf24/reg`.
- Rodas: ALWHEEL-STATIC-02 u_max `1.5246356158785555`; RODAGEN u_max `0.35310747627628364`. Idênticos às referências.

## 4. Classificação

| Conjunto | Antes (F11b) | Depois (F11d) |
|---|---|---|
| Pacote oficial CCX 2.23 | 79 APROVADO, 559 RECUSADO, 0 FALHA, 0 ACEITO SILENCIOSO | 82 APROVADO, 556 RECUSADO, 0 FALHA, 0 ACEITO SILENCIOSO |
| Exemplos 0011–0087 | 15 APROVADO, 62 RECUSADO, 0 FALHA, 0 ACEITO SILENCIOSO | 16 APROVADO, 61 RECUSADO, 0 FALHA, 0 ACEITO SILENCIOSO |

Passaram de RECUSADO para APROVADO: `achtelc` (CENT, erro 2,49e-7), `achtelp` (CENT, erro 5,24e-8) e `beamt` (THE, erro 2,87e-7), todos na precisão de impressão do CCX contra o `.dat.ref`. Nenhum deck aprovado regrediu. Tabelas: `docs/Fases/FASE_11d_suite_oficial.csv` e `docs/Fases/FASE_11d_exemplos.csv`.
