# Fase 3 — Sólidos 3D (Memorial)

**Data:** 30/12/2026 (America/Sao_Paulo, UTC-3)  
**Branch:** fase3, worktree /home/valdir/mike-tmp/fenics-f3, criada a partir de 6ad8810 (Fases 0 e 1) com a Fase 2 aplicada em commit local c488f87 ("F2 vinculos lineares (pendente validacao Luiz)"). Esse commit local inclui a correção da ressalva do Luiz na F2 (DOF dependente de *EQUATION com *BOUNDARY ou repetido em duas equações, recusado com exit 2), copiada da working tree principal às 11:59.  
**Estado:** implementação parcial, aprovada com ressalva pelo Luiz em 30/12/2026. Ressalvas corrigidas (seção 7). Para entrar em dev, a fase3 é rebaseada sobre o HEAD atual de dev, descartando o commit local c488f87 da F2; o memorial da F2 que vale é o de dev.  
**Plano de referência:** docs/historico/PLANO_AGILE_CARTAS_CCX.md v1.0, Fase 3: "Sólidos 3D: C3D20, C3D20R, C3D8R, C3D8I, C3D6, C3D15 e malhas mistas".

---

## 1. Resumo

| Elemento | Situação | Observação |
|---|---|---|
| C3D20 | **Implementado** | Hexaedro serendipity de 20 nós, integração 3x3x3, igual ao CCX. |
| C3D20R | **Implementado** | Mesmo elemento, integração reduzida 2x2x2, igual ao CCX. |
| C3D6 | **Implementado** | Prisma linear de 6 nós, quadratura customizada de 2 pontos, igual à do CCX. Com a quadratura padrão do DOLFINx (1 ponto) o resultado era errado; ver seção 2.2. |
| C3D15 | **Recusado (D1)** | Tentativa com elemento customizado no Basix não reproduziu a base serendipity de 15 nós (modos de corpo rígido não são reproduzidos). Continua recusado com exit 2 antes do solve. |
| C3D8R | **Recusado (D1)** | Integração reduzida com controle de hourglass próprio do CCX; formulação ainda não reproduzida. |
| C3D8I | **Recusado (D1)** | Modos incompatíveis; formulação ainda não reproduzida. |
| Malhas mistas | **Recusado (D1)** | A malha DOLFINx usada é de um único tipo de célula; continua a recusa "Malha com tipos de elemento misturados nao implementada". |

Nenhum fallback silencioso: os elementos não implementados continuam recusados antes do solve, citando linha, carta e tipo.

## 2. Implementação

Arquivos alterados (branch fase3):

- src/fc_solids3d.py (novo): elemento serendipity nodal de 20 nós, malha C3D20/C3D20R, malha C3D6; o protótipo de C3D15 foi removido após a revisão do Luiz.
- src/inp_parser.py: C3D6, C3D20 e C3D20R passam a ser lidos com todos os nós, inclusive linhas de continuação (antes eram registrados sem nós).
- src/inp_capabilities.py: elementos implementados C3D4, C3D6, C3D8, C3D10, C3D20, C3D20R.
- src/run_from_inp.py: despacho da malha, espaço de deslocamento serendipity nodal para C3D20/C3D20R, quadratura por elemento.
- src/fc_assembly.py: mapa elemento INP -> célula pelos 8 cantos (C3D20/C3D20R), porque a geometria P2 tem 27 pontos por célula.
- src/fc_pressure.py: faces de pressão P1..P6 para C3D20/C3D20R (mesmos cantos do C3D8), quadratura de face 3x3 (C3D20) e 2x2 (C3D20R).
- tests/test_strict_validator_f0.py: o teste que exigia a recusa do C3D20R agora verifica que o elemento em duas linhas é lido com 20 nós e aceito.
- tests/test_phase3_solids3d.py (novo): aceite de C3D20/C3D20R/C3D6, recusa exit 2 de C3D15/C3D8R/C3D8I, recusa de malha mista C3D8+C3D20, base nodal do serendipity.

### 2.1 C3D20 / C3D20R

