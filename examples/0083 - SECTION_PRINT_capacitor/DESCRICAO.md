# 0083 – *SECTION PRINT (capacitor.inp)

**O que é o exemplo**
- Placa fina com 10 elementos C3D20, transferência de calor em regime permanente (analogia com capacitor).
- Potenciais prescritos 2 (Nin) e 1 (Nout); `*SECTION PRINT` calcula o fluxo através da superfície S1.

**Por que faz parte do projeto**
- Carta(s) validada(s): *SECTION PRINT. `*SECTION PRINT`: fluxo total através de uma superfície.
- Fase do plano Fenics-EDSS: Fase 11 (cobertura estrutural restante).
- Comparação: fluxo de calor na superfície S1 do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0083_BCs.png)

Resultado final do CCX: ![Resultado CCX](0083_RESULTADO_CCX.png)
