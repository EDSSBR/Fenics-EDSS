# 0012 – *DLOAD (achtelc.inp)

**O que é o exemplo**
- Mesmo cubo do 0011 (8 elementos C3D20R), análise estática linear, com os mesmos apoios nos nós 1, 2 e 4.
- A carga é centrífuga: `*DLOAD CENTRIF` com velocidade angular 1 em torno do eixo x, que passa por (0, 0, −10).

**Por que faz parte do projeto**
- Carta(s) validada(s): *DLOAD. `*DLOAD` na variante CENTRIF, que ainda não é tratada pelo solver (hoje só pressão).
- Fase do plano Fenics-EDSS: Fase 1 (estática completa).
- Comparação: deslocamentos e tensões do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. A densidade informada (0,01) não é compatível com t/mm³; o deck parece usar outro sistema de unidades.

![BCs](0012_BCs.png)

Resultado final do CCX: ![Resultado CCX](0012_RESULTADO_CCX.png)
