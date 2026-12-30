# 0001 – BEAM_2ELEM (beam_2elem.inp)

**O que é o exemplo**
- Viga em balanço com 2 elementos C3D8 (12 nós), comprimento 1, seção 0,2 × 0,2, análise estática linear.
- Material único: aço, `*ELASTIC` 210000 e 0,3.
- A face x = 0 é engastada pelos nós 1, 4, 7 e 10, com `*BOUNDARY` nó a nó (graus 1 a 3).
- Carga `*CLOAD` de −50 na direção z nos nós 9 e 12 da extremidade livre. Saída `*NODE FILE` U.

**Por que faz parte do projeto**
- Exemplo-base da v1.0: leitura de `*NODE`, `*ELEMENT` C3D8, `*MATERIAL`, `*ELASTIC`, `*SOLID SECTION`, `*BOUNDARY`, `*STEP`, `*STATIC`, `*CLOAD`, `*NODE FILE` e `*END STEP`.
- Fase do plano Fenics-EDSS: exemplos-base da v1.0 (estática linear, térmica e hyperelastic com C3D4/C3D8/C3D10 e as 19 cartas).
- Comparação: não há `.dat.ref` nesta pasta; a referência é a rodada do CCX 2.23 feita aqui.

**Unidades:** o deck não indica o sistema de unidades; o `exemplo-fenics_2Gb.yaml` da pasta usa mm–N–MPa–t–s.

Os arquivos `exemplo-fenics_2Gb.yaml` e `exemplo-calculix_2Gb.yaml` são configurações genéricas de solver do FemEDSS, iguais em todas as pastas 0001–0010.

![BCs](0001_BCs.png)

Resultado final do CCX: ![Resultado CCX](0001_RESULTADO_CCX.png)

Resultado do Fenics-EDSS: não há arquivo de resultado do Fenics-EDSS para este exemplo no repositório, então não foi gerada a imagem correspondente.
