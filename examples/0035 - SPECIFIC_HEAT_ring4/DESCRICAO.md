# 0035 – *SPECIFIC HEAT, *COUPLED TEMPERATURE-DISPLACEMENT, *GAP HEAT GENERATION (ring4.inp)

**O que é o exemplo**
- Dois anéis concêntricos axissimétricos CAX8, análise termo-mecânica acoplada com NLGEOM.
- Contato surface to surface com atrito 0,3 e `*GAP HEAT GENERATION, USER`; apoios em uy nos nós 5 e 15; temperatura 293 prescrita no conjunto FIXTEMP; temperatura inicial 293.

**Por que faz parte do projeto**
- Carta(s) validada(s): *SPECIFIC HEAT, *COUPLED TEMPERATURE-DISPLACEMENT, *GAP HEAT GENERATION. `*SPECIFIC HEAT`, `*COUPLED TEMPERATURE-DISPLACEMENT` e `*GAP HEAT GENERATION`.
- Fase do plano Fenics-EDSS: Fase 6 (térmica).
- Comparação: temperaturas do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0035_BCs.png)

Resultado final do CCX: ![Resultado CCX](0035_RESULTADO_CCX.png)
