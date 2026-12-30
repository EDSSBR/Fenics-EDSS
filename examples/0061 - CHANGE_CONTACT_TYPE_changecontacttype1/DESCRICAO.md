# 0061 – *CHANGE CONTACT TYPE (changecontacttype1.inp)

**O que é o exemplo**
- Dois cubos C3D8 sobrepostos, com atrito 0,2.
- Base engastada (Nfix) e apoios em ux, uy (Nfixxy); cargas de −1 em z no topo; passo 1 estático com contato surface to surface; passo 2 dinâmico explícito com `*CHANGE CONTACT TYPE` para node to surface e cargas de −2.

**Por que faz parte do projeto**
- Carta(s) validada(s): *CHANGE CONTACT TYPE. `*CHANGE CONTACT TYPE`: mudança do tipo de contato entre passos.
- Fase do plano Fenics-EDSS: Fase 9 (contact).
- Comparação: campos do `.frd.ref` (o `.dat.ref` está vazio). Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0061_BCs.png)

Resultado final do CCX: ![Resultado CCX](0061_RESULTADO_CCX.png)
