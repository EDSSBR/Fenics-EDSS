# Fase 11c — elementos axissimétricos CAX

Branch fase11c, iniciada sobre a fase11b 82bf706 e rebaseada sobre dev fd270a5 (F11b integrada). O Luiz aprovou o commit original 4ba5e02 com ressalva; as correções abaixo atendem a essa ressalva.

## Escopo implementado

- Elementos nativos CAX3, CAX4, CAX4R, CAX6, CAX8 e CAX8R, somente *STATIC linear.
- Coordenadas: x = r, y = z; eixo de simetria x = 0. Raio negativo e z não nulo são recusados.
- *BOUNDARY e *CLOAD nos DOFs 1–2; *DLOAD P1–P4 nas arestas, GRAV e CENTRIF (eixo de rotação = eixo y por x = 0).
- Saídas: {base}_cax.vtu (U, RF, S, E, von Mises), {base}_nodal.csv e {base}_elements.csv. S = (S11 = σ_rr, S22 = σ_zz, S33 = σ_θθ, S12 = σ_rz, 0, 0). A tensão é a média nos pontos de integração ponderada por r·detJ.
- Código: src/fc_cax.py; leitura da conectividade CAX em src/inp_parser.py; recusas em src/inp_capabilities.py; despacho em src/run_from_inp.py.

## Formulação

Integração com 2·π·r e deformação circunferencial ε_θθ = u_r/r, com a matriz elástica isotrópica 3D nas componentes [rr, zz, θθ, rz]. Quadratura igual à dos elementos planos: T3 1 ponto, T6 3 pontos, Q4 2×2, Q8 3×3, Q8R 2×2.

CAX4R: o Q4 de 1 ponto sem estabilização tem modos de hourglass (o caso de CLOAD sintético ficou singular). Foi reproduzida a expansão do CCX: setor C3D8R de 2 graus, deformação média com hourglass de Flanagan–Belytschko (shape8hr.f), e os MPCs axissimétricos de gen3dfrom2d.f (lado a −α: u_x = cos α·u_r, u_z = −sin α·u_r; lado a +α: u_z = +sin α·u_r; u_y igual nos dois lados). A rigidez do setor é multiplicada por 180 para corresponder à volta completa. Massa e forças de corpo do CAX4R vêm do elemento nativo. A pressão (*DLOAD P) do CAX4R é integrada com 1 ponto, no meio da aresta, como o CCX faz para C3D8R (e_c3d.f).

## Convenção de carga do CCX 2.23 (conferida no fonte)

- elements.f: ao ler um elemento CAX, iaxial = 180.
- solidsections.f: com iaxial = 180, a "espessura" do CAX é 8·atan(1)/180 = 2 graus, qualquer que seja o valor da linha de dados de *SOLID SECTION. gen3dfrom2d.f gera o setor entre −1° e +1°.
- cloads.f: com iaxial = 180, cada *CLOAD é dividido por 180 antes de ser aplicado ao setor.
- *DLOAD não é dividido (dloads.f não testa iaxial).

Conclusão: o valor de *CLOAD é a força total na volta de 360° (não por radiano). Como a formulação nativa integra a volta completa (2·π·r), o *CLOAD é aplicado com o valor do deck, sem escala. Pressão, GRAV e CENTRIF são aplicados como escritos. O valor da linha de dados de *SOLID SECTION é ignorado para CAX, como no CCX.

Verificação: ax6 sem NLGEOM (*CLOAD 83,2,1) bate com o CCX em 1,1e-5; os casos sintéticos com *CLOAD radial batem entre 1,4e-4 e 9,4e-3 (valores anteriores à correção do hourglass).

## Validação

Analítico — cilindro de parede espessa de Lamé, a = 1, b = 2, pressão interna 100, E = 210000, ν = 0,3, faces z = 0 e z = 1 com u_z = 0 (deformação plana, ε_z = 0). u_r(a) = 9,079365e-4, u_r(b) = 5,777778e-4. Erro relativo máximo de u_r nas superfícies interna e externa:

| Elemento | malha 4×2 | malha 16×8 |
|---|---|---|
| CAX3 | 1,83e-2 | 3,27e-3 |
| CAX4 | 9,96e-3 | 6,46e-4 |
| CAX4R | 1,05e-3 | 1,04e-4 |
| CAX6 | 9,67e-4 | 2,35e-5 |
| CAX8 | 6,28e-5 | 2,64e-7 |
| CAX8R | 1,2e-14 | 7,5e-14 |

No CAX8R 16×8, S22 = σ_zz = 20,000000 = 2·ν·A, como exige a deformação plana; S33 = σ_θθ entre 158,7 (elemento interno) e 67,7 (externo), contra 166,7 e 66,7 nas superfícies.

Disco girante: o deck oficial axial.inp (CAX8R, CENTRIF) e os casos sintéticos com CENTRIF foram comparados com o CCX (abaixo).

Contra o CCX 2.23 no mesmo deck, erro relativo máximo de U (medição antes da correção do hourglass da seção abaixo):

