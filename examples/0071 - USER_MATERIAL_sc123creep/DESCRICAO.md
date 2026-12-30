# 0071 – *USER MATERIAL, *DEPVAR (sc123creep.inp)

**O que é o exemplo**
- Um único elemento C3D20, estática com NLGEOM.
- Apoios em uz (Nfixz) e nos nós 2 e 10; deslocamento prescrito de 0,012 em z na face END; `*USER MATERIAL` com 7 constantes e `*DEPVAR` = 24 variáveis de estado.

**Por que faz parte do projeto**
- Carta(s) validada(s): *USER MATERIAL, *DEPVAR. `*USER MATERIAL` e `*DEPVAR`: material de usuário (depende de rotina externa; pela D1, deve ser recusado com erro explícito se não houver suporte).
- Fase do plano Fenics-EDSS: Fase 11 (cobertura estrutural restante).
- Comparação: deslocamentos e tensões do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0071_BCs.png)

Resultado final do CCX: ![Resultado CCX](0071_RESULTADO_CCX.png)
