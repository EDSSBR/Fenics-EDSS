# 0085 – *RESTART (beamwrite.inp)

**O que é o exemplo**
- Viga em balanço com 32 elementos C3D20R, dois passos estáticos com NLGEOM, base engastada (FIX).
- Pressão `*DLOAD` P2 = −100 em faces da ponta, pela amplitude A1; `*RESTART, WRITE` grava o arquivo de reinício.

**Por que faz parte do projeto**
- Carta(s) validada(s): *RESTART. `*RESTART`: gravação de reinício.
- Fase do plano Fenics-EDSS: Fase 11 (cobertura estrutural restante).
- Comparação: deslocamentos e tensões do segundo passo no `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0085_BCs.png)

Resultado final do CCX: ![Resultado CCX](0085_RESULTADO_CCX.png)
