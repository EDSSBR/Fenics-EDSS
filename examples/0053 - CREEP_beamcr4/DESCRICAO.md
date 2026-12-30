# 0053 – *CREEP, *VISCO (beamcr4.inp)

**O que é o exemplo**
- Um único elemento C3D20, passo `*VISCO` com NLGEOM.
- Apoios em uz (Nfixz) e nos nós 2 e 10; material ortotrópico com `*CREEP, LAW=USER`; temperatura inicial 273; tração `*DLOAD` P2 = −20 pela amplitude A1.

**Por que faz parte do projeto**
- Carta(s) validada(s): *CREEP, *VISCO. `*CREEP` e `*VISCO`: fluência.
- Fase do plano Fenics-EDSS: Fase 8 (não linearidade e plasticidade).
- Comparação: campos do `.frd.ref` (o `.dat.ref` está vazio). Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0053_BCs.png)

Resultado final do CCX: ![Resultado CCX](0053_RESULTADO_CCX.png)
