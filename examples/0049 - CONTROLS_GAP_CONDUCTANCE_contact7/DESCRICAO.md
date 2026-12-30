# 0049 – *CONTROLS, *GAP CONDUCTANCE (contact7.inp)

**O que é o exemplo**
- Dois cubos C3D8I sobrepostos, transferência de calor transiente com contato térmico.
- Bases apoiadas (Nfix1, Nfix2); temperaturas prescritas 0 e 1000; contato node to surface com `*GAP CONDUCTANCE` = 1; `*CONTROLS` ajusta a incrementação de tempo.

**Por que faz parte do projeto**
- Carta(s) validada(s): *CONTROLS, *GAP CONDUCTANCE. `*CONTROLS` e `*GAP CONDUCTANCE`: controle de convergência e condução através do contato.
- Fase do plano Fenics-EDSS: Fase 8 (não linearidade e plasticidade); Fase 9 (contact).
- Comparação: temperaturas ao longo do tempo no `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0049_BCs.png)

Resultado final do CCX: ![Resultado CCX](0049_RESULTADO_CCX.png)
