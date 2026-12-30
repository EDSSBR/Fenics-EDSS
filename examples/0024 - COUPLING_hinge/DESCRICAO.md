# 0024 – *COUPLING, *KINEMATIC (hinge.inp)

**O que é o exemplo**
- Viga em balanço com 32 elementos C3D20R, estática com NLGEOM.
- `*COUPLING` com nó de referência 262 e superfície S1, seguido de `*KINEMATIC` (DOFs 1 a 3); o nó 262 é restringido e recebe rotação prescrita de 1,57 rad em rz, simulando uma dobradiça.

**Por que faz parte do projeto**
- Carta(s) validada(s): *COUPLING, *KINEMATIC. `*COUPLING` e `*KINEMATIC`: acoplamento cinemático de uma superfície a um nó de referência.
- Fase do plano Fenics-EDSS: Fase 2 (restrições lineares).
- Comparação: deslocamentos do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0024_BCs.png)

Resultado final do CCX: ![Resultado CCX](0024_RESULTADO_CCX.png)
