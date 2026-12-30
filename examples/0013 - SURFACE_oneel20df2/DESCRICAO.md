# 0013 – *SURFACE (oneel20df2.inp)

**O que é o exemplo**
- Um único cubo C3D20R em transferência de calor em regime permanente.
- Temperatura inicial 0; o conjunto FIX tem temperatura prescrita 0; a face S1 do elemento 1, definida como superfície nomeada `SUR1`, recebe fluxo `*DFLUX SUR1, S, −100`.

**Por que faz parte do projeto**
- Carta(s) validada(s): *SURFACE. `*SURFACE`: leitura de superfícies nomeadas por face de elemento, usadas depois por `*DSLOAD`, `*DFLUX`, contato e `*TIE`.
- Fase do plano Fenics-EDSS: Fase 1 (estática completa).
- Comparação: temperaturas e fluxo de calor do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0013_BCs.png)

Resultado final do CCX: ![Resultado CCX](0013_RESULTADO_CCX.png)
