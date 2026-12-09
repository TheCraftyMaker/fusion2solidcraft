# Fusion spike: do BRepBody, BRepFace and BRepEdge entity tokens stay the same for one entity at two marker positions?
# Run through the Fusion MCP server. The module defines main(cfg); a stub calls it.
# cfg: {"positions": [marker positions before the end], "n": entities per kind}
# The script never saves. It records the marker position at the start and puts it back in a finally block.
import adsk.core
import adsk.fusion
import json
import time


def r(v, n=4):
    return round(v, n)


def body_sig(b):
    return (b.name, r(b.volume, 6), len(b.faces), len(b.edges))


def face_sig(f):
    c = f.centroid
    return (int(f.geometry.surfaceType), r(f.area, 6), r(c.x), r(c.y), r(c.z))


def edge_sig(e):
    a, b = e.startVertex.geometry, e.endVertex.geometry
    ends = sorted([(r(a.x), r(a.y), r(a.z)), (r(b.x), r(b.y), r(b.z))])
    return (int(e.geometry.curveType), r(e.length, 6), tuple(ends))


def all_bodies(design):
    out = []
    for comp in design.allComponents:
        for b in comp.bRepBodies:
            out.append(b)
    return out


def snapshot(design):
    # token -> signature for every body, face and edge of the design
    bodies, faces, edges = {}, {}, {}
    for b in all_bodies(design):
        bodies[b.entityToken] = body_sig(b)
        for f in b.faces:
            faces[f.entityToken] = face_sig(f)
        for e in b.edges:
            try:
                edges[e.entityToken] = edge_sig(e)
            except Exception:
                pass
    return {'body': bodies, 'face': faces, 'edge': edges}


def spread(items, n):
    step = max(1, len(items) // n)
    return items[::step][:n]


def compare(sample, snap, design):
    # sample: kind -> [(token, sig)]. snap: tokens and signatures at the other marker position.
    out = {}
    for kind, pairs in sample.items():
        by_sig = {}
        for tok, sig in snap[kind].items():
            by_sig.setdefault(sig, []).append(tok)
        row = {'n': len(pairs), 'token_present': 0, 'token_present_same_sig': 0, 'sig_found': 0,
               'sig_found_same_token': 0, 'sig_found_other_token': 0, 'find_by_token_hits': 0}
        for tok, sig in pairs:
            if tok in snap[kind]:
                row['token_present'] += 1
                row['token_present_same_sig'] += snap[kind][tok] == sig
            toks = by_sig.get(sig)
            if toks:
                row['sig_found'] += 1
                if tok in toks:
                    row['sig_found_same_token'] += 1
                else:
                    row['sig_found_other_token'] += 1
            try:
                if len(design.findEntityByToken(tok)) > 0:
                    row['find_by_token_hits'] += 1
            except Exception:
                pass
        out[kind] = row
    return out


def main(cfg):
    design = adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct)
    tl = design.timeline
    start = tl.markerPosition
    t_start = time.perf_counter()
    try:
        t0 = time.perf_counter()
        end = snapshot(design)
        print(json.dumps({'end_snapshot_s': round(time.perf_counter() - t0, 3), 'bodies': len(end['body']),
                          'faces': len(end['face']), 'edges': len(end['edge'])}))
        n = cfg.get('n', 10)
        sample = {k: spread(list(end[k].items()), n) for k in ('body', 'face', 'edge')}
        for pos in cfg['positions']:
            tl.markerPosition = pos
            t0 = time.perf_counter()
            snap = snapshot(design)
            row = {'position': pos, 'snapshot_s': round(time.perf_counter() - t0, 3), 'bodies': len(snap['body']),
                   'faces': len(snap['face']), 'edges': len(snap['edge'])}
            row['cmp'] = compare(sample, snap, design)
            print(json.dumps(row))
        tl.markerPosition = start
        again = snapshot(design)
        print(json.dumps({'after_round_trip': compare(sample, again, design),
                          'same_token_sets': {k: set(end[k]) == set(again[k]) for k in end}}))
    finally:
        tl.markerPosition = start
        print(json.dumps({'marker_start': start, 'marker_now': tl.markerPosition,
                          'isModified': design.parentDocument.isModified,
                          'total_s': round(time.perf_counter() - t_start, 2)}))
