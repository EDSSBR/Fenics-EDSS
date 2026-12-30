# 0075 – *USER SECTION (freq_test.inp)

**O que é o exemplo**
- Placa plana com 120 elementos triangulares de usuário US3 (77 nós), análise modal com 10 modos.
- Borda Set-1 engastada (DOFs 1 a 6); `*USER SECTION` com 1 constante.

**Por que faz parte do projeto**
- Carta(s) validada(s): *USER SECTION. `*USER SECTION`: seção de elemento de usuário (depende de rotina externa; pela D1, deve ser recusada com erro explícito se não houver suporte).
- Fase do plano Fenics-EDSS: Fase 11 (cobertura estrutural restante).
- Comparação: frequências do `.dat.ref` e modos do `.frd.ref`. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. E = 2,1e11 e densidade 9000 sugerem SI (m–N–kg–s); o deck não está em mm–N–t.

![BCs](0075_BCs.png)

Resultado final do CCX: ![Resultado CCX](0075_RESULTADO_CCX.png)
