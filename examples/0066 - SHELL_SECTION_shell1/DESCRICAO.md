# 0066 – *SHELL SECTION, *NODAL THICKNESS (shell1.inp)

**O que é o exemplo**
- Casca em balanço com 4 elementos S8R e espessura nodal 0,01, estática com NLGEOM.
- Borda engastada (Nfixx) e nó 4 com uy = 0; pressão −0,1, carga de 1 em x no nó 15 e gradiente de temperatura (`*TEMPERATURE` 373 na superfície média e 1000 na outra face).

**Por que faz parte do projeto**
- Carta(s) validada(s): *SHELL SECTION, *NODAL THICKNESS. `*SHELL SECTION` e `*NODAL THICKNESS`: casca com espessura definida por nó.
- Fase do plano Fenics-EDSS: Fase 10 (cascas e vigas nativas).
- Comparação: deslocamentos, temperaturas e reações do `.dat.ref` e campos do `.frd.ref`. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0066_BCs.png)

Resultado final do CCX: ![Resultado CCX](0066_RESULTADO_CCX.png)