- O Basix traz o serendipity hexaédrico quadrático com 20 DOFs, mas os DOFs de aresta são momentos em dois pontos de Gauss, não valores no nó do meio da aresta. Foi criado um elemento customizado com os mesmos coeficientes e interpolação pontual no meio de cada aresta, de modo que cada DOF é o deslocamento no nó. Assim *BOUNDARY, *CLOAD e RF, localizados por coordenada, funcionam como nos elementos existentes.
- Geometria: a malha usa o elemento de coordenadas Lagrange P2 do hexaedro (27 pontos). Os 7 pontos extras (6 centros de face e o centro) recebem a posição dada pela interpolação serendipity dos 20 nós, então o mapa geométrico é o isoparamétrico do C3D20/C3D20R, inclusive com arestas curvas.
- Os centros de face são compartilhados entre elementos vizinhos. Com centros duplicados o DOLFINx abortava (SEGV) quando havia pontos de geometria coincidentes.
- Ordenação dos nós CCX -> Basix conferida nó a nó (cantos e meios de aresta).
- Quadratura: C3D20 grau 4 (27 pontos, 3x3x3); C3D20R grau 2 (8 pontos, 2x2x2).

### 2.2 C3D6

- Prisma linear, ordem de nós CCX igual à do Basix (conferido: todos os elementos do deck têm orientação positiva e a conectividade da malha coincide).
- A quadratura padrão do DOLFINx para o prisma usa 1 ponto e dava resultado errado (diferença de 145% em |U|máx). A primeira versão usava grau 2 (8 pontos do Basix): batia com o CCX no prisma regular, mas não no distorcido.
- Correção após a revisão: o C3D6 usa a regra customizada de 2 pontos do CCX 2.23 (manual 6.2.9; gauss.f, gauss3d7 e weight3d7; e_c3d.f). No CCX, os pontos são (1/3, 1/3, -0.577350269189626) e (1/3, 1/3, +0.577350269189626), com pesos 0.5 e 0.5.
- Conversão para o prisma de referência do Basix: z = (zeta + 1) / 2, o que dá z = 0.211324865405187 e 0.788675134594813; cada peso passa a 0.25, porque o volume de referência do Basix é metade do volume de referência do CCX. A regra é passada ao DOLFINx por metadata={"quadrature_rule": "custom", ...} e vale para rigidez, cargas de corpo e média das tensões.

## 3. Comparação com o CCX 2.23 (ubuntu-calculix:condaforge-2.23)

Unidades mm–N–t (D8). Comparação nodal de U em todos os nós do *NODE PRINT, contra o .dat do CCX (referência .dat.ref do exemplo ou execução do CCX quando indicado). Diferença relativa = diferença / |U|máx do CCX.

| Caso | Elemento | Nós | \|U\|máx CCX | \|U\|máx Fenics | Dif. rel. \|U\|máx | Máx. dif. nodal rel. |
|---|---|---:|---:|---:|---:|---:|
| 0027 beam20p | C3D20 | 261 | 8,760461250e-02 | 8,760461573e-02 | 3,7e-08 | 5,7e-08 |
| beamp (beam20p com TYPE=C3D20R, CCX executado aqui) | C3D20R | 261 | 8,806896997e-02 | 8,806896844e-02 | 1,7e-08 | 5,3e-08 |
| 0011 achtelg (GRAV) | C3D20R | 81 | 1,839289056e-08 | 1,839288989e-08 | 3,6e-08 | 2,7e-07 |
| 0014 beamd3 (*DSLOAD pressão) | C3D20R | 261 | 3,793444075e-05 | 3,793444151e-05 | 2,0e-08 | 1,3e-07 |
| 0028 c3d6 adaptado (ver abaixo) | C3D6 | 16 | 5,230933526e-06 | 5,230933329e-06 | 3,8e-08 | 4,1e-08 |
| 0028 c3d6 distorcido (deck do Luiz, nós 3, 8 e 11 deslocados) | C3D6 | 16 | 5,482810707e-06 | 5,482810792e-06 | 1,5e-08 | 9,0e-08 |

Todos dentro da precisão de impressão do .dat do CCX (6 algarismos) e muito abaixo do limite de 1% da D9 para mesma malha, formulação e BCs.

O deck oficial beamp não está no repositório; foi usada uma cópia de beam20p.inp com o tipo trocado para C3D20R, em /home/valdir/mike-tmp/fenics-f3-work/beamp.

O exemplo 0028 c3d6.inp usa *ORIENTATION, *MEMBRANE e *EXPANSION, que pertencem a outras fases e são recusados. Foi usada uma cópia adaptada sem essas cartas e com *ELASTIC sem a coluna de temperatura, em /home/valdir/mike-tmp/fenics-f3-work/c3d6. O arquivo do Luiz não foi alterado. A orientação é retangular alinhada aos eixos globais e o material é isotrópico, então retirá-la não muda o resultado.

