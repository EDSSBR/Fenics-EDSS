# 0065 – *CONTACT PRINT (contactenergy.inp)

**O que é o exemplo**
- Dois cubos C3D8 sobrepostos, contato surface to surface, estática.
- Base engastada (Nfix) e apoios em ux, uy (Nfixxy); cargas de −1 em z nos nós do topo; `*CONTACT PRINT` pede a energia de contato.

**Por que faz parte do projeto**
- Carta(s) validada(s): *CONTACT PRINT. `*CONTACT PRINT`: saída impressa de contato.
- Fase do plano Fenics-EDSS: Fase 9 (contact).
- Comparação: deslocamentos, reações, energia interna e energia de contato do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0065_BCs.png)

Resultado final do CCX: ![Resultado CCX](0065_RESULTADO_CCX.png)
