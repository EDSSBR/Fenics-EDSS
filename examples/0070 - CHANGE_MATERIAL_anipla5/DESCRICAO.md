# 0070 – *CHANGE MATERIAL, *CHANGE PLASTIC (anipla5.inp)

**O que é o exemplo**
- Um único elemento C3D20 tracionado; passo estático seguido de passo `*VISCO`.
- Apoios em uz (Nfixz) e nos nós 2 e 10; tração `*DLOAD` P2 = −120 pela amplitude A1; no passo 2, `*CHANGE MATERIAL` e `*CHANGE PLASTIC` trocam o material.

**Por que faz parte do projeto**
- Carta(s) validada(s): *CHANGE MATERIAL, *CHANGE PLASTIC. `*CHANGE MATERIAL` e `*CHANGE PLASTIC`: troca de material entre passos.
- Fase do plano Fenics-EDSS: Fase 11 (cobertura estrutural restante).
- Comparação: campos do `.frd.ref` (o `.dat.ref` está vazio). Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0070_BCs.png)

Resultado final do CCX: ![Resultado CCX](0070_RESULTADO_CCX.png)