## 4. Suíte e regressão

Resultados anteriores à revisão do Luiz (resultados após a correção na seção 7):

- Suíte completa no Docker edss/fenicsx:dev: **240 passed**, 0 falhas.
- Regressão 0001–0008: manifestos dos passos idênticos e VTU/JSON idênticos byte a byte à linha de base /tmp/mike-mdf15-reg.
- Rodas ALWHEEL-STATIC-02 (|U|máx 1,5246356158785555) e DEMO-RODAGEN-STATIC-02 (|U|máx 0,35310747627628364), com --profile fc --units mm-N-MPa-t-s --solver cg-gamg --rtol 1e-10: manifestos e VTU/JSON idênticos byte a byte à linha de base, e |U|máx igual às referências.

## 5. Decisões e limitações

- C3D15, C3D8R, C3D8I e malhas mistas continuam recusados (D1).
- O perfil FC (--profile fc) continua aceitando somente C3D4; os novos elementos rodam no caminho genérico.
- NLGEOM e análise térmica com C3D6/C3D20/C3D20R não foram validados nesta fase.
- Saída de tensões continua DG0 (média na célula), como nos elementos existentes.
- src/fc_constraints.py só recebeu o registro de início do solver; o cálculo dos vínculos não foi alterado. Vínculos da F2 combinados com os novos elementos não foram testados.

## 6. Pendências

- C3D15: reproduzir a base serendipity de 15 nós (o protótipo foi removido; pode ser recuperado do histórico anterior ao rebase, commit 4ccefa2, base da branch fase4).
- C3D8R (hourglass do CCX) e C3D8I (modos incompatíveis).
- Malhas mistas.

## 7. Revisão do Luiz e correções (30/12/2026)

Parecer do Luiz sobre a fase3 em 4ccefa2: **aprovado com ressalva**. Ele reproduziu 0011, 0014, 0027, 0028 e o C3D20R com arestas curvas contra o CCX 2.23, com diferenças entre 4,1e-8 e 3,4e-7.

1. **C3D6 distorcido (médio, obrigatório).** Com os 8 pontos anteriores, o CCX dava |U|máx = 5,482811e-06 e o Fenics-EDSS 5,385178e-06, com erro nodal de 4,7%. Foi implementada a regra de 2 pontos do CCX (seção 2.2). Na primeira tentativa, o resultado passou a bater com o CCX: diferença nodal máxima relativa de 9,0e-08. O C3D6 regular e os demais casos da seção 3 mantiveram as mesmas diferenças.
   - Novo arquivo tests/test_phase3_review_fixes.py: compara os decks C3D6 distorcido e regular com os .dat do CCX 2.23 guardados em tests/fixtures/c3d6/, confere os pontos e a integral da quadratura e testa a recusa do C3D15.
2. **Protótipo de C3D15 (baixo).** O protótipo foi removido de fc_solids3d.py e do despacho em run_from_inp.py. O validador inp_capabilities.py recusa o C3D15 antes do despacho; build_mesh_dispatch também chama esse validador se receber C3D15. A recusa continua com exit 2.
3. **run_status.json (info).** O campo solver_run mantém o nome e passa a indicar se a execução entrou no solver. Começa como false, muda para true quando o solver linear ou o solver dos vínculos é chamado, e as falhas gravam esse valor real. A malha mista recusada antes do solve agora grava solver_run false; uma falha depois do solve continua gravando true. O FemEDSS-app não lê solver_run: em app/services/resultados.py ele lê apenas status e solver de run_status.json.

### Resultados após as correções

- Suíte completa no Docker edss/fenicsx:dev, antes do rebase: **245 passed**, 0 falhas.
- Regressão 0001–0008 e rodas ALWHEEL e RODAGEN após as correções: manifestos dos passos idênticos e VTU/JSON de reações idênticos byte a byte à linha de base /tmp/mike-mdf15-reg. ALWHEEL |U|máx 1,5246356158785555; RODAGEN |U|máx 0,35310747627628364.
- Após o rebase sobre dev, a suíte completa foi repetida, conforme exigido antes do merge fast-forward; o resultado dessa execução é informado ao Luiz com o hash final.
