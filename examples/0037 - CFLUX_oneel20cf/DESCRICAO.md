# 0037 – *CFLUX (oneel20cf.inp)

**O que é o exemplo**
- Um único cubo C3D20R em transferência de calor em regime permanente.
- Temperatura inicial 0; conjunto FIX com temperatura 0; fluxo concentrado `*CFLUX` de 10 em cada um de 8 nós.

**Por que faz parte do projeto**
- Carta(s) validada(s): *CFLUX. `*CFLUX`: fluxo de calor concentrado em nós.
- Fase do plano Fenics-EDSS: Fase 6 (térmica).
- Comparação: temperaturas e fluxo de calor do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0037_BCs.png)

Resultado final do CCX: ![Resultado CCX](0037_RESULTADO_CCX.png)
