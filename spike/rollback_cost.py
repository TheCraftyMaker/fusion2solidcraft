# Fusion spike: time the timeline rollback to just before each picked feature, and the time to read its picks.
# Run through the Fusion MCP server. The module defines main(cfg); a stub calls it.
# cfg: {"types": [type names], "only": [indices] or null, "unread_extrudes": bool, "budget_s": float}
# The script never saves. It records the marker position at the start and puts it back in a finally block.
import adsk.core
import adsk.fusion
import ctypes
import ctypes.wintypes as wt
import json
import statistics
import time

# Properties of each feature type that hold the entities the user picked (targets, tools, faces, edges).
ROLLBACK_PICK_FIELDS = {
    'SplitBodyFeature': ['splitBodies', 'splittingTool'], 'RemoveFeature': ['itemToRemove'],
    'CombineFeature': ['targetBody', 'toolBodies'], 'FilletFeature': ['edgeSets'], 'ShellFeature': ['inputEntities'],
    'DeleteFaceFeature': ['deletedFaces'], 'MoveFeature': ['inputEntities'], 'OffsetFacesFeature': ['inputFaces'],
    'ExtrudeFeature': ['profile'],
}


class _PMC(ctypes.Structure):
    _fields_ = [('cb', wt.DWORD), ('PageFaultCount', wt.DWORD), ('PeakWorkingSetSize', ctypes.c_size_t),
                ('WorkingSetSize', ctypes.c_size_t), ('QuotaPeakPagedPoolUsage', ctypes.c_size_t),
                ('QuotaPagedPoolUsage', ctypes.c_size_t), ('QuotaPeakNonPagedPoolUsage', ctypes.c_size_t),
                ('QuotaNonPagedPoolUsage', ctypes.c_size_t), ('PagefileUsage', ctypes.c_size_t),
                ('PeakPagefileUsage', ctypes.c_size_t), ('PrivateUsage', ctypes.c_size_t)]


def mem_gb():
    # Private memory and peak private memory since the process started, of the Fusion process, in GiB.
    k = ctypes.WinDLL('kernel32')
    k.GetCurrentProcess.restype = wt.HANDLE
    ps = ctypes.WinDLL('psapi')
    ps.GetProcessMemoryInfo.argtypes = [wt.HANDLE, ctypes.POINTER(_PMC), wt.DWORD]
    p = _PMC()
    p.cb = ctypes.sizeof(p)
    ps.GetProcessMemoryInfo(k.GetCurrentProcess(), ctypes.byref(p), p.cb)
    return {'private': round(p.PrivateUsage / 2**30, 3), 'peak_private': round(p.PeakPagefileUsage / 2**30, 3)}


def as_list(v):
    # Turns a Fusion collection (count and item), a list, an indexable object or one entity into a list.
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
        ent = tl.item(i).entity
        picks = [capture(x) for f in ROLLBACK_PICK_FIELDS.get(kind_of(ent), []) for x in as_list(getattr(ent, f))]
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
        if row['roll_s'] > 120:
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


def print_type_summaries(rows):
    by = {}
    for r in rows:
        by.setdefault(r['type'], []).append(r)
    for k, v in by.items():
        rs = sorted(r['roll_s'] for r in v)
        cs = [r['cap_s'] for r in v]
        print(json.dumps({'type': k, 'n': len(v), 'roll_median_s': round(statistics.median(rs), 3), 'roll_max_s': rs[-1],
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
