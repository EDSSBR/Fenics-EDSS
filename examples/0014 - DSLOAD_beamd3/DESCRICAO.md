# 0014 – *DSLOAD (beamd3.inp)

**O que é o exemplo**
- Viga em balanço de 1 × 1 × 8 com 32 elementos C3D20R, análise estática linear.
- A base (conjunto CN7) é engastada em ux, uy e uz; a face livre é a superfície `SUR1` e recebe `*DSLOAD SUR1, P, −1` (tração).

**Por que faz parte do projeto**
- Carta(s) validada(s): *DSLOAD. `*DSLOAD`: pressão aplicada sobre superfície nomeada.
- Fase do plano Fenics-EDSS: Fase 1 (estática completa).
- Comparação: deslocamentos e tensões do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0014_BCs.png)

Resultado final do CCX: ![Resultado CCX](0014_RESULTADO_CCX.png)
