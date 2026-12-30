# 0076 – *CYCLIC SYMMETRY MODEL, *SELECT CYCLIC SYMMETRY MODES (segmentnum.inp)

**O que é o exemplo**
- Segmento de disco com 96 elementos C3D20, análise modal com 10 modos.
- `*CYCLIC SYMMETRY MODEL, N=12` em torno do eixo x; `*TIE, CYCLIC SYMMETRY` liga as faces laterais left e right; `*SELECT CYCLIC SYMMETRY MODES` escolhe o diâmetro nodal 2; não há apoios nem cargas.

**Por que faz parte do projeto**
- Carta(s) validada(s): *CYCLIC SYMMETRY MODEL, *SELECT CYCLIC SYMMETRY MODES. `*CYCLIC SYMMETRY MODEL` e `*SELECT CYCLIC SYMMETRY MODES`.
- Fase do plano Fenics-EDSS: Fase 11 (cobertura estrutural restante).
- Comparação: frequências por diâmetro nodal do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0076_BCs.png)

Resultado final do CCX: ![Resultado CCX](0076_RESULTADO_CCX.png)
