# 0082 – *EL FILE (patch_c3d8i.inp)

**O que é o exemplo**
- Cubo com 7 elementos C3D8I (patch test), estática linear.
- Deslocamentos prescritos em todos os nós de contorno, de 0 a 0,002; `*EL FILE` grava tensões e deformações.

**Por que faz parte do projeto**
- Carta(s) validada(s): *EL FILE. `*EL FILE`: saída de resultados de elemento no .frd.
- Fase do plano Fenics-EDSS: Fase 11 (cobertura estrutural restante).
- Comparação: tensões e deformações do `.frd.ref` (o `.dat.ref` está vazio). Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0082_BCs.png)

Resultado final do CCX: ![Resultado CCX](0082_RESULTADO_CCX.png)
