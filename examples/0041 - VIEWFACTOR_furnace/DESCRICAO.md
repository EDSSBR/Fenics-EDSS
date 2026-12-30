# 0041 – *VIEWFACTOR (furnace.inp)

**O que é o exemplo**
- Forno: 300 cascas S6 e 5 elementos de fluido D (rede de escoamento do gás), transferência de calor transiente em três passos.
- Temperatura inicial 300; a base (Ndown) vai a 1000 pela amplitude A1; nó 603 a 300; vazão mássica nos nós 609 a 613; radiação de cavidade R1CR e convecção forçada F2FC com o gás.
- `*VIEWFACTOR` é calculado, gravado, lido e mantido entre os passos.

**Por que faz parte do projeto**
- Carta(s) validada(s): *VIEWFACTOR. `*VIEWFACTOR`: fatores de vista para radiação em cavidade.
- Fase do plano Fenics-EDSS: Fase 6 (térmica).
- Comparação: temperaturas do gás (NGAS) ao longo do tempo no `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. Densidade 7800 não é compatível com t/mm³; o deck usa outro sistema de unidades.

![BCs](0041_BCs.png)

Resultado final do CCX: ![Resultado CCX](0041_RESULTADO_CCX.png)
