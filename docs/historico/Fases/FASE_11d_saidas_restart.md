# Fase 11d — saídas completas e *RESTART

Última fase do plano de cartas do CCX. Branch `fase11d`, criada a partir de `dev` `fd270a5` e rebaseada sobre `dev` `4c79030`, preservando a F11b (CPS/CPE) e a F11c (CAX). Atualizada em 31/12/2026 conforme as ressalvas do Luiz.

## 1. Levantamento das saídas do CCX 2.23

Fonte: `nodeprints.f`, `elprints.f`, `noelfiles.f`, `outputs.f`, `sectionprints.f`, `contactprints.f`, `printoutelem.f` e `printoutint.f` do CCX 2.23.

| Carta | Variáveis do CCX | Situação no Fenics-EDSS após a F11d |
|---|---|---|
| `*NODE PRINT` | U, RF, NT, RFL, V, PN, MF, VF, PSF, TSF, DEPF, TS, fluidas | U e RF já gravados (VTU/CSV, totais de RF por NSET). As demais são de contato, fluido ou rede e seguem recusadas com D1. |
| `*NODE FILE` | U, RF, NT, V, SEN, PU, PT, MF e outras de contato/fluido | U e RF já gravados. SEN/PU (sensibilidade) e as demais seguem recusadas. |
| `*EL PRINT` | S, E, ME, PEEQ, ENER, ELSE, ELKE, EVOL, EMAS, CENT, HFL, SDV, CEEQ, PE, COOR | S, E, PEEQ já cobertos. **CENT, EVOL, ENER e ELSE implementados** (estática linear de sólidos 3D; ENER/ELSE somente com um passo, ver 2.2). ELKE, SDV, PE, CEEQ, EMAS, EBHE seguem recusados. |
| `*EL FILE` | S, E, NOE, ENER, THE, ERR, SDV, PE, MAXS, ME, HFL | S e E já cobertos. **THE e ENER implementados** (estática linear de sólidos 3D; ENER somente com um passo). NOE em sólidos, ERR, SDV, PE seguem recusados; NOE já era aceito em CPS/CPE. |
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
| ENER (`*EL PRINT`/`*EL FILE`) | densidade de energia interna 1/2·sigma_mec : eps_mec nos pontos de integração | beam20t: 864 pontos, erro 3,39e-7 contra o CCX 2.23 |
| ELSE (`*EL PRINT`) | integral de ENER no volume do elemento | beam20t: 32 elementos, erro 1,95e-7 contra o CCX 2.23 |
| THE (`*EL FILE`) | deformação térmica = deformação total − mecânica | beamt: 2,070000E-04 = 1e-6·(500−293); CCX `.frd.ref` 2,06992E-04 |

Os cinco campos passam a constar em `honored_fields` do manifesto quando pedidos. Fora desse escopo (NLGEOM, plasticidade, contato, cascas, vigas, 2D, outros procedimentos, CENT fora do `*EL PRINT`) continuam recusados com exit 2 antes do solve.

### 2.2 E(T) e ν(T) nos pontos de integração; ENER e ELSE

Antes, `fc_thermal.py` avaliava E(T) e ν(T) na média nodal do elemento, enquanto α(T) já era avaliado no ponto de integração. Agora E e ν usam a mesma temperatura interpolada da expansão térmica (`ccx_element_temperature`), na rigidez, na carga térmica e nas tensões. Isso corrige também os decks que não pedem energia.

Erro relativo máximo em relação ao maior componente do CCX 2.23 (`.dat.ref`):

| Caso | Antes | Depois |
|---|---:|---:|
| beam20t, deslocamento | 4,154% | 2,78e-7 |
| beamt4, deslocamento | 0,1746% | 1,34e-7 |
| beam20t, ENER | — | 3,39e-7 |
| beam20t, ELSE | — | 1,95e-7 |

O beamt4 está dentro de meia unidade do último dígito impresso. No beam20t, algumas componentes diferem em mais de meia unidade, mas nenhuma passa de uma unidade do último dígito impresso do maior componente: deslocamento até 0,68 dessa unidade; ENER e ELSE, ambos impressos, até 1 unidade. Como cada uma das duas impressões arredonda até meia unidade, os novos testes aceitam essa diferença de até uma unidade. Os valores reproduzem a cópia experimental do Luiz; a diferença residual fica registrada conforme a D9.

