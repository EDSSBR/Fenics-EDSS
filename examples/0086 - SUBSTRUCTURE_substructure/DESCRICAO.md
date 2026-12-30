# 0086 – *SUBSTRUCTURE GENERATE, *SUBSTRUCTURE MATRIX OUTPUT, *RETAINED NODAL DOFS (substructure.inp)

**O que é o exemplo**
- Viga em balanço com 32 elementos C3D20R, base engastada (FIX).
- O passo `*SUBSTRUCTURE GENERATE` gera a subestrutura, retendo os DOFs 1 a 3 do conjunto N1 (`*RETAINED NODAL DOFS`), e `*SUBSTRUCTURE MATRIX OUTPUT` grava a matriz.

**Por que faz parte do projeto**
- Carta(s) validada(s): *SUBSTRUCTURE GENERATE, *SUBSTRUCTURE MATRIX OUTPUT, *RETAINED NODAL DOFS. `*SUBSTRUCTURE GENERATE`, `*SUBSTRUCTURE MATRIX OUTPUT` e `*RETAINED NODAL DOFS`: subestruturação.
- Fase do plano Fenics-EDSS: Fase 11 (cobertura estrutural restante).
- Comparação: o `.dat.ref` está vazio e não há `.frd.ref`; a referência é a matriz de subestrutura gerada pelo CCX, que não foi copiada para esta pasta. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0086_BCs.png)

Resultado final do CCX: ![Resultado CCX](0086_RESULTADO_CCX.png)
