# 0027 – *ELEMENT (beam20p.inp)

**O que é o exemplo**
- Viga em balanço com 32 elementos C3D20 (integração completa), análise estática linear.
- Base engastada (CN7); cargas de 1 em y nos nós do conjunto LAST, na ponta.

**Por que faz parte do projeto**
- Carta(s) validada(s): *ELEMENT. `*ELEMENT` com tipo C3D20, variante de integração completa do hexaedro quadrático.
- Fase do plano Fenics-EDSS: Fase 3 (sólidos 3D).
- Comparação: deslocamentos e tensões do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0027_BCs.png)

Resultado final do CCX: ![Resultado CCX](0027_RESULTADO_CCX.png)
