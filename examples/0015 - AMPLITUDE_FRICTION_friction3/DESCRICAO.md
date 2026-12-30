# 0015 – *AMPLITUDE, *FRICTION (friction3.inp)

**O que é o exemplo**
- Dois blocos C3D8 sobrepostos, contato com atrito (coeficiente 0,2), três passos estáticos com NLGEOM.
- No passo 1 a pressão `*DLOAD` P5 = 100 na face do bloco superior segue a amplitude `A1`; nos passos 2 e 3 o bloco superior é deslocado +1 e −1 em y para provocar deslizamento.

**Por que faz parte do projeto**
- Carta(s) validada(s): *AMPLITUDE, *FRICTION. `*AMPLITUDE` (carga variável no tempo) e `*FRICTION` (contato com atrito, matriz assimétrica).
- Fase do plano Fenics-EDSS: Fase 1 (estática completa); Fase 9 (contact).
- Comparação: deslocamentos relativos e tensões de contato do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0015_BCs.png)

Resultado final do CCX: ![Resultado CCX](0015_RESULTADO_CCX.png)
