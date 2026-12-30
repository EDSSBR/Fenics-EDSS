# 0051 – *HYPERFOAM (beamhf.inp)

**O que é o exemplo**
- Viga em balanço com 32 elementos C3D20R, estática com NLGEOM, material hyperfoam N=2.
- Apoios em uz (CN7) e nos nós 1 e 2; cargas axiais nos conjuntos N1 a N5 que tracionam a viga.

**Por que faz parte do projeto**
- Carta(s) validada(s): *HYPERFOAM. `*HYPERFOAM`: material hiperelástico compressível (espuma).
- Fase do plano Fenics-EDSS: Fase 8 (não linearidade e plasticidade).
- Comparação: deslocamentos e tensões do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0051_BCs.png)

Resultado final do CCX: ![Resultado CCX](0051_RESULTADO_CCX.png)
