# 0062 – *CHANGE FRICTION (friction2.inp)

**O que é o exemplo**
- Dois blocos C3D8 em contato com atrito, quatro passos estáticos.
- Pressão 100 no passo 1 pela amplitude A1; deslizamento imposto de +1 e −1 em y; no passo 4, `*CHANGE FRICTION` reduz o coeficiente de 0,2 para 0,1.

**Por que faz parte do projeto**
- Carta(s) validada(s): *CHANGE FRICTION. `*CHANGE FRICTION`: mudança do atrito entre passos.
- Fase do plano Fenics-EDSS: Fase 9 (contact).
- Comparação: deslocamentos relativos e tensões de contato do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0062_BCs.png)

Resultado final do CCX: ![Resultado CCX](0062_RESULTADO_CCX.png)
