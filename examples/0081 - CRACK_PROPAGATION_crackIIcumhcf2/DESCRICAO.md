# 0081 – *CRACK PROPAGATION, *HCF (crackIIcumhcf2.inp)

**O que é o exemplo**
- Corpo de prova com trinca de canto: 2048 elementos C3D20 e 80 cascas S3, 10072 nós.
- Nós Nfix engastados; o passo `*CRACK PROPAGATION` lê o resultado `masterII.frd` e `*HCF` lê `masterhcf.frd`; material de trinca definido por `*USER MATERIAL`.
- Não há cargas aplicadas no próprio deck; o carregamento vem dos arquivos .frd de entrada.

**Por que faz parte do projeto**
- Carta(s) validada(s): *CRACK PROPAGATION, *HCF. `*CRACK PROPAGATION` e `*HCF`: propagação de trinca por fadiga.
- Fase do plano Fenics-EDSS: Fase 11 (cobertura estrutural restante).
- Comparação: fatores de intensidade de tensão do `.frd.ref` (o `.dat.ref` está vazio). Os critérios de tolerância estão no README.md.

**Unidades:** O deck não indica o sistema de unidades; pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.

**Observação:** Os arquivos grandes ficam em `exemplos_grandes/`; esta imagem foi gerada a partir desse INP.

![BCs](0081_BCs.png)

Resultado final do CCX: ![Resultado CCX](0081_RESULTADO_CCX.png)
