# 0011 – *DENSITY (achtelg.inp)

**O que é o exemplo**
- Cubo unitário com 8 elementos C3D20R, análise estática linear.
- Os nós 1, 2 e 4 recebem apoios que impedem movimento de corpo rígido; a carga é a gravidade `*DLOAD GRAV` (10000, direção −z).
- O material traz `*DENSITY` = 7,8e-9 t/mm³ (aço).

**Por que faz parte do projeto**
- Carta(s) validada(s): *DENSITY. `*DENSITY`: o Fenics-EDSS precisa ler a densidade do deck e aplicá-la à carga de gravidade (D7).
- Fase do plano Fenics-EDSS: Fase 0 (validador estrito + *DENSITY).
- Comparação: deslocamentos e tensões do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0011_BCs.png)

Resultado final do CCX: ![Resultado CCX](0011_RESULTADO_CCX.png)
