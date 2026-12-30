# 0045 – *DAMPING (dashpot6.inp)

**O que é o exemplo**
- Sistema massa-mola (SPRINGA de rigidez 10 e cubo C3D8) em dinâmica implícita direta.
- Nós 1 e 2 apoiados; nós da massa amarrados ao nó 2 por `*EQUATION`; `*DAMPING ALPHA=160256.4`; cargas de 1 em x nos nós 4, 5, 8 e 9.

**Por que faz parte do projeto**
- Carta(s) validada(s): *DAMPING. `*DAMPING`: amortecimento de Rayleigh do material em dinâmica.
- Fase do plano Fenics-EDSS: Fase 7 (dinâmica).
- Comparação: deslocamentos ao longo do tempo no `.dat.ref` e campos do `.frd.ref`. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0045_BCs.png)

Resultado final do CCX: ![Resultado CCX](0045_RESULTADO_CCX.png)
