# Fusion spike: does a body keep its token across the features that modify it?
# Run through the Fusion MCP server. The module defines main(cfg); a stub calls it.
# cfg: {"out_path": JSON file outside the repository for the raw data, "list_max": int}
# Phase A: for every timeline item i, set the marker to i+1 and record result(i): the bodies that the feature reports
#   (feature.bodies) with token, name, component, volume, face count and edge count. The state of all bodies at each
#   position is read for the duplicate-name count.
# Phase B: for each of the 96 picked items k, set the marker to k and read the token T of every picked body (targets,
#   tools, owner bodies of picked faces and edges). Find the latest item j < k whose feature reported a body with the same
#   name and component. T equal to that body's token in result(j): match. Different: changed. No such j: unknown.
# The script never saves. It records the marker position at the start and puts it back first in a finally block.
import adsk.core
import adsk.fusion
import json
import time

PICK_TYPES = ('SplitBodyFeature', 'RemoveFeature', 'CombineFeature', 'FilletFeature', 'ShellFeature',
              'DeleteFaceFeature', 'MoveFeature', 'OffsetFacesFeature')
PICK_FIELDS = {
    'SplitBodyFeature': ['splitBodies', 'splittingTool'],
    'RemoveFeature': ['itemToRemove'],
    'CombineFeature': ['targetBody', 'toolBodies'],
    'FilletFeature': ['edgeSets'],
    'ShellFeature': ['inputEntities'],
    'DeleteFaceFeature': ['deletedFaces'],
    'MoveFeature': ['inputEntities'],
    'OffsetFacesFeature': ['inputFaces'],
}


def as_list(v):
    if v is None:
        return []
    if hasattr(v, 'count') and hasattr(v, 'item') and not isinstance(v, (list, tuple)):
        return [v.item(i) for i in range(v.count)]
    if isinstance(v, (list, tuple)):
        return list(v)
    if hasattr(v, '__len__') and hasattr(v, '__getitem__'):
        return [v[i] for i in range(len(v))]
    return [v]


def kind_of(ent):
    return ent.objectType.split('::')[-1] if ent else 'None'


def body_row(b):
    # A body read through an occurrence is a proxy with its own token. The token of the native body is the one that
    # does not depend on the occurrence, so the row records the native token and whether the input was a proxy.
    proxy = b.assemblyContext is not None
    nb = b.nativeObject if proxy and b.nativeObject is not None else b
    return {'tok': nb.entityToken, 'proxy_tok': b.entityToken if proxy else None, 'name': nb.name,
            'comp': nb.parentComponent.name, 'vol': round(nb.volume, 6), 'faces': nb.faces.count,
            'edges': nb.edges.count, 'proxy': proxy}


def state_bodies(design):
    return [body_row(b) for comp in design.allComponents for b in comp.bRepBodies]


def duplicate_names(rows):
    seen = {}
    for r in rows:
        key = (r['comp'], r['name'])
        seen[key] = seen.get(key, 0) + 1
    return sum(1 for n in seen.values() if n > 1)


def picked_bodies(ent):
    # Returns (bodies, read_errors). Bodies are the targets, tools and the owner bodies of picked faces and edges.
    out, errors = {}, 0
    for f in PICK_FIELDS[kind_of(ent)]:
        try:
            values = as_list(getattr(ent, f))
        except Exception:
            errors += 1
            continue
        flat = []
        for v in values:
            if kind_of(v).endswith('FilletEdgeSet'):
                flat.extend(as_list(getattr(v, 'edges', None)))
            else:
                flat.append(v)
        for v in flat:
            try:
                k = kind_of(v)
                body = v if k == 'BRepBody' else (v.body if k in ('BRepFace', 'BRepEdge') else None)
                if body is not None:
                    out[body.entityToken] = body_row(body)
            except Exception:
                errors += 1
    return list(out.values()), errors


