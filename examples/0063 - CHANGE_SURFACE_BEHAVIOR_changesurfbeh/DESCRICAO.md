# 0063 – *CHANGE SURFACE BEHAVIOR, *CONTACT FILE (changesurfbeh.inp)

**O que é o exemplo**
- Dois cubos C3D8 sobrepostos, dois passos estáticos com NLGEOM.
- Base engastada (Nfix); topo com deslocamento prescrito de 0,1 em z; contato surface to surface inicialmente TIED, trocado para LINEAR no passo 2 por `*CHANGE SURFACE BEHAVIOR`; `*CONTACT FILE` grava resultados de contato.

**Por que faz parte do projeto**
- Carta(s) validada(s): *CHANGE SURFACE BEHAVIOR, *CONTACT FILE. `*CHANGE SURFACE BEHAVIOR` e `*CONTACT FILE`.
- Fase do plano Fenics-EDSS: Fase 9 (contact).
- Comparação: campos do `.frd.ref` (o `.dat.ref` está vazio). Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0063_BCs.png)

Resultado final do CCX: ![Resultado CCX](0063_RESULTADO_CCX.png)
