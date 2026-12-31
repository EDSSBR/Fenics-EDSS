"""Gerador de decks sinteticos 2D: placa retangular, com elementos de serendipidade Q8."""
def grid(nx, ny, L, H, order):
    # nos em grade; order 1 linear, 2 quadratico (nos de meio)
    nodes = {}
    nid = 0
    sx = 2 * nx if order == 2 else nx
    sy = 2 * ny if order == 2 else ny
    ids = {}
    for j in range(sy + 1):
        for i in range(sx + 1):
            nid += 1
            ids[(i, j)] = nid
            nodes[nid] = (L * i / sx, H * j / sy)
    return nodes, ids

def quads(nx, ny, order):
    nodes, ids = grid(nx, ny, 10.0, 4.0, order)
    els = []
    st = 2 if order == 2 else 1
    for j in range(ny):
        for i in range(nx):
            x0, y0 = st * i, st * j
            c = [ids[(x0, y0)], ids[(x0 + st, y0)], ids[(x0 + st, y0 + st)], ids[(x0, y0 + st)]]
            if order == 2:
                c += [ids[(x0 + 1, y0)], ids[(x0 + st, y0 + 1)], ids[(x0 + 1, y0 + st)], ids[(x0, y0 + 1)]]
            els.append(c)
    return nodes, els

def serendipity_deck(et, nx, ny, grav=False, pressure=False):
    order = 2 if et[3] in "68" else 1
    nodes, els = quads(nx, ny, order)
    # Q8/Q8R de serendipidade: o centro da grade nao pertence ao elemento.
    # Somente os nos usados pela conectividade devem entrar no deck.
    used = {n for c in els for n in c}
    nodes = {n: xy for n, xy in nodes.items() if n in used}
    L = ["*NODE, NSET=NALL"]
    for n, (x, y) in nodes.items():
        L.append("%d, %.12g, %.12g, 0." % (n, x, y))
    L.append("*ELEMENT, TYPE=%s, ELSET=EALL" % et)
    for k, c in enumerate(els, 1):
        L.append("%d, %s" % (k, ", ".join(map(str, c))))
    L += ["*MATERIAL, NAME=EL", "*ELASTIC", "210000., 0.3", "*DENSITY", "7.8e-9",
          "*SOLID SECTION, ELSET=EALL, MATERIAL=EL", "0.5", "*BOUNDARY"]
    left = [n for n, (x, y) in nodes.items() if abs(x) < 1e-9]
    for n in left:
        L.append("%d, 1, 1" % n)
    bottom_left = [n for n, (x, y) in nodes.items() if abs(x) < 1e-9 and abs(y) < 1e-9][0]
    L.append("%d, 2, 2" % bottom_left)
    L += ["*STEP", "*STATIC"]
    if pressure:
        # pressao na aresta direita: achar elementos com aresta em x=10
        L.append("*DLOAD")
        for k, c in enumerate(els, 1):
            nc = 3 if len(c) in (3, 6) else 4
            edges = [(0, 1), (1, 2), (2, 0)] if nc == 3 else [(0, 1), (1, 2), (2, 3), (3, 0)]
            for fi, (a, b) in enumerate(edges, 1):
                if abs(nodes[c[a]][0] - 10.0) < 1e-9 and abs(nodes[c[b]][0] - 10.0) < 1e-9:
                    L.append("%d, P%d, -100." % (k, fi))
    elif grav:
        L += ["*DLOAD", "EALL, GRAV, 9810., 1., 0., 0."]
    else:
        right = [n for n, (x, y) in nodes.items() if abs(x - 10.0) < 1e-9]
        right.sort(key=lambda n: nodes[n][1])
        L.append("*CLOAD")
        # tracao consistente: trapezoidal; para nos de canto peso 1, extremos 1/2 (linear) ; quadratico: Simpson
        ys = [nodes[n][1] for n in right]
        for idx, n in enumerate(right):
            if order == 1:
                w = 0.5 if idx in (0, len(right) - 1) else 1.0
                h = 4.0 / ny
            else:
                h = 4.0 / ny / 6.0  # coeficiente de Simpson: altura do elemento / 6
                if idx in (0, len(right) - 1):
                    w = 1.0
                elif idx % 2 == 1:
                    w = 4.0
                else:
                    w = 2.0
            L.append("%d, 1, %.12g" % (n, 100.0 * 0.5 * w * h))
    L += ["*NODE PRINT, NSET=NALL", "U", "*END STEP"]
    return "\n".join(L) + "\n", nodes, els
