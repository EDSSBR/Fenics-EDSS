# 0048 – *PLASTIC (anipla2.inp)

**O que é o exemplo**
- Um único elemento C3D20 tracionado, estática.
- Apoios em uz (Nfixz) e nos nós 2 e 10; material elástico ortotrópico com `*PLASTIC` (escoamento de 100 a 1100); tração `*DLOAD` P2 = −120 na face, pela amplitude A1.

**Por que faz parte do projeto**
- Carta(s) validada(s): *PLASTIC. `*PLASTIC`: plasticidade com encruamento isotrópico.
- Fase do plano Fenics-EDSS: Fase 8 (não linearidade e plasticidade).
- Comparação: campos do `.frd.ref` (o `.dat.ref` está vazio). Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0048_BCs.png)

Resultado final do CCX: ![Resultado CCX](0048_RESULTADO_CCX.png)
