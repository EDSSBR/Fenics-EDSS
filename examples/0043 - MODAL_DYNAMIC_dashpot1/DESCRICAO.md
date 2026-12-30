# 0043 – *MODAL DYNAMIC, *DASHPOT (dashpot1.inp)

**O que é o exemplo**
- Sistema massa-mola-amortecedor: SPRINGA (rigidez 10), DASHPOTA (1e-5) e um cubo C3D8 como massa.
- Nós 1 e 2 apoiados; massa amarrada ao nó 2 por `*EQUATION`; passo modal (`*FREQUENCY`, 1 modo) seguido de `*MODAL DYNAMIC` com cargas de 1 em x.

**Por que faz parte do projeto**
- Carta(s) validada(s): *MODAL DYNAMIC, *DASHPOT. `*MODAL DYNAMIC` e `*DASHPOT`: dinâmica modal com amortecedor.
- Fase do plano Fenics-EDSS: Fase 7 (dinâmica).
- Comparação: frequência do modo e deslocamentos ao longo do tempo no `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0043_BCs.png)

Resultado final do CCX: ![Resultado CCX](0043_RESULTADO_CCX.png)
