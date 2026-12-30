# 0026 – *DISTRIBUTING COUPLING (pret3.inp)

**O que é o exemplo**
- Estrutura tipo parafuso: 8 elementos C3D20R, 1 viga B31 e 2 elementos DCOUP3D.
- Base engastada (FIX); `*PRE-TENSION SECTION` no elemento 1 (viga) com nó 99, onde atua carga de 1; `*DISTRIBUTING COUPLING` liga os acoplamentos; `*EQUATION` prende os nós 100 e 101.

**Por que faz parte do projeto**
- Carta(s) validada(s): *DISTRIBUTING COUPLING. `*DISTRIBUTING COUPLING`: acoplamento distribuidor definido por elemento DCOUP3D.
- Fase do plano Fenics-EDSS: Fase 2 (restrições lineares).
- Comparação: deslocamentos e reações do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0026_BCs.png)

Resultado final do CCX: ![Resultado CCX](0026_RESULTADO_CCX.png)
