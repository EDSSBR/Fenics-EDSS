# 0067 – *BEAM SECTION (beammix.inp)

**O que é o exemplo**
- Viga biengastada com 2 elementos B32 (5 nós), estática com NLGEOM.
- Nós 1 e 4 engastados (DOFs 1 a 6); carga de 0,0025 em z no nó 2; seções retangular e circular, esta com offset.

**Por que faz parte do projeto**
- Carta(s) validada(s): *BEAM SECTION. `*BEAM SECTION`: seção de viga.
- Fase do plano Fenics-EDSS: Fase 10 (cascas e vigas nativas).
- Comparação: deslocamentos e tensões do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0067_BCs.png)

Resultado final do CCX: ![Resultado CCX](0067_RESULTADO_CCX.png)
