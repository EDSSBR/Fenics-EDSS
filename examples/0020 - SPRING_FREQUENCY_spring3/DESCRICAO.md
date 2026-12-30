# 0020 – *SPRING, *FREQUENCY (spring3.inp)

**O que é o exemplo**
- Sistema massa-mola: um elemento SPRINGA (rigidez 10) ligado a um cubo C3D8 que faz o papel de massa.
- Nós 1 e 2 apoiados; os nós da massa são amarrados ao nó 2 por `*EQUATION`; cargas de 1 em x nos nós 4, 5, 8 e 9.
- Passo 1 estático; passo 2 `*FREQUENCY` com 1 modo.

**Por que faz parte do projeto**
- Carta(s) validada(s): *SPRING, *FREQUENCY. `*SPRING` (elemento de mola) e `*FREQUENCY` (análise modal).
- Fase do plano Fenics-EDSS: Fase 2 (restrições lineares); Fase 5 (modal e buckling).
- Comparação: deslocamentos do passo estático e frequência do modo no `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0020_BCs.png)

Resultado final do CCX: ![Resultado CCX](0020_RESULTADO_CCX.png)
