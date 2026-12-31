# Fase 4 — Materiais e sistemas de coordenadas (D10)

**Branch:** fase4 (worktree /home/valdir/mike-tmp/fenics-f4), rebaseada sobre dev (0be51ed). Criada originalmente a partir da fase3 (4ccefa2).
**Data:** 30/12/2026. **Status:** implementada e aprovada pelo Luiz em 30/12/2026, sem ressalvas bloqueantes.
**Referência:** CalculiX 2.23 (ubuntu-calculix:condaforge-2.23).

## 1. Pendência da F2 (commit separado f3c7274)

Medido no CCX 2.23 com o deck 0019 adaptado em C3D8:

| Caso | CCX 2.23 | Fenics-EDSS |
|---|---|---|
| *BOUNDARY em nó de *RIGID BODY (modelo ou passo) | exit 201, "*ERROR in cascade: the DOF corresponding to node 5 in direction 2 is detected on the dependent side of a MPC and a SPC" | exit 2 antes do solve, cita linha do *RIGID BODY, nó, DOF e passo |
| *EQUATION com DOF dependente (1º termo) em nó de *RIGID BODY | exit 201, "*ERROR reading *EQUATION: the DOF corresponding to node 5 in direction 2 is detected on the dependent side of two different MPC's" | exit 2 antes do solve, cita linha da *EQUATION, nó, DOF e linha do *RIGID BODY |
| *BOUNDARY no REF NODE ou no ROT NODE | exit 0 | aceito |
| *EQUATION cujo termo independente é nó do corpo | exit 0 | aceito |

Implementado no validador (src/inp_capabilities.py) e, como defesa, em src/fc_constraints.py. Testes: test_rigid_body_com_boundary_em_no_do_corpo_recusado_antes_do_solve, test_equation_dependente_em_no_de_rigid_body_recusado_antes_do_solve, test_rigid_body_boundary_no_ref_node_e_equation_independente_aceitos.

O teste antigo test_rigid_body_nset_rotacao_e_momento_e_elset_automatico tinha um caso *RIGID BODY, ELSET=EALL com *BOUNDARY em FIX (nós do corpo). O CCX 2.23 recusa esse deck (exit 201, mesma mensagem de cascade); o teste passou a esperar a recusa.

Resultados de 0017, 0019, 0020 e dos sintéticos da F2 inalterados: 0017 |U|máx 0,01644563112775402; 0019 0,020615528128088298 / 0,23236297218763668; 0020 0,4000707482982732; sintético não homogêneo 0,020138716748080123 / 0,02; SPRING1/2 oblíquo 0,021154243491512795.

## 2. Escopo da Fase 4 (plano v1.0)

*ELASTIC ORTHO e ANISO, *ORIENTATION, *TRANSFORM, *SOLID SECTION, ORIENTATION=, *NODE, SYSTEM=. Aceite: aniso, beampo1, beamptrans.

## 3. Implementado

