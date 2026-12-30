# 0055 – *RATE DEPENDENT (beam8pjc.inp)

**O que é o exemplo**
- Viga em balanço com 256 elementos C3D8, dinâmica explícita.
- Base engastada (FIX); pressão `*DLOAD` P4 = −500 em várias faces; plasticidade Johnson-Cook com `*RATE DEPENDENT`.

**Por que faz parte do projeto**
- Carta(s) validada(s): *RATE DEPENDENT. `*RATE DEPENDENT`: plasticidade dependente da taxa de deformação.
- Fase do plano Fenics-EDSS: Fase 8 (não linearidade e plasticidade).
- Comparação: campos do `.frd.ref` (o `.dat.ref` está vazio). Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0055_BCs.png)

Resultado final do CCX: ![Resultado CCX](0055_RESULTADO_CCX.png)
