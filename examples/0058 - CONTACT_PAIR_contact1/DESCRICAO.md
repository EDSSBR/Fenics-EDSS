# 0058 – *CONTACT PAIR, *SURFACE INTERACTION, *SURFACE BEHAVIOR (contact1.inp)

**O que é o exemplo**
- Dois cubos C3D8 sobrepostos, contato node to surface com comportamento exponencial, estática com NLGEOM.
- Base engastada (Nfix) e apoios em ux, uy (Nfixxy); nós do cubo superior amarrados por `*EQUATION`; carga de −1 em z no nó 10.

**Por que faz parte do projeto**
- Carta(s) validada(s): *CONTACT PAIR, *SURFACE INTERACTION, *SURFACE BEHAVIOR. `*CONTACT PAIR`, `*SURFACE INTERACTION` e `*SURFACE BEHAVIOR`.
- Fase do plano Fenics-EDSS: Fase 9 (contact).
- Comparação: deslocamentos, reações e tensões do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0058_BCs.png)

Resultado final do CCX: ![Resultado CCX](0058_RESULTADO_CCX.png)