| Elemento | Pressão interna 4×2 / 16×8 | CLOAD radial 4×2 / 16×8 | CENTRIF 4×2 / 16×8 |
|---|---|---|---|
| CAX3 | 2,45e-4 / 2,45e-4 | 1,65e-4 / 1,67e-4 | 4,39e-4 / 4,37e-4 |
| CAX4 | 2,44e-4 / 2,45e-4 | 1,76e-4 / 1,71e-4 | 4,36e-4 / 4,37e-4 |
| CAX4R | 6,53e-5 / 3,23e-4 | 9,42e-3 / 4,06e-3 | 4,01e-4 / 6,32e-4 |
| CAX6 | 1,52e-4 / 1,52e-4 | 1,50e-4 / 1,53e-4 | 1,52e-4 / 1,53e-4 |
| CAX8 | 1,52e-4 / 1,52e-4 | 1,49e-4 / 1,52e-4 | 1,52e-4 / 1,52e-4 |
| CAX8R | 1,52e-4 / 1,52e-4 | 1,44e-4 / 1,53e-4 | 1,52e-4 / 1,52e-4 |

Decks oficiais:

| Deck | Elemento | Referência | Erro relativo de U | Classe |
|---|---|---|---|---|
| axial | CAX8R, CENTRIF | .dat.ref | 1,52e-4 | ver classificação abaixo |
| ax6 | CAX6, CLOAD, NLGEOM | — | — | RECUSADO (NLGEOM) |
| ax6 sem NLGEOM (deck modificado) | CAX6, CLOAD | CCX 2.23 no deck modificado / .dat.ref do original | 1,09e-5 / 1,66e-5 | — |

Critério D9: até 5% contra a expansão do CCX. O classificador usa 5% para CAX, como para CPS/CPE e cascas e vigas nativas. As diferenças de ~1,5e-4 são sistemáticas e vêm do setor de 2 graus do CCX.

## Classificação dos 20 decks CAX

APROVADO 1, RECUSADO 19, FALHA 0, ACEITO SILENCIOSO 0.

| Deck | Classe | Motivo |
|---|---|---|
| axial (CAX8R, CENTRIF) | APROVADO | U contra o .dat.ref: 1,52e-4 |
| ax6 (CAX6) | RECUSADO | L133: *STEP, NLGEOM |
| ax6ht (CAX6) | RECUSADO | NLGEOM em passo térmico; *INITIAL CONDITIONS, TYPE=TEMPERATURE |
| axrad (CAX8) | RECUSADO | *HEAT TRANSFER transiente sem DIRECT; *RADIATE |
| axrad2 (CAX8R) | RECUSADO | *TIME POINTS, *CONTROLS, *VIEWFACTOR |
| axiplane (CAX8, CPS8) | RECUSADO | malha com tipos misturados CAX8/CPS8; NLGEOM |
| bolt (CPS8R, CAX8R) | RECUSADO | malha com tipos misturados; contato |
| artery1–artery5 (CAX8) | RECUSADO | *FLUID CONSTANTS, *FLUID SECTION (CFD, D3) |
| gaspres (CAX8) | RECUSADO | *FLUID CONSTANTS, rede de fluido |
| mass3 (CAX8R, MASS) | RECUSADO | *MASS; tipos misturados |
| pret2 (CAX8) | RECUSADO | *PRE-TENSION SECTION |
| ring1, ring2 (CAX8) | RECUSADO | contato; *TEMPERATURE com NLGEOM |
| ring3, ring4 (CAX8) | RECUSADO | *FRICTION; *COUPLED TEMPERATURE-DISPLACEMENT |
| thread (CAX8) | RECUSADO | *PRE-TENSION SECTION; contato |

Pacote oficial antes do rebase (registro histórico, 638 decks), comparado com a classificação da F11a final (fcf236b, base da 82bf706): 78 APROVADO, 560 RECUSADO, 0 FALHA, 0 ACEITO SILENCIOSO. Nenhum deck antes aprovado regrediu; axial passou de RECUSADO a APROVADO. A classificação da integração da F11b (official-final, 79 aprovados) inclui rot1 e rot2, aprovados pelo commit f8ee43c, que não está na 82bf706; nesta base eles continuam recusados como em fcf236b, e voltam a ser aprovados no rebase sobre a F11b integrada.

## Correção do hourglass 4R após a validação do Luiz

A rotina comum de CPS4R, CPE4R e CAX4R (c3d8r_mean_stiffness, em src/fc_plane2d.py) usava D[0,0] = λ+2μ no coeficiente de hourglass. O hgstiffness.f do CCX 2.23 usa elas(1) = E. Agora usa E. Com ν = 0,3, o coeficiente anterior era 1,346 vez o do CCX. A escala ×180 do CAX4R foi mantida.

