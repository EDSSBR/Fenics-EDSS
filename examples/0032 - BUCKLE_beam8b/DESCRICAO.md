# 0032 – *BUCKLE (beam8b.inp)

**O que é o exemplo**
- Viga engastada com 256 elementos C3D8, análise de buckling linear com 10 modos.
- Base engastada (FIX); compressão `*CLOAD` de −0,84 em z nos nós da ponta (LAST).

**Por que faz parte do projeto**
- Carta(s) validada(s): *BUCKLE. `*BUCKLE`: fatores de carga crítica e modos de flambagem.
- Fase do plano Fenics-EDSS: Fase 5 (modal e buckling).
- Comparação: fatores de buckling do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0032_BCs.png)

Resultado final do CCX: ![Resultado CCX](0032_RESULTADO_CCX.png)
