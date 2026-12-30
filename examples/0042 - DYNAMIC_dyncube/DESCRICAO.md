# 0042 – *DYNAMIC (dyncube.inp)

**O que é o exemplo**
- Um único cubo C3D8 em dinâmica implícita (`*DYNAMIC, DIRECT`, passo 1 até tempo 3).
- Não há apoios: os 8 nós são amarrados entre si por `*EQUATION`, formando um corpo que translada rigidamente; deslocamento e velocidade iniciais zero; carga de 1 em x no nó 1.

**Por que faz parte do projeto**
- Carta(s) validada(s): *DYNAMIC. `*DYNAMIC`: integração direta no tempo.
- Fase do plano Fenics-EDSS: Fase 7 (dinâmica).
- Comparação: deslocamentos, velocidades e energia do `.frd.ref` (o `.dat.ref` está vazio). Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. Densidade 1 não é compatível com t/mm³; o deck usa outro sistema de unidades.

![BCs](0042_BCs.png)

Resultado final do CCX: ![Resultado CCX](0042_RESULTADO_CCX.png)
