# 0056 – *DEFORMATION PLASTICITY (beampl.inp)

**O que é o exemplo**
- Viga em balanço com 32 elementos C3D20R, estática com NLGEOM.
- Apoios em uz (CN7) e nos nós 1 e 2; cargas axiais nos conjuntos N1 a N5; `*DEFORMATION PLASTICITY` (Ramberg-Osgood).

**Por que faz parte do projeto**
- Carta(s) validada(s): *DEFORMATION PLASTICITY. `*DEFORMATION PLASTICITY`.
- Fase do plano Fenics-EDSS: Fase 8 (não linearidade e plasticidade).
- Comparação: deslocamentos e tensões do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0056_BCs.png)

Resultado final do CCX: ![Resultado CCX](0056_RESULTADO_CCX.png)
