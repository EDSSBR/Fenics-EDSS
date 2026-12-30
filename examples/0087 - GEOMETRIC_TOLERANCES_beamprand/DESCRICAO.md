# 0087 – *GEOMETRIC TOLERANCES (beamprand.inp)

**O que é o exemplo**
- Viga em balanço com 30 elementos C3D20R, base engastada (FIX).
- Passo `*ROBUST DESIGN, RANDOMFIELD` com comprimento de correlação 2 e `*GEOMETRIC TOLERANCES TYPE=NORMAL` (média 0, desvio 0,1) nos nós Ndesign.

**Por que faz parte do projeto**
- Carta(s) validada(s): *GEOMETRIC TOLERANCES. `*GEOMETRIC TOLERANCES`: tolerâncias geométricas em análise de robust design.
- Fase do plano Fenics-EDSS: Fase 11 (cobertura estrutural restante).
- Comparação: autovalores e confiabilidade do `.dat.ref` e campos do `.frd.ref`. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0087_BCs.png)

Resultado final do CCX: ![Resultado CCX](0087_RESULTADO_CCX.png)
