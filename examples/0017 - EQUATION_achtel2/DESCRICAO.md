# 0017 – *EQUATION (achtel2.inp)

**O que é o exemplo**
- Cubo com 8 elementos C3D20R, análise estática linear, apoios nos nós 1, 2 e 4.
- Três `*EQUATION` de 2 termos igualam os deslocamentos ux, uy e uz dos nós 178 e 78; cargas de 1 em z nos nós 5 a 8.

**Por que faz parte do projeto**
- Carta(s) validada(s): *EQUATION. `*EQUATION`: restrições lineares entre graus de liberdade.
- Fase do plano Fenics-EDSS: Fase 2 (restrições lineares).
- Comparação: deslocamentos e tensões do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0017_BCs.png)

Resultado final do CCX: ![Resultado CCX](0017_RESULTADO_CCX.png)