ENER e ELSE estão habilitados na estática linear de sólidos 3D com um passo. Fora desse escopo continuam recusados com D1 (vários passos, NLGEOM, plasticidade, hiperelasticidade, contato, elementos não sólidos 3D ou outros procedimentos, e cartas de saída que não os suportam). Também são recusados em modelos com vínculos lineares, cujo caminho de solução não grava o arquivo extra.

### 2.2.1 THE

No THE, a diferença para o `.frd` do CCX vem da extrapolação do CCX: os coeficientes `a8` de `extrapolate.f` somam 0,99996. O valor 2,070000E-04 do Fenics-EDSS é o correto.

### 2.3 *SECTION PRINT recusado

SOF/SOM exigem tensões extrapoladas aos nós e integração sobre as faces da superfície (normal, centro de gravidade, força normal, cortante, torque e momento); FLUX exige o fluxo térmico nas faces. Não foi implementado nesta fase; continua recusado com exit 2 citando linha e carta.

### 2.4 *RESTART recusado

`*RESTART` continua recusado com D1, citando linha e carta. Motivos:
- Os decks `READ` oficiais (`beamread*`, `beamhtfc2`) não têm malha: o CCX lê o modelo e o estado do arquivo binário `jobname.rin`, em formato próprio. Um READ compatível com o CCX exigiria ler esse binário.
- Os decks `WRITE` oficiais (`beamwrite*`) são NLGEOM com `*DLOAD` seguidora ou dinâmica NLGEOM, casos ainda não suportados; gravar um reinício próprio não tornaria nenhum deles executável.
- Um reinício robusto teria de salvar e restaurar deslocamento, estado plástico (eps_p, PEEQ por ponto de integração), estado de contato, cargas efetivas com amplitude e histórico de passos, com verificação de compatibilidade da malha. Um reinício parcial poderia continuar de um estado errado sem aviso, o que contraria a prioridade de robustez.

### 2.5 Encerramento do plano

O plano encerra com `*RESTART`, `*SECTION PRINT` e as saídas de contato (`*CONTACT PRINT`, `*CONTACT FILE`, `*CONTACT OUTPUT` e campos de contato) como **recusas D1**: não implementados, recusados com exit 2 antes do solve, citando linha e carta.

## 3. Testes

- tests/test_phase11d_outputs_restart.py: **17 passaram** (CENT, EVOL, THE, ENER, ELSE, beam20t, beamt4, recusas D1 e ausência do arquivo extra quando nada é pedido).
- Suíte completa após o rebase sobre 4c79030: **517 passaram** (500 da dev + 17 da fase).
- Regressão 0001–0008: arquivos VTU/VTK/CSV **idênticos byte a byte** à referência mdf24/reg; nenhum arquivo extra.
- Rodas: ALWHEEL-STATIC-02 u_max 1.5246356158785555; RODAGEN u_max 0.35310747627628364. Idênticos às referências.

## 4. Classificação

| Conjunto | dev 4c79030 (F11c) | F11d final |
|---|---|---|
| Pacote oficial CCX 2.23 | 80 APROVADO, 558 RECUSADO, 0 FALHA, 0 ACEITO SILENCIOSO | 84 APROVADO, 554 RECUSADO, 0 FALHA, 0 ACEITO SILENCIOSO |
| Exemplos 0011–0087 | 15 APROVADO, 62 RECUSADO, 0 FALHA, 0 ACEITO SILENCIOSO | 16 APROVADO, 61 RECUSADO, 0 FALHA, 0 ACEITO SILENCIOSO |

Passaram de RECUSADO para APROVADO no pacote oficial: achtelc (CENT, erro 2,49e-7), achtelp (CENT, erro 5,24e-8), beamt (THE, erro 2,87e-7) e beam20t (ENER/ELSE e correção de E(T) e ν(T), erro 2,78e-7). Nos exemplos, achtelc passou para APROVADO. O beamt4 continuou aprovado e seu erro caiu de 0,1746% para 1,34e-7. Nenhum deck aprovado regrediu e nenhum outro aprovado mudou de erro. Dez decks oficiais e dois exemplos continuaram recusados, apenas com mudança na mensagem. Tabelas: docs/historico/Fases/FASE_11d_suite_oficial.csv e docs/historico/Fases/FASE_11d_exemplos.csv.
