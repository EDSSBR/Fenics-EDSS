# 0068 – *MEMBRANE SECTION (membrane2.inp)

**O que é o exemplo**
- Membrana com 4 elementos M3D3, espessura 0,01, estática com NLGEOM.
- Nós do conjunto Nfix apoiados; carga de −1e-10 em z no nó 1.

**Por que faz parte do projeto**
- Carta(s) validada(s): *MEMBRANE SECTION. `*MEMBRANE SECTION`: membrana.
- Fase do plano Fenics-EDSS: Fase 10 (cascas e vigas nativas).
- Comparação: campos do `.frd.ref` (o `.dat.ref` está vazio). Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0068_BCs.png)

Resultado final do CCX: ![Resultado CCX](0068_RESULTADO_CCX.png)
