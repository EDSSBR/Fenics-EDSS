# 0078 – *GREEN (green1.inp)

**O que é o exemplo**
- Viga em balanço com 32 elementos C3D20R, base engastada (FIX).
- Passo `*GREEN` com carga de 1 em y no conjunto LOAD e OMEGA0 = 1e-5.

**Por que faz parte do projeto**
- Carta(s) validada(s): *GREEN. `*GREEN`: funções de Green.
- Fase do plano Fenics-EDSS: Fase 11 (cobertura estrutural restante).
- Comparação: campos do `.frd.ref` (o `.dat.ref` está vazio). Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0078_BCs.png)

Resultado final do CCX: ![Resultado CCX](0078_RESULTADO_CCX.png)
