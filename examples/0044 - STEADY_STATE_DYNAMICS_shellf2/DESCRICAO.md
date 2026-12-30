# 0044 – *STEADY STATE DYNAMICS, *MODAL DAMPING (shellf2.inp)

**O que é o exemplo**
- Casca em balanço com 4 elementos S8, espessura nodal 0,01; borda engastada (Nfixx, DOFs 1 a 6).
- Passo modal com 10 modos; depois `*STEADY STATE DYNAMICS` de 19000 a 20000 com pressão 1 nas faces e `*MODAL DAMPING` de Rayleigh.

**Por que faz parte do projeto**
- Carta(s) validada(s): *STEADY STATE DYNAMICS, *MODAL DAMPING. `*STEADY STATE DYNAMICS` e `*MODAL DAMPING`: resposta harmônica.
- Fase do plano Fenics-EDSS: Fase 7 (dinâmica).
- Comparação: frequências e deslocamentos do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0044_BCs.png)

Resultado final do CCX: ![Resultado CCX](0044_RESULTADO_CCX.png)