- *ELASTIC, TYPE=ORTHO (também ORTHOTROPIC): D1111, D1122, D2222, D1133, D2233, D3333, G12, G13, G23.
- *ELASTIC, TYPE=ENGINEERING CONSTANTS: E1, E2, E3, nu12, nu13, nu23, G12, G13, G23, convertido para D com as fórmulas de elastics.f do CCX.
- *ELASTIC, TYPE=ANISO (também ANISOTROPIC): 21 constantes, montadas como em anisotropic.f.
- *ORIENTATION retangular e cilíndrica, com rotação adicional (2ª linha: eixo local, ângulo) na retangular; *SOLID SECTION, ORIENTATION=. Convenção de transformatrix.f: no retangular e1 = a/|a| (o ponto a é tratado como vetor a partir da origem global), e2 = b ortogonalizado a e1; no cilíndrico e3 = eixo a→b, e1 radial, e2 tangencial, avaliado em cada ponto (expressão UFL).
- *TRANSFORM TYPE=R e TYPE=C: *CLOAD em nó transformado é interpretado no sistema local; *BOUNDARY em nó transformado vira restrição linear e·u = valor (inclusive valor não nulo), resolvida pelo solver de vínculos da F2. A última *TRANSFORM de um nó vale, como no CCX.
- Temperatura: sem *TEMPERATURE/*INITIAL CONDITIONS, o CCX 2.23 usa as constantes da primeira temperatura da tabela (medido: tabela 210000@0 / 105000@100 sem temperatura dá o mesmo resultado que E=210000 constante, mesmo quando a primeira temperatura é 20). A Fase 4 segue isso, com aviso no log. Com campo de temperatura, continua recusado (Fase 6). Dois testes da F0 que exigiam a recusa foram ajustados.
- Novo módulo src/fc_materials.py. O caminho isotrópico não foi alterado.
- Após o parecer do Luiz: *NODE PRINT, GLOBAL=YES e *NODE FILE, GLOBAL=YES são aceitos, porque a saída já é no sistema global. Testes em tests/test_phase4_materials.py: 2 casos de aceite com *TRANSFORM (resultado igual ao da carta sem GLOBAL) e 8 casos de recusa antes do solve (GLOBAL=NO e GLOBAL=FOO, com e sem *TRANSFORM). Quando a carta vem sem o parâmetro GLOBAL, o comportamento anterior foi mantido: a saída continua global.

## 4. Recusado (D1, exit 2 antes do solve)

- *NODE, SYSTEM=: o CCX não tem esse parâmetro (nodes.f emite "*WARNING reading *NODE: parameter not recognized" e lê as coordenadas como cartesianas). Continua recusado.
- *ORIENTATION definida por *DISTRIBUTION (0030 beampo4) e a carta *DISTRIBUTION.
- *ORIENTATION, DEFINITION=COORDINATES (sintaxe Abaqus do 0028): o CCX só avisa e ignora; pela D1 continua recusado.
- *NODE PRINT e *NODE FILE com GLOBAL diferente de YES: GLOBAL=NO (inclusive com orientação local por *TRANSFORM), vazio ou inválido. A saída nodal continua sendo global. Em *EL PRINT e *EL FILE, GLOBAL=YES e GLOBAL=NO são aceitos desde a F4.1; somente valores vazios ou inválidos são recusados.
- Ortotrópico/anisotrópico com NLGEOM.
- Tipos de *ELASTIC desconhecidos.

## 5. Comparação com o CCX 2.23 (estática linear)

Diferença nodal máxima de componente de U, relativa a |U|máx do CCX.

| Deck | Elemento | \|U\|máx CCX | \|U\|máx Fenics | dif. rel. |
|---|---|---:|---:|---:|
| 0031 aniso.inp (oficial, TYPE=ANISOTROPIC) | C3D20R | 5,142979405e-04 | 5,142979976e-04 | 9,7e-08 |
| aniso + *ORIENTATION retangular girada | C3D20R | 4,193636633e-04 | 4,193636099e-04 | 1,2e-07 |
| TYPE=ORTHO (constantes do exemplo do manual) | C3D20R | 3,993388246e-04 | 3,993388719e-04 | 1,2e-07 |
| TYPE=ORTHO + orientação retangular 45° | C3D20R | 4,013753887e-04 | 4,013753735e-04 | 1,2e-07 |
| TYPE=ORTHO + orientação cilíndrica | C3D20R | 3,965398177e-04 | 3,965398483e-04 | 1,3e-07 |
| ENGINEERING CONSTANTS + orientação retangular (eixos y/z) | C3D20R | 9,198716060e-04 | 9,198716055e-04 | 5,4e-08 |
| 0029 beamptrans adaptado (linear, sem NLGEOM, *TRANSFORM cilíndrico) | C3D20R | 9,924203636e-03 | 9,924203050e-03 | 5,0e-08 |
| *TRANSFORM retangular, carga local | C3D8 | 1,644562648e-02 | 1,644563113e-02 | 2,9e-07 |
| *TRANSFORM retangular 45° em FIX, FIX totalmente preso localmente | C3D8 | 4,596503786e-03 | 4,596504224e-03 | 9,5e-08 |
| *TRANSFORM retangular 45° no TIP, deslocamento local prescrito 0,002 | C3D8 | 2,781009333e-03 | 2,781008854e-03 | 1,7e-07 |
| *TRANSFORM cilíndrico, carga tangencial e axial, TIP radial preso | C3D8 | 5,860748704e-03 | 5,860748551e-03 | 8,5e-08 |
| *TRANSFORM cilíndrico, deslocamento radial prescrito 0,01 | C3D8 | 3,147208602e-02 | 3,147209000e-02 | 1,4e-07 |
| tabela de temperatura sem campo de temperatura | C3D8 | 1,644562648e-02 | 1,644563113e-02 | 2,9e-07 |

Todos na precisão de impressão do .dat (6 algarismos) e muito abaixo de 1% (D9). Os decks adaptados foram gerados em /home/valdir/mike-tmp/fenics-f4-probe/f4/; os arquivos do Luiz em examples/ não foram alterados. beampo1 não está no repositório; o caso ortotrópico foi montado com as constantes do exemplo do manual sobre a malha do aniso.

Observação: o CCX imprime deslocamentos de nós transformados no sistema local, salvo GLOBAL=YES; a comparação usou GLOBAL=YES no CCX.

## 6. Suíte e regressão

- Suíte completa no Docker edss/fenicsx:dev, após o rebase sobre 0be51ed: **255 passed**, 0 falhas (245 do dev, +3 da pendência F2, +7 da Fase 4). Antes do rebase: 250 passed.
- Comparação com o CCX 2.23 repetida após o rebase nos 13 casos da seção 5, rodando novamente os dois solvers: mesmos resultados da tabela.
- Regressão 0001–0008: manifestos dos passos e VTU/JSON idênticos byte a byte à linha de base /tmp/mike-mdf15-reg.
- Rodas, com --profile fc --units mm-N-MPa-t-s --solver cg-gamg --rtol 1e-10: ALWHEEL-STATIC-02 |U|máx 1,5246356158785555 e DEMO-RODAGEN-STATIC-02 |U|máx 0,35310747627628364, idênticas byte a byte à linha de base.

## 7. Decks oficiais

- 0031 aniso: roda e bate com o CCX (acima).
- 0028 c3d6: recusado por *MEMBRANE e por DEFINITION=COORDINATES.
- 0029 beamptrans: anteriormente recusado por *NODE PRINT, GLOBAL=YES e por *AMPLITUDE com NLGEOM. Depois de aceitar GLOBAL=YES, continua recusado com exit 2 somente por *AMPLITUDE com NLGEOM, que fica para a Fase 8. A versão linear adaptada bate.
- 0030 beampo4: recusado (*DISTRIBUTION).

## 8. Limitações e pendências

- Validação do Luiz concluída: aprovado, sem ressalvas bloqueantes (seção 10). O rebase sobre o dev já foi feito.
- *DISTRIBUTION de orientação não implementado.
- Campo de temperatura com propriedades dependentes de temperatura: Fase 6.
- *TRANSFORM com NLGEOM não validado.
- MPC, molas e equações em nós com *TRANSFORM não foram testados.
- Reações em nós com *BOUNDARY local são calculadas no sistema global.
- Saída nodal no sistema local para *NODE PRINT e *NODE FILE com GLOBAL=NO: não implementada, continua recusada.

## 9. Rebase sobre dev (0be51ed)

Comando: git rebase --onto 0be51ed 4ccefa2 fase4, no worktree /home/valdir/mike-tmp/fenics-f4.

| Commit | Antes | Depois |
|---|---|---|
| Pendência da F2: recusas de *RIGID BODY | 129a114 | f3c7274 |
| Fase 4: materiais e sistemas de coordenadas | e7d31c1 | d7d6ecf |

Único conflito: docs/historico/PLANO_AGILE_CARTAS_CCX.md, nas linhas das Fases 3 e 4. Mantida a linha da Fase 3 do dev (integrada, com as ressalvas do Luiz corrigidas) e a linha da Fase 4 da branch. A matriz foi combinada automaticamente; os catálogos e os exemplos 0009/0010 são os do dev (68a104f e 9728dfc). Preservados o C3D6 com os 2 pontos de integração do CCX e a recusa do C3D15, sem o protótipo.

A suíte, os 13 casos contra o CCX e a regressão foram executados em d7d6ecf. O commit seguinte altera somente este memorial. Branch pronta para validação, sem merge no dev.

## 10. Parecer do Luiz (30/12/2026, 13:13, horário de Brasília)

**Aprovado**, sem ressalvas bloqueantes, sobre fase4 em f3c7274, d7d6ecf e b31cc31. Reprodução do Luiz contra o CCX 2.23:

- 0031 aniso original: 1,3e-7. Valida a ordem das 21 constantes e a convenção D1212 = G.
- 0029 adaptado com GLOBAL=YES: 6,2e-8 e 4,9e-8.
- Anel com ENGINEERING CONSTANTS sob pressão interna, nas orientações cilíndrica, retangular e retangular girada 30°: entre 8e-8 e 9e-8.
- Tabela de temperatura sem campo de temperatura: usa a primeira linha, igual ao CCX, nas duas ordens.
- Recusas do f3c7274: o CCX dá exit 201 e o Fenics-EDSS dá exit 2 antes do solve.
- Suíte fora do Docker: 253 de 255 passaram; as 2 falhas são de ambiente.

Os dois itens de backlog não bloqueantes foram tratados: a saída cauchy_stress do VTU está documentada na seção 8, e *NODE PRINT / *NODE FILE passaram a aceitar GLOBAL=YES.

Suíte completa no Docker edss/fenicsx:dev após estes ajustes: **265 passed**, 0 falhas (255 anteriores + 10 casos novos).

## F4.1 — saída no sistema local

### Decisão do Valdir (30/12/2026, 13:18 e 13:19, horário de Brasília)

Com material ortotrópico ou anisotrópico e *ORIENTATION, as tensões são sempre armazenadas no sistema local. No VTU, grava-se sempre cauchy_stress_local para os elementos com ORIENTATION, inclusive com GLOBAL=YES, e mantém-se cauchy_stress em global para o ParaView. O mesmo vale para a deformação. GLOBAL=YES/NO muda somente o sistema da saída equivalente ao .dat (*EL PRINT/*EL FILE), como no CCX. Elementos sem ORIENTATION continuam em global.

### Implementação

Novo módulo src/fc_local_output.py. Cada tensor é girado em cada ponto de integração do CCX: T_local = R^T T_global R. No sistema cilíndrico, os eixos radial, tangencial e axial são avaliados no próprio ponto.

- VTU: cauchy_stress e strain continuam no sistema global. Quando há *ORIENTATION, são acrescentados cauchy_stress_local e strain_local, em qualquer valor de GLOBAL. Esses campos são a média dos valores girados nos pontos de integração. Elementos sem *ORIENTATION recebem neles os mesmos valores globais. Modelos sem nenhuma *ORIENTATION mantêm a saída anterior.
- Arquivo equivalente ao .dat: <deck>_<passo>_elprint.dat, com tensão e deformação em cada ponto de integração. No *EL PRINT, sem GLOBAL ou com GLOBAL=NO, a saída é local e leva o nome da orientação no fim da linha (por exemplo, CYL); com GLOBAL=YES, é global.
- *EL FILE também aceita GLOBAL=YES/NO. Como no CCX 2.23, o padrão do *EL FILE é global (noelfiles.f), diferente do padrão local do *EL PRINT (elprints.f). Havendo *EL PRINT, ele define o arquivo; sem *EL PRINT, vale o *EL FILE. Em vários passos, cada passo usa o pedido ativo naquele passo.
- Não é gerado um .frd separado. Material ortotrópico ou anisotrópico com NLGEOM continua recusado; a saída local cobre a estática linear.

### Validação contra o CCX 2.23

Anel C3D8 do Luiz, com ENGINEERING CONSTANTS e pressão interna de 10 MPa: 12 elementos e 8 pontos de integração por elemento, total de 96 pontos por campo. Comparação ponto a ponto entre *_elprint.dat e o .dat do CCX 2.23 (ubuntu-calculix:condaforge-2.23), com os dois solvers executados novamente. O erro de cada componente é max|Fenics-EDSS − CCX| dividido pelo maior valor absoluto de todas as componentes daquele campo no CCX.

No elemento 1, ponto de integração 1, da orientação cilíndrica com GLOBAL=NO, os dois solvers imprimem a tensão (Srr, Sθθ, Szz, Srθ, Srz, Sθz) = (−6.273564, 54.26509, 0.1917152, −1.952648, −0.09203187, 0.004430728) MPa. A deformação no mesmo ponto é (−1.656515E-04, 6.906647E-04, −1.898429E-04, −3.254413E-05, −1.840637E-06, 1.107682E-07).

| Orientação | *EL PRINT | Sistema | XX | YY | ZZ | XY | XZ | YZ |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Cilíndrica | GLOBAL=NO | local (CYL) | 0 | 0 | 0 | 0 | 0 | 0 |
| Cilíndrica | GLOBAL=YES | global | 0 | 0 | 0 | 0 | 0 | 0 |
| Retangular | GLOBAL=NO | local | 0 | 0 | 0 | 0 | 0 | 0 |
| Retangular | GLOBAL=YES | global | 0 | 0 | 0 | 0 | 0 | 0 |
| Retangular girada 30° | GLOBAL=NO | local | 0 | 0 | 0 | 0 | 0 | 0 |
| Retangular girada 30° | GLOBAL=YES | global | 0 | 0 | 0 | 0 | 0 | 0 |
| Cilíndrica | sem GLOBAL | local (CYL) | 0 | 0 | 0 | 0 | 0 | 0 |

Os erros acima são zero porque os valores impressos (7 algarismos significativos, formato .6E) são idênticos em todas as seis componentes, tanto para tensão quanto para deformação. Os nomes das orientações no fim das linhas também coincidem com o CCX.

No VTU, a precisão é completa. Comparando cada célula com a média dos mesmos pontos de integração do .dat do CCX, nos 7 casos, o maior erro normalizado foi 4,49e-8 em cauchy_stress_local e 5,06e-8 em strain_local. Os campos locais do VTU não mudaram com GLOBAL=YES.

### Suíte, regressão e app

- Suíte completa no Docker edss/fenicsx:dev: **279 passed**, 0 falhas (265 anteriores + 14 da F4.1 em tests/test_phase41_local_output.py). O teste da F0 que recusava *EL FILE, GLOBAL=YES passou a verificar a recusa de um valor inválido.
- Regressão 0001–0008 e duas rodas: manifestos dos passos e VTU/JSON idênticos byte a byte à linha de base /tmp/mike-mdf15-reg. Rodas com --profile fc --units mm-N-MPa-t-s --solver cg-gamg --rtol 1e-10: ALWHEEL |U|máx 1,5246356158785555 e RODAGEN |U|máx 0,35310747627628364.
- FemEDSS-app: o código do app não foi alterado. Em um container isolado, o FenicsService e a geração do pacote ParaView funcionaram com saída local, com GLOBAL=YES e sem orientação. O pacote convertido do app continua exibindo os campos globais, lidos por nome exato; os campos locais ficam nos VTU e o *_elprint.dat entra no zip de todos os arquivos de saída.
