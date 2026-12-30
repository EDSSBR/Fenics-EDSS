# 0008 – SIMPLE_BEAM (simple_beam.inp)

**O que é o exemplo**
- Viga em balanço com 3 elementos C3D8 (16 nós), comprimento 1, seção 0,2 × 0,2, análise estática linear.
- Material único: aço, `*ELASTIC` 210000 e 0,3.
- Face x = 0 engastada pelos nós 1, 5, 9 e 13.
- Carga `*CLOAD` de −30 na direção z nos nós 4, 8, 12 e 16 da extremidade livre.

**Por que faz parte do projeto**
- Exemplo-base da v1.0: variante com 3 elementos, para conferir a montagem com mais de dois C3D8.
- Fase do plano Fenics-EDSS: exemplos-base da v1.0 (estática linear, térmica e hyperelastic com C3D4/C3D8/C3D10 e as 19 cartas).
- Comparação: não há `.dat.ref` nesta pasta; a referência é a rodada do CCX 2.23 feita aqui.

**Unidades:** o deck não indica o sistema de unidades; o `exemplo-fenics_2Gb.yaml` da pasta usa mm–N–MPa–t–s.

Os arquivos `exemplo-fenics_2Gb.yaml` e `exemplo-calculix_2Gb.yaml` são configurações genéricas de solver do FemEDSS, iguais em todas as pastas 0001–0010.

![BCs](0008_BCs.png)

Resultado final do CCX: ![Resultado CCX](0008_RESULTADO_CCX.png)

Resultado do Fenics-EDSS: não há arquivo de resultado do Fenics-EDSS para este exemplo no repositório, então não foi gerada a imagem correspondente.
