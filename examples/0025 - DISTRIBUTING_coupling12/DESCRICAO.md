# 0025 – *DISTRIBUTING (coupling12.inp)

**O que é o exemplo**
- Viga em balanço de seção em L com 24 elementos C3D20R, análise estática linear, base engastada (FIX).
- `*COUPLING` com nó de referência 262 e superfície S1, seguido de `*DISTRIBUTING` (DOF 4); momento `*CLOAD` de 131,4474 no DOF 4 do nó 262.

**Por que faz parte do projeto**
- Carta(s) validada(s): *DISTRIBUTING. `*DISTRIBUTING`: acoplamento distribuidor que aplica momento a uma superfície.
- Fase do plano Fenics-EDSS: Fase 2 (restrições lineares).
- Comparação: força e momento de seção (`*SECTION PRINT`) do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0025_BCs.png)

Resultado final do CCX: ![Resultado CCX](0025_RESULTADO_CCX.png)
