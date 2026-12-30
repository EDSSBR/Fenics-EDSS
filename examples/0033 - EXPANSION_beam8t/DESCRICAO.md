# 0033 – *EXPANSION, *TEMPERATURE (beam8t.inp)

**O que é o exemplo**
- Viga em balanço com 256 elementos C3D8 e dois materiais com expansão térmica diferente (1e-6 e 2e-6, zero em 293).
- Base engastada (FIX); temperatura inicial 293 e `*TEMPERATURE` de 500 em todos os nós no passo estático.

**Por que faz parte do projeto**
- Carta(s) validada(s): *EXPANSION, *TEMPERATURE. `*EXPANSION` e `*TEMPERATURE`: tensões térmicas por temperatura prescrita.
- Fase do plano Fenics-EDSS: Fase 6 (térmica).
- Comparação: deslocamentos e tensões do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0033_BCs.png)

Resultado final do CCX: ![Resultado CCX](0033_RESULTADO_CCX.png)
