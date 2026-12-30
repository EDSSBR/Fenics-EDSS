# 0064 – *GAP (gap2.inp)

**O que é o exemplo**
- Dois cubos C3D8 sobrepostos ligados por 4 elementos GAPUNI, estática com NLGEOM.
- Base engastada (Nfix) e apoios em ux, uy (Nfixxy); cargas de −0,25 em z nos nós do topo.

**Por que faz parte do projeto**
- Carta(s) validada(s): *GAP. `*GAP`: elementos de folga GAPUNI.
- Fase do plano Fenics-EDSS: Fase 9 (contact).
- Comparação: campos do `.frd.ref` (o `.dat.ref` está vazio). Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0064_BCs.png)

Resultado final do CCX: ![Resultado CCX](0064_RESULTADO_CCX.png)
