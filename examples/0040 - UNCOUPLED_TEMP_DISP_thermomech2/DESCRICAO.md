# 0040 – *UNCOUPLED TEMPERATURE-DISPLACEMENT (thermomech2.inp)

**O que é o exemplo**
- Duas vigas em balanço com 64 elementos C3D20, em três passos: termo-mecânico desacoplado, transferência de calor e estático.
- Apoios mecânicos em Nfix e nos nós 45, 306, 33 e 294; temperaturas prescritas 0 (Nt0) e 500 depois 600 (Nt1000); radiação de cavidade R2CR entre as vigas.

**Por que faz parte do projeto**
- Carta(s) validada(s): *UNCOUPLED TEMPERATURE-DISPLACEMENT. `*UNCOUPLED TEMPERATURE-DISPLACEMENT`: cálculo térmico seguido do mecânico com expansão térmica.
- Fase do plano Fenics-EDSS: Fase 6 (térmica).
- Comparação: temperaturas, deslocamentos e fluxo de calor do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0040_BCs.png)

Resultado final do CCX: ![Resultado CCX](0040_RESULTADO_CCX.png)
