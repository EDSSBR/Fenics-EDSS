# 0021 – *MASS (mass3.inp)

**O que é o exemplo**
- Segmento de disco axissimétrico com 2 elementos CAX8R e 1 elemento MASS (1e-8).
- Apoio em uy no nó 1; carga centrífuga `*DLOAD CENTRIF` (1e10) em torno do eixo y, aplicada ao elemento de massa.

**Por que faz parte do projeto**
- Carta(s) validada(s): *MASS. `*MASS`: massa concentrada em elemento MASS, aqui combinada com elementos axissimétricos.
- Fase do plano Fenics-EDSS: Fase 2 (restrições lineares).
- Comparação: deslocamentos e tensões do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0021_BCs.png)

Resultado final do CCX: ![Resultado CCX](0021_RESULTADO_CCX.png)
