# 0007 – BEAM_THERMAL (beam_thermal.inp)

**O que é o exemplo**
- Mesma viga de 2 elementos C3D8, transferência de calor em regime permanente (`*HEAT TRANSFER, STEADY STATE`).
- Condutividade: ELSET Esquerda (aço) 50; ELSET Direita (alumínio) 200.
- Temperaturas prescritas pelo grau 11: `*NSET` Quente (nós 1, 4, 7 e 10) a 100 e `*NSET` Frio (nós 3, 6, 9 e 12) a 0.
- Saída `*NODE FILE` NT.

**Por que faz parte do projeto**
- Exemplo-base da v1.0 para análise térmica: `*CONDUCTIVITY`, `*HEAT TRANSFER, STEADY STATE` e temperatura prescrita.
- Fase do plano Fenics-EDSS: exemplos-base da v1.0 (estática linear, térmica e hyperelastic com C3D4/C3D8/C3D10 e as 19 cartas).
- Comparação: não há `.dat.ref` nesta pasta; a referência é a rodada do CCX 2.23 feita aqui.

**Unidades:** o deck não indica o sistema de unidades; o `exemplo-fenics_2Gb.yaml` da pasta usa mm–N–MPa–t–s.

Os arquivos `exemplo-fenics_2Gb.yaml` e `exemplo-calculix_2Gb.yaml` são configurações genéricas de solver do FemEDSS, iguais em todas as pastas 0001–0010.

![BCs](0007_BCs.png)

Resultado final do CCX: ![Resultado CCX](0007_RESULTADO_CCX.png)

Resultado do Fenics-EDSS: não há arquivo de resultado do Fenics-EDSS para este exemplo no repositório, então não foi gerada a imagem correspondente.
