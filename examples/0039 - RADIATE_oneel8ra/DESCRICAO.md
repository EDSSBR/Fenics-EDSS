# 0039 – *RADIATE, *PHYSICAL CONSTANTS (oneel8ra.inp)

**O que é o exemplo**
- Um único cubo C3D8 em transferência de calor em regime permanente.
- Temperatura inicial 0; conjunto FIX com temperatura 0; radiação `*RADIATE 1, R1` para ambiente −12 com emissividade 1; `*PHYSICAL CONSTANTS` define zero absoluto e constante de Stefan-Boltzmann.

**Por que faz parte do projeto**
- Carta(s) validada(s): *RADIATE, *PHYSICAL CONSTANTS. `*RADIATE` e `*PHYSICAL CONSTANTS`: radiação térmica.
- Fase do plano Fenics-EDSS: Fase 6 (térmica).
- Comparação: temperaturas e fluxo de calor do `.dat.ref` do CCX 2.23. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0039_BCs.png)

Resultado final do CCX: ![Resultado CCX](0039_RESULTADO_CCX.png)
