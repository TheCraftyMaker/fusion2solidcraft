# Fusion spike: does an entity keep its BRepBody, BRepFace or BRepEdge token when the timeline marker moves?
# Run through the Fusion MCP server. The module defines main(cfg); a stub calls it.
# cfg: {"origin": marker position where the sample is taken, "positions": later marker positions, "show": int}
# Method: snapshot every body, face and edge (token and geometric signature) at the origin and at each later position.
# A candidate is an entity whose signature is unique at the origin and unique at every later position, so the same
# signature names the same geometric entity everywhere. A candidate whose token differs at a later position is a token
# change. The script reports all candidates, not a small sample.
# The script never saves. It records the marker position at the start and puts it back first in a finally block.
import adsk.core
import adsk.fusion
import json
import time


def r(v, n=4):
    return round(v, n)


def pt(p):
    return (r(p.x), r(p.y), r(p.z))


def body_sig(b):
    return (b.name, r(b.volume, 6), len(b.faces), len(b.edges))


def face_sig(f):
    c = f.centroid
    return (int(f.geometry.surfaceType), r(f.area, 6), r(c.x), r(c.y), r(c.z))


def edge_sig(e):
    # The evaluator gives the end points of closed edges too, which have no vertices.
    ev = e.evaluator
    _, s, t = ev.getParameterExtents()
    _, a = ev.getPointAtParameter(s)
    _, m = ev.getPointAtParameter((s + t) / 2)
    _, b = ev.getPointAtParameter(t)
    return (int(e.geometry.curveType), r(e.length, 6), pt(a), pt(m), pt(b))


def note_skip(skipped, kind, ex, entity):
    # Counts an entity that has no signature, and keeps the first failure of each kind as an example.
    skipped[kind] += 1
    skipped.setdefault(kind + '_example', '%s %s geometry_is_none=%s' % (type(ex).__name__, str(ex)[:60], entity.geometry is None))


def snapshot(design):
    # A face or edge that cannot be read is skipped and counted. Fusion raises RuntimeError for an entity it cannot
    # evaluate, and a edge with no geometry (BRepEdge.geometry is None) raises AttributeError when the signature reads it.
    snap = {'body': {}, 'face': {}, 'edge': {}}
    skipped = {'body': 0, 'face': 0, 'edge': 0}
    closed_edges = 0
    for comp in design.allComponents:
        for b in comp.bRepBodies:
            snap['body'][b.entityToken] = body_sig(b)
            for f in b.faces:
                try:
                    snap['face'][f.entityToken] = face_sig(f)
                except (RuntimeError, AttributeError) as ex:
                    note_skip(skipped, 'face', ex, f)
            for e in b.edges:
                try:
                    if e.startVertex is None:
                        closed_edges += 1
                    snap['edge'][e.entityToken] = edge_sig(e)
                except (RuntimeError, AttributeError) as ex:
                    note_skip(skipped, 'edge', ex, e)
    return snap, skipped, closed_edges


def unique_sigs(d):
    # signature -> token for the signatures that occur once, and the number of signatures that occur more than once
    count = {}
    for tok, sig in d.items():
        count.setdefault(sig, []).append(tok)
    return ({sig: toks[0] for sig, toks in count.items() if len(toks) == 1},
            sum(1 for toks in count.values() if len(toks) > 1))


def main(cfg):
    design = adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct)
    tl = design.timeline
    start = tl.markerPosition
    t_start = time.perf_counter()
    try:
        order = [cfg['origin']] + list(cfg['positions'])
        snaps = {}
        for pos in order:
            t0 = time.perf_counter()
            tl.markerPosition = pos
            snap, skipped, closed = snapshot(design)
            snaps[pos] = snap
            print(json.dumps({'position': pos, 'snapshot_s': round(time.perf_counter() - t0, 3),
                              'bodies': len(snap['body']), 'faces': len(snap['face']), 'edges': len(snap['edge']),
                              'closed_edges_without_vertices_included': closed, 'skipped_on_error': skipped}))
        for kind in ('body', 'face', 'edge'):
            uniq = {p: unique_sigs(snaps[p][kind]) for p in order}
            origin_u = uniq[cfg['origin']][0]
            cands = [sig for sig in origin_u if all(sig in uniq[p][0] for p in cfg['positions'])]
            row = {'kind': kind, 'entities_at_origin': len(snaps[cfg['origin']][kind]),
                   'unique_signature_at_origin': len(origin_u),
                   'duplicate_signatures_at_origin': uniq[cfg['origin']][1], 'candidates': len(cands), 'per_position': {}}
            for p in cfg['positions']:
                same = changed = 0
                shown = []
                for sig in cands:
                    tok0, tokp = origin_u[sig], uniq[p][0][sig]
                    if tok0 == tokp:
                        same += 1
                    else:
                        changed += 1
                        if len(shown) < cfg.get('show', 3):
                            shown.append({'sig': sig, 'token_origin_tail': tok0[-24:], 'token_now_tail': tokp[-24:]})
                row['per_position'][p] = {'same_token': same, 'changed_token': changed, 'examples': shown}
            print(json.dumps(row))
    finally:
        t0 = time.perf_counter()
        tl.markerPosition = start
        restore_s = round(time.perf_counter() - t0, 3)
        print(json.dumps({'marker_start': start, 'marker_now': tl.markerPosition,
                          'marker_restored': tl.markerPosition == start, 'restore_s': restore_s,
                          'isModified': design.parentDocument.isModified,
                          'total_s': round(time.perf_counter() - t_start, 2)}))
