# Fase 3 — Sólidos 3D (Memorial)

**Data:** 30/12/2026 (America/Sao_Paulo, UTC-3)  
**Branch:** fase3, worktree /home/valdir/mike-tmp/fenics-f3, criada a partir de 6ad8810 (Fases 0 e 1) com a Fase 2 aplicada em commit local c488f87 ("F2 vinculos lineares (pendente validacao Luiz)"). Esse commit local inclui a correção da ressalva do Luiz na F2 (DOF dependente de *EQUATION com *BOUNDARY ou repetido em duas equações, recusado com exit 2), copiada da working tree principal às 11:59.  
**Estado:** implementação parcial, pendente de validação do Luiz. Sem push e sem merge. Antes do merge, a fase3 será rebaseada sobre o commit da F2 em dev, descartando o commit local da F2.  
**Plano de referência:** docs/PLANO_AGILE_CARTAS_CCX.md v1.0, Fase 3: "Sólidos 3D: C3D20, C3D20R, C3D8R, C3D8I, C3D6, C3D15 e malhas mistas".

---

## 1. Resumo

| Elemento | Situação | Observação |
|---|---|---|
| C3D20 | **Implementado** | Hexaedro serendipity de 20 nós, integração 3x3x3, igual ao CCX. |
| C3D20R | **Implementado** | Mesmo elemento, integração reduzida 2x2x2, igual ao CCX. |
| C3D6 | **Implementado** | Prisma linear de 6 nós, quadratura de 8 pontos (grau 2). Com a quadratura padrão do DOLFINx (1 ponto) o resultado era errado; ver seção 2.2. |
| C3D15 | **Recusado (D1)** | Tentativa com elemento customizado no Basix não reproduziu a base serendipity de 15 nós (modos de corpo rígido não são reproduzidos). Continua recusado com exit 2 antes do solve. |
| C3D8R | **Recusado (D1)** | Integração reduzida com controle de hourglass próprio do CCX; formulação ainda não reproduzida. |
| C3D8I | **Recusado (D1)** | Modos incompatíveis; formulação ainda não reproduzida. |
| Malhas mistas | **Recusado (D1)** | A malha DOLFINx usada é de um único tipo de célula; continua a recusa "Malha com tipos de elemento misturados nao implementada". |

Nenhum fallback silencioso: os elementos não implementados continuam recusados antes do solve, citando linha, carta e tipo.

## 2. Implementação

Arquivos alterados (branch fase3):

- src/fc_solids3d.py (novo): elemento serendipity nodal de 20 nós, malha C3D20/C3D20R, malha C3D6; contém também o protótipo de C3D15, que não é chamado.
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
- A quadratura padrão do DOLFINx para o prisma usa 1 ponto e dava resultado errado (diferença de 145% em |U|máx). Com grau 2 (8 pontos) o resultado bate com o CCX.

## 3. Comparação com o CCX 2.23 (ubuntu-calculix:condaforge-2.23)

Unidades mm–N–t (D8). Comparação nodal de U em todos os nós do *NODE PRINT, contra o .dat do CCX (referência .dat.ref do exemplo ou execução do CCX quando indicado). Diferença relativa = diferença / |U|máx do CCX.

| Caso | Elemento | Nós | \|U\|máx CCX | \|U\|máx Fenics | Dif. rel. \|U\|máx | Máx. dif. nodal rel. |
|---|---|---:|---:|---:|---:|---:|
| 0027 beam20p | C3D20 | 261 | 8,760461250e-02 | 8,760461573e-02 | 3,7e-08 | 5,7e-08 |
| beamp (beam20p com TYPE=C3D20R, CCX executado aqui) | C3D20R | 261 | 8,806896997e-02 | 8,806896844e-02 | 1,7e-08 | 5,3e-08 |
| 0011 achtelg (GRAV) | C3D20R | 81 | 1,839289056e-08 | 1,839288989e-08 | 3,6e-08 | 2,7e-07 |
| 0014 beamd3 (*DSLOAD pressão) | C3D20R | 261 | 3,793444075e-05 | 3,793444151e-05 | 2,0e-08 | 1,3e-07 |
| 0028 c3d6 adaptado (ver abaixo) | C3D6 | 16 | 5,230933526e-06 | 5,230933329e-06 | 3,8e-08 | 4,1e-08 |

Todos dentro da precisão de impressão do .dat do CCX (6 algarismos) e muito abaixo do limite de 1% da D9 para mesma malha, formulação e BCs.

O deck oficial beamp não está no repositório; foi usada uma cópia de beam20p.inp com o tipo trocado para C3D20R, em /home/valdir/mike-tmp/fenics-f3-work/beamp.

O exemplo 0028 c3d6.inp usa *ORIENTATION, *MEMBRANE e *EXPANSION, que pertencem a outras fases e são recusados. Foi usada uma cópia adaptada sem essas cartas e com *ELASTIC sem a coluna de temperatura, em /home/valdir/mike-tmp/fenics-f3-work/c3d6. O arquivo do Luiz não foi alterado. A orientação é retangular alinhada aos eixos globais e o material é isotrópico, então retirá-la não muda o resultado.

## 4. Suíte e regressão

- Suíte completa no Docker edss/fenicsx:dev: **240 passed**, 0 falhas.
- Regressão 0001–0008: manifestos dos passos idênticos e VTU/JSON idênticos byte a byte à linha de base /tmp/mike-mdf15-reg.
- Rodas ALWHEEL-STATIC-02 (|U|máx 1,5246356158785555) e DEMO-RODAGEN-STATIC-02 (|U|máx 0,35310747627628364), com --profile fc --units mm-N-MPa-t-s --solver cg-gamg --rtol 1e-10: manifestos e VTU/JSON idênticos byte a byte à linha de base, e |U|máx igual às referências.

## 5. Decisões e limitações

- C3D15, C3D8R, C3D8I e malhas mistas continuam recusados (D1).
- O perfil FC (--profile fc) continua aceitando somente C3D4; os novos elementos rodam no caminho genérico.
- NLGEOM e análise térmica com C3D6/C3D20/C3D20R não foram validados nesta fase.
- Saída de tensões continua DG0 (média na célula), como nos elementos existentes.
- src/fc_constraints.py não foi alterado. Vínculos da F2 combinados com os novos elementos não foram testados.

## 6. Pendências

- Validação do Luiz.
- C3D15: reproduzir a base serendipity de 15 nós (o protótipo em fc_solids3d.py não é usado).
- C3D8R (hourglass do CCX) e C3D8I (modos incompatíveis).
- Malhas mistas.
- Rebase da fase3 sobre o commit da F2 em dev antes do merge.
