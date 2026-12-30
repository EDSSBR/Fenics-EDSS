# 0030 – *DISTRIBUTION (beampo4.inp)

**O que é o exemplo**
- Viga em balanço com 32 elementos C3D20R, análise estática linear, base engastada (CN7).
- Material ortotrópico; `*DISTRIBUTION DI` define a orientação por elemento, usada por `*ORIENTATION OR`; cargas de 1 em y na ponta (LAST).

**Por que faz parte do projeto**
- Carta(s) validada(s): *DISTRIBUTION. `*DISTRIBUTION`: distribuição de valores (orientação) por elemento.
- Fase do plano Fenics-EDSS: Fase 4 (materiais e sistemas de coordenadas).
- Comparação: deslocamentos e tensões do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0030_BCs.png)

Resultado final do CCX: ![Resultado CCX](0030_RESULTADO_CCX.png)
