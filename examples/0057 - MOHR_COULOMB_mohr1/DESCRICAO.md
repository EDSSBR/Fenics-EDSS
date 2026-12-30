# 0057 – *MOHR COULOMB, *MOHR COULOMB HARDENING (mohr1.inp)

**O que é o exemplo**
- Um único cubo C3D8, estática, carregado por deslocamento.
- Face inferior (DOWN) engastada; face superior (UP) com uz = 0 e deslocamento prescrito de 0,01 em x; material Mohr-Coulomb (ângulo 20°) com `*MOHR COULOMB HARDENING`.

**Por que faz parte do projeto**
- Carta(s) validada(s): *MOHR COULOMB, *MOHR COULOMB HARDENING. `*MOHR COULOMB` e `*MOHR COULOMB HARDENING`.
- Fase do plano Fenics-EDSS: Fase 8 (não linearidade e plasticidade).
- Comparação: campos do `.frd.ref` (o `.dat.ref` está vazio). Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0057_BCs.png)

Resultado final do CCX: ![Resultado CCX](0057_RESULTADO_CCX.png)
