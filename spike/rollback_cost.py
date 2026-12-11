# Fusion spike: time the timeline rollback to just before each picked feature, and the time to read its picks.
# Run through the Fusion MCP server. The module defines main(cfg); a stub calls it.
# cfg: {"types": [type names], "only": [indices] or null, "unread_extrudes": bool, "budget_s": float}
# The script never saves. It records the marker position at the start and puts it back in a finally block.
import adsk.core
import adsk.fusion
import json
import time

from spike_common import PICK_FIELDS, as_list, kind_of, process_memory_gb

ROLLBACK_PICK_FIELDS = dict(PICK_FIELDS, ExtrudeFeature=['profile'])
SLOW_ROLLBACK_S = 120


def mem_gb():
    private, peak = process_memory_gb()
    return {'private': private, 'peak_private': peak}


def capture(ent):
    # Reads what the add-in records for a pick: token, type, size, a world point and the owner body.
    t = kind_of(ent)
    out = {'t': t}
    if t == 'BRepFace':
        out.update(tok=ent.entityToken, st=int(ent.geometry.surfaceType), area=ent.area,
                   pt=ent.pointOnFace.asArray(), body=ent.body.entityToken)
    elif t == 'BRepEdge':
        ev = ent.evaluator
        _, s, e = ev.getParameterExtents()
        _, p = ev.getPointAtParameter((s + e) / 2)
        out.update(tok=ent.entityToken, ct=int(ent.geometry.curveType), len=ent.length, pt=p.asArray(),
                   body=ent.body.entityToken)
    elif t == 'BRepBody':
        out.update(tok=ent.entityToken, name=ent.name)
    elif t == 'Profile':
        out.update(loops=ent.profileLoops.count)
    elif t.endswith('FilletEdgeSet'):
        out.update(edges=[capture(x) for x in as_list(getattr(ent, 'edges', None))])
    else:
        out.update(tok=getattr(ent, 'entityToken', None))
    return out


def read_picks(ent):
    picks = []
    for f in ROLLBACK_PICK_FIELDS.get(kind_of(ent), []):
        for x in as_list(getattr(ent, f)):
            picks.append(capture(x))
    return picks


def profile_read_failure(tl, i, ent):
    # Returns a record when the profile of an extrude does not read at the end of the timeline, otherwise None.
    try:
        ent.profile
    except RuntimeError as ex:  # Fusion raises RuntimeError for a profile that cannot be read
        return {'i': i, 'name': tl.item(i).name, 'exc': type(ex).__name__, 'msg': str(ex)[:120]}
    return None


def select_items(tl, cfg, start, mem_before):
    # Returns the (index, type) pairs to time. With unread_extrudes, an extrude whose profile reads without a rollback is
    # left out and one that does not read is recorded and kept.
    want = set(cfg['types'])
    todo, unread = [], []
    for i in range(tl.count):
        ent = tl.item(i).entity
        kind = kind_of(ent)
        if kind not in want or (cfg.get('only') is not None and i not in cfg['only']):
            continue
        if kind == 'ExtrudeFeature' and cfg.get('unread_extrudes'):
            failure = profile_read_failure(tl, i, ent)
            if failure is None:
                continue
            unread.append(failure)
        todo.append((i, kind))
    print('start marker', start, 'items', len(todo), 'mem_before', json.dumps(mem_before))
    if unread:
        print(json.dumps({'unread_without_rollback': len(unread), 'first': unread[:3],
                          'exception_types': sorted(set(u['exc'] for u in unread))}))
    return todo


def time_item(tl, i, kind, cfg):
    # Rolls the marker back to just before item i, then reads its picks. Both steps are timed.
    row = {'i': i, 'type': kind, 'name': tl.item(i).name}
    t0 = time.perf_counter()
    tl.markerPosition = i
    row['roll_s'] = round(time.perf_counter() - t0, 3)
    t1 = time.perf_counter()
    try:
        picks = read_picks(tl.item(i).entity)
        row['n'] = len(picks)
        if cfg.get('sample'):
            row['sample'] = picks[0] if picks else None
    except RuntimeError as ex:  # Fusion raises RuntimeError when a pick cannot be read
        row['err'] = type(ex).__name__ + ': ' + str(ex)[:150]
    row['cap_s'] = round(time.perf_counter() - t1, 3)
    return row


def time_items(tl, todo, cfg, t_start, rows):
    # Appends one row per item to rows and returns the status: ok, budget or slow_rollback.
    for i, kind in todo:
        if time.perf_counter() - t_start > cfg.get('budget_s', 600):
            return 'budget'
        row = time_item(tl, i, kind, cfg)
        rows.append(row)
        if not cfg.get('quiet'):
            print(json.dumps(row))
        if row['roll_s'] > SLOW_ROLLBACK_S:
            return 'slow_rollback'
    return 'ok'


def time_jumps(tl, start):
    for pos in (0, tl.count // 2, 6):
        t0 = time.perf_counter()
        tl.markerPosition = pos
        t_back = time.perf_counter() - t0
        t0 = time.perf_counter()
        tl.markerPosition = start
        print(json.dumps({'jump_to': pos, 'back_s': round(t_back, 3),
                          'forward_to_start_s': round(time.perf_counter() - t0, 3)}))


def median(sorted_values):
    n = len(sorted_values)
    mid = n // 2
    return sorted_values[mid] if n % 2 else (sorted_values[mid - 1] + sorted_values[mid]) / 2


def print_type_summaries(rows):
    by = {}
    for r in rows:
        by.setdefault(r['type'], []).append(r)
    for k, v in by.items():
        rs = sorted(r['roll_s'] for r in v)
        cs = [r['cap_s'] for r in v]
        print(json.dumps({'type': k, 'n': len(v), 'roll_median_s': round(median(rs), 3), 'roll_max_s': rs[-1],
                          'roll_total_s': round(sum(rs), 3), 'cap_median_s': round(sorted(cs)[len(cs) // 2], 3),
                          'cap_total_s': round(sum(cs), 3), 'errors': sum('err' in r for r in v),
                          'items_with_no_picks': sum(1 for r in v if r.get('n') == 0)}))


def main(cfg):
    design = adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct)
    tl = design.timeline
    start = tl.markerPosition
    mod0 = design.parentDocument.isModified
    t_start = time.perf_counter()
    rows = []
    status = 'ok'
    mem_before = mem_gb()
    try:
        todo = select_items(tl, cfg, start, mem_before)
        status = time_items(tl, todo, cfg, t_start, rows)
        if cfg.get('jumps'):
            time_jumps(tl, start)
    finally:
        t0 = time.perf_counter()
        tl.markerPosition = start
        restore_s = round(time.perf_counter() - t0, 3)
        print_type_summaries(rows)
        print(json.dumps({'status': status, 'restore_s': restore_s, 'marker_start': start, 'marker_now': tl.markerPosition,
                          'marker_restored': tl.markerPosition == start, 'isModified_before': mod0,
                          'isModified_after': design.parentDocument.isModified,
                          'total_s': round(time.perf_counter() - t_start, 2), 'mem_before': mem_before,
                          'mem_after': mem_gb()}))
