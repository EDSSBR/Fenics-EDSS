# 0029 – *TRANSFORM (beamptrans.inp)

**O que é o exemplo**
- Viga em balanço com 32 elementos C3D20R, estática com NLGEOM em dois passos.
- Base engastada (FIX); `*TRANSFORM TYPE=C` define sistema cilíndrico em todos os nós; cargas de 1 no nó 5, no passo 2 moduladas pelas amplitudes A1 e A2.

**Por que faz parte do projeto**
- Carta(s) validada(s): *TRANSFORM. `*TRANSFORM`: sistema de coordenadas nodal, aqui cilíndrico, em que são interpretadas BCs e cargas.
- Fase do plano Fenics-EDSS: Fase 4 (materiais e sistemas de coordenadas).
- Comparação: deslocamentos no sistema global do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0029_BCs.png)

Resultado final do CCX: ![Resultado CCX](0029_RESULTADO_CCX.png)