Só com a troca para E, a placa circular CAX4R 5×1 ainda ficava 3,02% abaixo do CCX. A diferença restante vinha da pressão: o Fenics-EDSS integrava a pressão com 2 pontos, e o CCX integra a pressão do C3D8R com 1 ponto (e_c3d.f). A pressão do CAX4R passou a usar 1 ponto. Em arestas lineares com pressão uniforme, a força total por aresta é a mesma; muda apenas a distribuição entre os dois nós. Os demais elementos não mudaram.

Pressão no CAX4R integrada com 1 ponto, por compatibilidade com o CCX. A força total na aresta continua exata, porque ∫r ao longo da aresta = r_m·L. Só muda a divisão entre os dois nós: com 1 ponto ela é igual, e com a carga consistente o nó externo recebe mais. A diferença some com o refino e reproduz o C3D8R expandido do CCX. Em CPS4R e CPE4R, a divisão é igual com 1 ou 2 pontos (aceito pelo Luiz em 31/12/2026).

Comparação com o CCX 2.23 no mesmo deck (E = 210000, ν = 0,3):

| Caso | CCX (mm) | Original (mm) | Só hourglass E (mm) | Final (mm) | Erro original → final |
|---|---:|---:|---:|---:|---:|
| Placa circular engastada CAX4R 5×1, R=10, t=1, pressão 1; nó 1 (centro) | −3,852327e-3 | −2,856522e-3 | −3,735951e-3 | −3,853109e-3 | 25,85% → 0,020% |
| Viga em balanço CPS4R 10×2, L=100, h=10, espessura 1, P=100; nó 22 (ponta) | −0,4978702 | −0,3922007 | −0,4982675 | −0,4982675 | 21,22% → 0,080% |
| Mesma viga em CPE4R (verificação adicional) | −0,4876909 | −0,3855563 | −0,4876909 | −0,4876909 | 20,94% → < 0,001% |

Placa em relação à teoria de Kirchhoff, q·R⁴/(64·D) = 8,125e-3 mm: original 0,352; só com hourglass E, 0,460; final 0,474; CCX 0,474.

A placa e a viga CPS4R entraram como test_bending_4r_matches_ccx em tests/test_phase11c_cax.py, com limite de 1% (D9) na flecha e no campo de deslocamentos. Referências do CCX 2.23 em tests/fixtures/f11c/.

## Classificação e testes após a integração sobre fd270a5

| Conjunto | Total | APROVADO | RECUSADO | FALHA | ACEITO SILENCIOSO |
|---|---:|---:|---:|---:|---:|
| Pacote oficial, dev fd270a5 | 638 | 79 | 559 | 0 | 0 |
| Pacote oficial, F11c | 638 | 80 | 558 | 0 | 0 |
| Exemplos 0011–0087 | 77 | 15 | 62 | 0 | 0 |

O único delta de classe foi axial, de RECUSADO a APROVADO, porque a F11c implementa CAX. Nenhum deck antes aprovado mudou de classe nem de erro registrado. O pacote oficial não contém deck com CPS4R, CPE4R ou CAX4R; por isso a correção do hourglass não altera os valores registrados na classificação oficial. Tabelas: docs/historico/Fases/FASE_11c_suite_oficial.csv e docs/historico/Fases/FASE_11c_exemplos.csv.

## Testes

tests/test_phase11c_cax.py e tests/test_phase11b_plane2d.py, mais as duas variantes do teste de coordenada omitida: 56 passaram.

Coordenada omitida em *NODE: lida como zero, como em nodes.f do CCX, confirmado pelo Luiz. O antigo test_node_omitted_coordinate_refused já havia sido substituído na dev fd270a5 por test_node_omitted_coordinate_is_zero_like_ccx (tests/test_phase11a_suite.py), que verifica as duas variantes. Não foi necessária outra alteração nesse teste.

Suíte completa: **500 passed** (F11b: 486).

Regressão 0001–0008 contra /home/valdir/mike-tmp/mdf24/reg: os 8 exemplos com exit 0 e VTU/VTK/CSV idênticos byte a byte.

Rodas (--profile fc --units mm-N-MPa-t-s --solver cg-gamg --rtol 1e-10): ALWHEEL-STATIC-02 = **1.5246356158785555**; DEMO-RODAGEN-STATIC-02 = **0.35310747627628364**. Ambas exatamente iguais às referências.

## Fora do escopo, recusado com exit 2 (D1)

NLGEOM; *FREQUENCY e demais procedimentos não estáticos; contato, TIE e CLEARANCE; térmica, *TEMPERATURE, *EXPANSION e *INITIAL CONDITIONS, TYPE=TEMPERATURE; *EQUATION, *MPC, *RIGID BODY, molas; material não isotrópico e hiperelástico; mistura de CAX com outros tipos; OFFSET; DSLOAD; DLOAD fora de P1–P4/GRAV/CENTRIF; CENTRIF com eixo diferente de y por x = 0; GRAV com componente fora do plano r–z; DOF fora de 1–2; raio negativo; z não nulo.

## Falta

- *FREQUENCY axissimétrico (não incluído nesta entrega).
- Extrapolação de tensões para a superfície (backlog).
- Tensões por ponto de integração no formato do .dat do CCX (a saída atual é a média por elemento).