def main(cfg):
    design = adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct)
    tl = design.timeline
    start = tl.markerPosition
    t_start = time.perf_counter()
    try:
        n = tl.count
        kinds = [kind_of(tl.item(i).entity) for i in range(n)]
        result = {}
        no_bodies_attr = 0
        dup_positions = {}
        state = {}
        # Phase A
        t0 = time.perf_counter()
        for i in range(n):
            tl.markerPosition = i + 1
            ent = tl.item(i).entity
            bodies = getattr(ent, 'bodies', None) if ent else None
            if bodies is not None:
                result[i] = [body_row(b) for b in as_list(bodies)]
            else:
                no_bodies_attr += 1
            rows = state_bodies(design)
            dup_positions[i + 1] = duplicate_names(rows)
            state[i + 1] = {r['comp'] + '/' + r['name']: [r['tok'], r['vol'], r['faces'], r['proxy']] for r in rows}
        phase_a = round(time.perf_counter() - t0, 2)
        print(json.dumps({'phase_a_s': phase_a, 'items': n, 'items_with_result': len(result),
                          'items_without_bodies_attribute': no_bodies_attr,
                          'items_with_empty_result': sum(1 for v in result.values() if not v)}))
        # Phase B
        t0 = time.perf_counter()
        cases = []
        read_errors = 0
        dup_at_k = {}
        for k in range(n):
            if kinds[k] not in PICK_TYPES:
                continue
            tl.markerPosition = k
            bodies, err = picked_bodies(tl.item(k).entity)
            read_errors += err
            dup_at_k[k] = duplicate_names(state_bodies(design))
            for b in bodies:
                j = None
                for jj in range(k - 1, -1, -1):
                    if any(r['name'] == b['name'] and r['comp'] == b['comp'] for r in result.get(jj, [])):
                        j = jj
                        break
                if j is None:
                    verdict, jt, jtok = 'unknown', None, None
                    seen = [st[b['comp'] + '/' + b['name']][0] for p, st in state.items()
                            if p <= k and (b['comp'] + '/' + b['name']) in st]
                    state_distinct = len(set(seen))
                else:
                    jtok = next(r['tok'] for r in result[j] if r['name'] == b['name'] and r['comp'] == b['comp'])
                    verdict, jt = ('match' if jtok == b['tok'] else 'changed'), kinds[j]
                cases.append({'state_distinct_tokens': state_distinct if j is None else None, 'k': k, 'ktype': kinds[k], 'j': j, 'jtype': jt, 'body': b['name'], 'comp': b['comp'],
                              'verdict': verdict, 'T': b['tok'], 'Tj': jtok, 'proxy_k': b['proxy'], 'proxy_tok': b['proxy_tok']})
        print(json.dumps({'phase_b_s': round(time.perf_counter() - t0, 2), 'picked_items': len(dup_at_k),
                          'picked_body_cases': len(cases), 'pick_read_errors': read_errors}))
        summary = {}
        for c in cases:
            for key in (('by_k', c['ktype']), ('by_j', c['jtype'])):
                row = summary.setdefault(key[0], {}).setdefault(str(key[1]), {'match': 0, 'changed': 0, 'unknown': 0})
                row[c['verdict']] += 1
        total = {v: sum(1 for c in cases if c['verdict'] == v) for v in ('match', 'changed', 'unknown')}
        print(json.dumps({'total': total, 'proxy_picks': sum(1 for c in cases if c['proxy_k']),
                          'proxy_token_differs_from_native': sum(1 for c in cases if c['proxy_k'] and c['proxy_tok'] != c['T']),
                          'summary': summary}))
        odd = [c for c in cases if c['verdict'] != 'match']
        for c in odd[:cfg.get('list_max', 60)]:
            print(json.dumps(c))
        print(json.dumps({'duplicate_name_groups': {
            'positions_after_each_item_with_duplicates': sum(1 for v in dup_positions.values() if v),
            'max_groups_at_one_position': max(dup_positions.values()),
            'picked_item_positions_with_duplicates': sum(1 for v in dup_at_k.values() if v),
            'max_groups_at_picked_position': max(dup_at_k.values())}}))
        with open(cfg['out_path'], 'w') as fh:
            json.dump({'state': state, 'result': result, 'cases': cases, 'dup_positions': dup_positions, 'dup_at_k': dup_at_k}, fh)
    finally:
        tl.markerPosition = start
        print(json.dumps({'marker_start': start, 'marker_now': tl.markerPosition,
                          'marker_restored': tl.markerPosition == start,
                          'isModified': design.parentDocument.isModified,
                          'total_s': round(time.perf_counter() - t_start, 2)}))
