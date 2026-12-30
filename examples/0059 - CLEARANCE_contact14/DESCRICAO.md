# 0059 – *CLEARANCE, *MODEL CHANGE (contact14.inp)

**O que é o exemplo**
- Dois cubos C3D20 sobrepostos, dois passos estáticos com NLGEOM; bases engastadas (Nfix, Nfix2).
- Contato surface to surface com `*CLEARANCE VALUE=−0.1`; o par de contato é removido no passo 1 e reativado no passo 2 por `*MODEL CHANGE`.

**Por que faz parte do projeto**
- Carta(s) validada(s): *CLEARANCE, *MODEL CHANGE. `*CLEARANCE` e `*MODEL CHANGE`: folga inicial e ativação de contato entre passos.
- Fase do plano Fenics-EDSS: Fase 9 (contact).
- Comparação: deslocamentos do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0059_BCs.png)

Resultado final do CCX: ![Resultado CCX](0059_RESULTADO_CCX.png)
