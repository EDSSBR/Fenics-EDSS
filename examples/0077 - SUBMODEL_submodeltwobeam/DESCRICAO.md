# 0077 – *SUBMODEL (submodeltwobeam.inp)

**O que é o exemplo**
- Trecho de viga com 2 elementos C3D20 usado como submodelo, estática.
- Os 40 nós das extremidades (Nd1, Nd2) recebem deslocamentos e temperaturas interpolados do resultado global `twobeam.frd` por `*SUBMODEL`, `*BOUNDARY, SUBMODEL` e `*TEMPERATURE, SUBMODEL`; temperatura inicial 300.

**Por que faz parte do projeto**
- Carta(s) validada(s): *SUBMODEL. `*SUBMODEL`: submodelagem a partir de resultado global.
- Fase do plano Fenics-EDSS: Fase 11 (cobertura estrutural restante).
- Comparação: campos do `.frd.ref` (o `.dat.ref` está vazio); o arquivo de entrada `twobeam.frd` está na pasta. Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

![BCs](0077_BCs.png)

Resultado final do CCX: ![Resultado CCX](0077_RESULTADO_CCX.png)
