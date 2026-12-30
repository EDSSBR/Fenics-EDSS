# 0018 – *MPC (beammpc.inp)

**O que é o exemplo**
- Viga em balanço com 32 elementos C3D20R, análise estática linear, base engastada (conjunto FIX).
- `*MPC BEAM, 105, 125` liga dois nós como uma viga rígida; carga de 1 em y no conjunto LOAD.

**Por que faz parte do projeto**
- Carta(s) validada(s): *MPC. `*MPC`: restrições multiponto do tipo BEAM.
- Fase do plano Fenics-EDSS: Fase 2 (restrições lineares).
- Comparação: deslocamentos do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0018_BCs.png)

Resultado final do CCX: ![Resultado CCX](0018_RESULTADO_CCX.png)
