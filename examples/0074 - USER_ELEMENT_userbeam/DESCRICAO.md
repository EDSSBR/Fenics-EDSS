# 0074 – *USER ELEMENT (userbeam.inp)

**O que é o exemplo**
- Viga em balanço com um único elemento de usuário U1 (2 nós), estática.
- Nó 1 engastado (DOFs 1 a 6); carga de 1 em y no nó 2; seção geral de viga.

**Por que faz parte do projeto**
- Carta(s) validada(s): *USER ELEMENT. `*USER ELEMENT`: elemento definido pelo usuário (depende de rotina externa; pela D1, deve ser recusado com erro explícito se não houver suporte).
- Fase do plano Fenics-EDSS: Fase 11 (cobertura estrutural restante).
- Comparação: deslocamentos e tensões do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. E = 1e7 sugere psi; o deck não está em mm–N–t.

![BCs](0074_BCs.png)

Resultado final do CCX: ![Resultado CCX](0074_RESULTADO_CCX.png)
