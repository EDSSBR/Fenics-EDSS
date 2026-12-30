# 0072 – *DAMAGE INITIATION (damage2.inp)

**O que é o exemplo**
- Viga em balanço com 32 elementos C3D20R, estática com NLGEOM.
- Apoios na base (FIX em uz, nós 1 e 2); deslocamento prescrito de 1 em z na ponta (NEND); temperatura inicial 293 e campo linear de temperatura; plasticidade e `*DAMAGE INITIATION, CRITERION=RICE TRACEY`.

**Por que faz parte do projeto**
- Carta(s) validada(s): *DAMAGE INITIATION. `*DAMAGE INITIATION`: início de dano dúctil.
- Fase do plano Fenics-EDSS: Fase 11 (cobertura estrutural restante).
- Comparação: indicador de dano dúctil do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0072_BCs.png)

Resultado final do CCX: ![Resultado CCX](0072_RESULTADO_CCX.png)
