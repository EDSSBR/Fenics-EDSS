# 0047 – *COMPLEX FREQUENCY (rotor.inp)

**O que é o exemplo**
- Rotor: disco fino montado em eixo longo, setor modelado com 368 elementos C3D20R; nós Nfix apoiados.
- Passo estático com NLGEOM e carga centrífuga; passo de perturbação modal com 10 modos; `*COMPLEX FREQUENCY, CORIOLIS` com 10 modos.

**Por que faz parte do projeto**
- Carta(s) validada(s): *COMPLEX FREQUENCY. `*COMPLEX FREQUENCY`: frequências complexas com efeito de Coriolis.
- Fase do plano Fenics-EDSS: Fase 7 (dinâmica).
- Comparação: frequências do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0047_BCs.png)

Resultado final do CCX: ![Resultado CCX](0047_RESULTADO_CCX.png)
