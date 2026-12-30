# 0019 – *RIGID BODY (beamrb.inp)

**O que é o exemplo**
- Viga em balanço com 32 elementos C3D20R, estática com NLGEOM; base engastada (CN7).
- `*RIGID BODY` torna rígidos os nós da ponta (Ntip), com nó de referência 263 e nó de rotação 262, que recebe rotação prescrita de 0,1745 rad em rz.

**Por que faz parte do projeto**
- Carta(s) validada(s): *RIGID BODY. `*RIGID BODY`: corpo rígido com rotação prescrita.
- Fase do plano Fenics-EDSS: Fase 2 (restrições lineares).
- Comparação: deslocamentos, reações e tensões do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0019_BCs.png)

Resultado final do CCX: ![Resultado CCX](0019_RESULTADO_CCX.png)
