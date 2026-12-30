# 0016 – *INCLUDE (opt3.inp)

**O que é o exemplo**
- Viga em balanço C3D20R (32 elementos) cuja malha (`*NODE`, `*ELEMENT`, conjuntos) vem do arquivo incluído `opt3.inc`.
- Apoios nos nós 3, 4, 7 e 8 e carga `*CLOAD` de 10 em y no nó 117; depois vêm passos de sensibilidade e de otimização.

**Por que faz parte do projeto**
- Carta(s) validada(s): *INCLUDE. `*INCLUDE`: leitura de decks divididos em vários arquivos, com a mesma numeração de nós e elementos.
- Fase do plano Fenics-EDSS: Fase 1 (estática completa).
- Comparação: respostas de projeto (tensão de von Mises e massa) do `.dat.ref` e campos do `.frd.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0016_BCs.png)

Resultado final do CCX: ![Resultado CCX](0016_RESULTADO_CCX.png)
