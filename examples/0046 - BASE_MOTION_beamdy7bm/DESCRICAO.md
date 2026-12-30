# 0046 – *BASE MOTION (beamdy7bm.inp)

**O que é o exemplo**
- Viga em balanço com 32 elementos C3D20R; base engastada (CN7) no passo modal de 10 modos.
- No passo `*MODAL DYNAMIC`, `*BASE MOTION` DOF 2, tipo deslocamento, aplica à base o movimento da amplitude A1.

**Por que faz parte do projeto**
- Carta(s) validada(s): *BASE MOTION. `*BASE MOTION`: excitação pela base.
- Fase do plano Fenics-EDSS: Fase 7 (dinâmica).
- Comparação: frequências e deslocamentos ao longo do tempo no `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0046_BCs.png)

Resultado final do CCX: ![Resultado CCX](0046_RESULTADO_CCX.png)
