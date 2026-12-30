# 0060 – *CONTACT DAMPING (contdamp3.inp)

**O que é o exemplo**
- Sistema massa-mola (SPRINGA e cubo C3D8) com um segundo cubo C3D8 de contato, dinâmica implícita direta.
- Nós apoiados; massa amarrada ao nó 2 por `*EQUATION`; contato node to surface com `*CONTACT DAMPING` (5e-5); cargas de 1 em x.

**Por que faz parte do projeto**
- Carta(s) validada(s): *CONTACT DAMPING. `*CONTACT DAMPING`: amortecimento de contato.
- Fase do plano Fenics-EDSS: Fase 9 (contact).
- Comparação: deslocamentos e velocidades ao longo do tempo no `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0060_BCs.png)

Resultado final do CCX: ![Resultado CCX](0060_RESULTADO_CCX.png)
