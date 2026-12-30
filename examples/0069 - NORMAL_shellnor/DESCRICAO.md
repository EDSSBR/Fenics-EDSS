# 0069 – *NORMAL (shellnor.inp)

**O que é o exemplo**
- Cobertura em casca com 2 elementos S8R, espessura 0,05, estática com NLGEOM.
- Borda engastada (FIX); carga de −0,1 em y no nó 8; `*NORMAL` define normais nodais.

**Por que faz parte do projeto**
- Carta(s) validada(s): *NORMAL. `*NORMAL`: normais nodais de casca.
- Fase do plano Fenics-EDSS: Fase 10 (cascas e vigas nativas).
- Comparação: deslocamentos e tensões do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0069_BCs.png)

Resultado final do CCX: ![Resultado CCX](0069_RESULTADO_CCX.png)
