# 0034 – *INITIAL CONDITIONS, *INITIAL STRAIN INCREASE (inistrain2.inp)

**O que é o exemplo**
- Um único cubo C3D20R, dois passos estáticos; os nós do conjunto FIX são engastados.
- `*INITIAL CONDITIONS TYPE=PLASTIC STRAIN` define deformação plástica inicial (zero); no passo 2, `*INITIAL STRAIN INCREASE` impõe um incremento de deformação no elemento 1.

**Por que faz parte do projeto**
- Carta(s) validada(s): *INITIAL CONDITIONS, *INITIAL STRAIN INCREASE. `*INITIAL CONDITIONS` e `*INITIAL STRAIN INCREASE`.
- Fase do plano Fenics-EDSS: Fase 6 (térmica); Fase 11 (cobertura estrutural restante).
- Comparação: tensões do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0034_BCs.png)

Resultado final do CCX: ![Resultado CCX](0034_RESULTADO_CCX.png)
