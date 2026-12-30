# 0084 – *OUTPUT (beam_sens_ps13.inp)

**O que é o exemplo**
- Viga com 40 elementos C3D8, estática linear seguida de passo de sensibilidade.
- Apoios nos nós 5, 48, 129, 130, 192 e 193; cargas de −3250000 em z nos nós 71 e 73; `*OUTPUT, FIELD` controla a saída.

**Por que faz parte do projeto**
- Carta(s) validada(s): *OUTPUT. `*OUTPUT`: controle de saída de resultados.
- Fase do plano Fenics-EDSS: Fase 11 (cobertura estrutural restante).
- Comparação: respostas de projeto do `.dat.ref` e campos do `.frd.ref`. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0084_BCs.png)

Resultado final do CCX: ![Resultado CCX](0084_RESULTADO_CCX.png)
