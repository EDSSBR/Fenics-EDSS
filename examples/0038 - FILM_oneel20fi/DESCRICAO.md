# 0038 – *FILM (oneel20fi.inp)

**O que é o exemplo**
- Um único cubo C3D20R em transferência de calor em regime permanente.
- Temperatura inicial 0; conjunto FIX com temperatura 0; convecção `*FILM 1, F1` com temperatura ambiente −12 e coeficiente 10.

**Por que faz parte do projeto**
- Carta(s) validada(s): *FILM. `*FILM`: troca de calor por convecção em face.
- Fase do plano Fenics-EDSS: Fase 6 (térmica).
- Comparação: temperaturas e fluxo de calor do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0038_BCs.png)

Resultado final do CCX: ![Resultado CCX](0038_RESULTADO_CCX.png)
