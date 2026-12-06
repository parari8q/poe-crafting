"""Build compact PoE2 tree JSON from PathOfBuilding-PoE2 tree.json.
out: {v, bounds, nodes:{id:[x,y,t,name,stats,asc|0]}, edges:[[a,b,r?,cx?,cy?,sweep?]], starts:{class:id}}
t: n normal, N notable, K keystone, J jewel, S class start, A ascendancy start, a ascendancy, O free choice option, T attribute"""
import json, math, sys
src, out, ver = sys.argv[1], sys.argv[2], sys.argv[3]
t = json.load(open(src))
G = t['groups']; R = t['constants']['orbitRadii']; ANG = t['constants']['orbitAnglesByOrbit']
nodes = {}; pos = {}
for k, v in t['nodes'].items():
    if v.get('isOnlyImage'): continue
    g = G[v['group'] - 1]; r = R[v['orbit']]; a = ANG[v['orbit']][v['orbitIndex']]
    x = g['x'] + r * math.sin(a); y = g['y'] - r * math.cos(a)
    pos[int(k)] = (x, y, v['group'], v['orbit'], g['x'], g['y'])
    if v.get('classesStart'): ty = 'S'
    elif v.get('isAscendancyStart'): ty = 'A'
    elif v.get('isKeystone'): ty = 'K'
    elif v.get('isJewelSocket'): ty = 'J'
    elif v.get('isNotable'): ty = 'N'
    elif v.get('isAttribute'): ty = 'T'
    else: ty = 'n'
    if v.get('ascendancyName') and ty not in 'A': ty = 'a' if ty != 'N' else 'aN'
    if v.get('isMultipleChoiceOption') or v.get('isFreeAllocate'): ty = 'O'
    name = v['name']
    if v.get('classesStart'): name = ' / '.join(v['classesStart'])
    nodes[int(k)] = [round(x), round(y), ty, name, v.get('stats', []), v.get('ascendancyName') or 0]
starts = {}
for k, v in t['nodes'].items():
    for c in v.get('classesStart', []): starts[c] = int(k)
edges = []; seen = set()
for k, v in t['nodes'].items():
    a = int(k)
    if a not in pos: continue
    for c in v['connections']:
        b = c['id']
        if b not in pos or (min(a, b), max(a, b)) in seen: continue
        na, nb = t['nodes'][str(a)], t['nodes'][str(b)]
        if bool(na.get('ascendancyName')) != bool(nb.get('ascendancyName')): continue
        if na.get('classesStart') and nb.get('ascendancyName'): continue
        seen.add((min(a, b), max(a, b)))
        pa, pb = pos[a], pos[b]
        e = [a, b]
        if pa[2] == pb[2] and pa[3] == pb[3] and pa[3] > 0:
            # arc on same orbit: compute sweep for shorter arc
            ang = lambda p: math.atan2(p[0] - p[4], -(p[1] - p[5]))
            d = (ang(pb) - ang(pa)) % (2 * math.pi)
            e += [round(R[pa[3]]), 1 if d < math.pi else 0]
        edges.append(e)
xs = [n[0] for n in nodes.values() if not n[5]]; ys = [n[1] for n in nodes.values() if not n[5]]
json.dump({'v': ver, 'bounds': [min(xs), min(ys), max(xs), max(ys)], 'nodes': nodes, 'edges': edges, 'starts': starts},
          open(out, 'w'), separators=(',', ':'), ensure_ascii=False)
print(len(nodes), len(edges), starts)
