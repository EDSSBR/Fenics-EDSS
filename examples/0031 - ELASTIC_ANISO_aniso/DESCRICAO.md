# 0031 – *ELASTIC (aniso.inp)

**O que é o exemplo**
- Viga em balanço com 32 elementos C3D20R, análise estática linear, base engastada (CN7).
- Material totalmente anisotrópico (`*ELASTIC TYPE=ANISOTROPIC`, 21 constantes); cargas de 1 em z na ponta (LAST).

**Por que faz parte do projeto**
- Carta(s) validada(s): *ELASTIC. `*ELASTIC` anisotrópico.
- Fase do plano Fenics-EDSS: Fase 4 (materiais e sistemas de coordenadas).
- Comparação: deslocamentos e tensões do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0031_BCs.png)

Resultado final do CCX: ![Resultado CCX](0031_RESULTADO_CCX.png)
