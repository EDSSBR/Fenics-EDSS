# 0009 – BEAM_SIMPLE_SUPPORTED (beam_simple_supported.inp)

**O que é o exemplo**
- Viga de aço biapoiada, L = 1000 mm, largura b = 50 mm e altura h = 100 mm, análise estática linear.
- Malha de 320 elementos C3D8 e 615 nós (40 × 2 × 4 elementos; 4 elementos na altura).
- Pressão uniforme de 1 MPa na face superior, por `*SURFACE` + `*DSLOAD`, equivalente a q = 50 N/mm.
- Apoios em linha nas arestas inferiores das extremidades: uy = uz = 0 nas duas arestas inferiores (x = 0 e x = L), o que impede a rotação de corpo rígido em torno de z; ux = 0 só no nó Axial (nó 1, em x = 0), permitindo a expansão e a contração axial da viga.
- Material: aço, `*ELASTIC` 210000 e 0,3, `*DENSITY` 7,85e-9.

**Por que faz parte do projeto**
- Exemplo-base da v1.0: usa `*SURFACE` e `*DSLOAD` com sólidos C3D8 e apoios simples por `*NSET`.
- Fase do plano Fenics-EDSS: exemplos-base da v1.0 (estática linear, térmica e hyperelastic com C3D4/C3D8/C3D10 e as 19 cartas).
- Comparação analítica (Euler-Bernoulli + cisalhamento, Timoshenko): flecha no meio do vão δ = 5qL⁴/(384EI) + qL²/(8κGA) = 0,74405 + 0,01857 = 0,76262 mm, com κ = 5/6. O CCX 2.23 dá uz mínimo = −0,74257 mm no meio do vão (conjunto Meio), ou seja, −2,6% em relação à referência, dentro dos 5%. O deslocamento máximo é max|u| = 0,75195 mm.

**Unidades:** mm–N–t–s (tensão em MPa).

Os arquivos `exemplo-fenics_2Gb.yaml` e `exemplo-calculix_2Gb.yaml` são configurações genéricas de solver do FemEDSS, iguais em todas as pastas 0001–0010.

![BCs](0009_BCs.png)

Resultado final do CCX: ![Resultado CCX](0009_RESULTADO_CCX.png)
