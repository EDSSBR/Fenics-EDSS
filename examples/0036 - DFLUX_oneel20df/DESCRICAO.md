# 0036 – *DFLUX (oneel20df.inp)

**O que é o exemplo**
- Um único cubo C3D20R em transferência de calor em regime permanente.
- Temperatura inicial 0; conjunto FIX com temperatura 0; fluxo `*DFLUX 1, S1, −100` na face S1.

**Por que faz parte do projeto**
- Carta(s) validada(s): *DFLUX. `*DFLUX`: fluxo de calor distribuído em face de elemento.
- Fase do plano Fenics-EDSS: Fase 6 (térmica).
- Comparação: temperaturas e fluxo de calor do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0036_BCs.png)

Resultado final do CCX: ![Resultado CCX](0036_RESULTADO_CCX.png)
