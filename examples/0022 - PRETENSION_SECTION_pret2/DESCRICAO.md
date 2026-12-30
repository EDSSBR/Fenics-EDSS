# 0022 – *PRE-TENSION SECTION (pret2.inp)

**O que é o exemplo**
- Dois elementos axissimétricos CAX8, análise estática linear.
- Apoios em ux e uy em vários nós; `*PRE-TENSION SECTION` na superfície S1 com nó de pré-tensão 14, que recebe deslocamento prescrito de 0,01.

**Por que faz parte do projeto**
- Carta(s) validada(s): *PRE-TENSION SECTION. `*PRE-TENSION SECTION`: seção de pré-tensão (parafusos).
- Fase do plano Fenics-EDSS: Fase 2 (restrições lineares).
- Comparação: deslocamentos e tensões do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0022_BCs.png)

Resultado final do CCX: ![Resultado CCX](0022_RESULTADO_CCX.png)
