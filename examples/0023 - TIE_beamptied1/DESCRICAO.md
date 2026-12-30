# 0023 – *TIE (beamptied1.inp)

**O que é o exemplo**
- Viga em balanço com 32 elementos C3D20R, análise estática linear, base engastada (FIX).
- `*TIE T1` cola a superfície escrava nodal `Ndep` à superfície mestre `indf`; carga de 1 em y no conjunto LOAD.

**Por que faz parte do projeto**
- Carta(s) validada(s): *TIE. `*TIE`: união de malhas não conformes com superfície escrava nodal.
- Fase do plano Fenics-EDSS: Fase 2 (restrições lineares).
- Comparação: deslocamentos e tensões do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0023_BCs.png)

Resultado final do CCX: ![Resultado CCX](0023_RESULTADO_CCX.png)
