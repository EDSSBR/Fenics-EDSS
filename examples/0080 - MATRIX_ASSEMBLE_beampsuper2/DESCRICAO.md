# 0080 – *MATRIX ASSEMBLE (beampsuper2.inp)

**O que é o exemplo**
- Viga em balanço representada como superelemento: o deck tem 261 nós e nenhum `*ELEMENT`; a rigidez vem de `*MATRIX ASSEMBLE` com `beampsuper2.stiff`.
- Base engastada (FIX); carga de 1 em y no conjunto LOAD; estática linear.

**Por que faz parte do projeto**
- Carta(s) validada(s): *MATRIX ASSEMBLE. `*MATRIX ASSEMBLE`: montagem a partir de matriz de rigidez externa.
- Fase do plano Fenics-EDSS: Fase 11 (cobertura estrutural restante).
- Comparação: deslocamentos do conjunto LOAD no `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

**Observação:** A imagem mostra a nuvem de nós, porque não há elementos no deck; as coordenadas coincidem com a malha do 0027.

![BCs](0080_BCs.png)

Resultado final do CCX: ![Resultado CCX](0080_RESULTADO_CCX.png)
