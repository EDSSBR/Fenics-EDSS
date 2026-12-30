# 0010 – PLATA_WITH_HOLE (plate_with_hole.inp)

**O que é o exemplo**
- Placa fina de aço com furo central sob tração uniaxial: W = 200 mm, L = 400 mm, furo d = 40 mm (d/W = 0,2), espessura t = 5 mm, análise estática linear.
- Modelo de 1/4 por simetria (x de 0 a 200 mm, y de 0 a 100 mm), com o centro do furo na origem.
- Malha de 1536 elementos C3D8 e 3234 nós (48 divisões angulares × 32 radiais × 1 na espessura), com refinamento geométrico junto ao furo.
- Simetria: ux = 0 no plano x = 0 e uy = 0 no plano y = 0, ambos fora do furo; uz = 0 em um nó. Tração por `*DSLOAD` com pressão de −100 MPa (pressão negativa = tração) na borda x = 200 mm, ou seja, tensão nominal bruta de 100 MPa.
- Material: aço, `*ELASTIC` 210000 e 0,3, `*DENSITY` 7,85e-9.

**Por que faz parte do projeto**
- Exemplo-base da v1.0: concentração de tensões com `*SURFACE` + `*DSLOAD` e BCs de simetria, em sólidos C3D8.
- Fase do plano Fenics-EDSS: exemplos-base da v1.0 (estática linear, térmica e hyperelastic com C3D4/C3D8/C3D10 e as 19 cartas).
- Comparação analítica: Heywood, Kt,líq = 2 + (1 − d/W)³ = 2,512, baseado na tensão líquida σ_líq = 100 × W/(W − d) = 125 MPa, o que dá σ_xx,máx = 314,0 MPa na borda do furo (Kt,bruto = 3,140). O valor 2,51 citado às vezes como Kt bruto corresponde, na verdade, ao Kt líquido de Heywood. O CCX 2.23 dá σ_xx = 317,9 MPa no nó da borda do furo (x = 0, y = 20), +1,2% em relação à referência. Nas malhas anteriores (384 e 864 elementos) o pico nodal foi 320,4 e 304,0 MPa.

**Unidades:** mm–N–t–s (tensão em MPa).

Os arquivos `exemplo-fenics_2Gb.yaml` e `exemplo-calculix_2Gb.yaml` são configurações genéricas de solver do FemEDSS, iguais em todas as pastas 0001–0010.

![BCs](0010_BCs.png)

Resultado final do CCX: ![Resultado CCX](0010_RESULTADO_CCX.png)
