# 0079 – *NO ANALYSIS (beamnoan.inp)

**O que é o exemplo**
- Viga em balanço com 32 elementos C3D20R, base engastada (FIX), carga de 1 em y no conjunto LOAD.
- O passo usa `*NO ANALYSIS`: o deck é lido e verificado, sem resolver.

**Por que faz parte do projeto**
- Carta(s) validada(s): *NO ANALYSIS. `*NO ANALYSIS`: checagem do deck sem análise, útil para testar o leitor e o validador.
- Fase do plano Fenics-EDSS: Fase 11 (cobertura estrutural restante).
- Comparação: o `.dat.ref` só traz o cabeçalho do passo; a verificação é a leitura sem erro. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0079_BCs.png)

Resultado final do CCX: ![Resultado CCX](0079_RESULTADO_CCX.png)
