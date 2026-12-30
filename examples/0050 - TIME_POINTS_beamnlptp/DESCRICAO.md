# 0050 – *TIME POINTS (beamnlptp.inp)

**O que é o exemplo**
- Viga em balanço com 32 elementos C3D20R, estática geometricamente não linear (NLGEOM).
- Base engastada (CN7); cargas de 5 em y na ponta (LAST); `*TIME POINTS T1` = 0,4, 0,6 e 0,9 define os instantes de saída.

**Por que faz parte do projeto**
- Carta(s) validada(s): *TIME POINTS. `*TIME POINTS`: saída em instantes definidos.
- Fase do plano Fenics-EDSS: Fase 8 (não linearidade e plasticidade).
- Comparação: deslocamentos e tensões nos instantes de T1 no `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0050_BCs.png)

Resultado final do CCX: ![Resultado CCX](0050_RESULTADO_CCX.png)
