# 0028 – *ORIENTATION (c3d6.inp)

**O que é o exemplo**
- Pequena viga com 6 prismas C3D6, análise estática linear.
- Apoios nos nós 1, 2, 9 e 10; cargas de 6,25 em x nos nós 5, 6, 13 e 14.
- `*ORIENTATION` retangular S0 é associada à seção sólida; há também uma carta `*MEMBRANE`.

**Por que faz parte do projeto**
- Carta(s) validada(s): *ORIENTATION. `*ORIENTATION`: sistema de coordenadas do material associado à seção.
- Fase do plano Fenics-EDSS: Fase 4 (materiais e sistemas de coordenadas).
- Comparação: deslocamentos, reações e tensões no sistema global do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. E = 29 000 000 sugere psi e a densidade 0,00073315 sugere outra unidade de massa; o deck não está em mm–N–t.

![BCs](0028_BCs.png)

Resultado final do CCX: ![Resultado CCX](0028_RESULTADO_CCX.png)
