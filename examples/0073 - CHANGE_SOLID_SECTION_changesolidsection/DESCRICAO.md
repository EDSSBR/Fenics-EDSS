# 0073 – *CHANGE SOLID SECTION (changesolidsection.inp)

**O que é o exemplo**
- Viga em balanço com 32 elementos C3D20R, dois passos estáticos, base engastada (FIX).
- Carga de 1 em y no conjunto LOAD; no passo 2, `*CHANGE SOLID SECTION` troca o material de EL (E = 210000) para EL2 (E = 105000).

**Por que faz parte do projeto**
- Carta(s) validada(s): *CHANGE SOLID SECTION. `*CHANGE SOLID SECTION`: troca de seção/material entre passos.
- Fase do plano Fenics-EDSS: Fase 11 (cobertura estrutural restante).
- Comparação: campos do `.frd.ref` (o `.dat.ref` está vazio). Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0073_BCs.png)

Resultado final do CCX: ![Resultado CCX](0073_RESULTADO_CCX.png)
