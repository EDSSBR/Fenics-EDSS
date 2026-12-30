# 0006 – BEAM_NSET (beam_nset.inp)

**O que é o exemplo**
- Mesma viga e mesmas cargas do 0001 (aço, `*CLOAD` de −50 na direção z nos nós 9 e 12).
- A diferença é o engaste: os nós 1, 4, 7 e 10 são agrupados na `*NSET` Fixos e o `*BOUNDARY` é aplicado ao conjunto.

**Por que faz parte do projeto**
- Exemplo-base da v1.0 para `*BOUNDARY` aplicado a uma `*NSET`; o resultado deve coincidir com o 0001.
- Fase do plano Fenics-EDSS: exemplos-base da v1.0 (estática linear, térmica e hyperelastic com C3D4/C3D8/C3D10 e as 19 cartas).
- Comparação: não há `.dat.ref` nesta pasta; a referência é a rodada do CCX 2.23 feita aqui.

**Unidades:** o deck não indica o sistema de unidades; o `exemplo-fenics_2Gb.yaml` da pasta usa mm–N–MPa–t–s.

Os arquivos `exemplo-fenics_2Gb.yaml` e `exemplo-calculix_2Gb.yaml` são configurações genéricas de solver do FemEDSS, iguais em todas as pastas 0001–0010.

![BCs](0006_BCs.png)

Resultado final do CCX: ![Resultado CCX](0006_RESULTADO_CCX.png)

Resultado do Fenics-EDSS: não há arquivo de resultado do Fenics-EDSS para este exemplo no repositório, então não foi gerada a imagem correspondente.
