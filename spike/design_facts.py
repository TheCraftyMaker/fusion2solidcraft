# Fusion spike: facts about the design that the spike tables use. Does not move the timeline marker.
# Run through the Fusion MCP server. The module defines main(cfg); a stub calls it.
# cfg: {"out_dir": temp folder outside the repository for the whole-design STEP file}
# It reads: document state, timeline counts, unhealthy items, the components and occurrences with their body counts,
# the exception type of the extrudes whose profile does not read at the end of the timeline, the time and size of a STEP
# export of the root component, and the Fusion process memory. It never saves.
import adsk.core
import adsk.fusion
import ctypes
import ctypes.wintypes as wt
import json
import os
import time


class _PMC(ctypes.Structure):
    _fields_ = [('cb', wt.DWORD), ('PageFaultCount', wt.DWORD), ('PeakWorkingSetSize', ctypes.c_size_t),
                ('WorkingSetSize', ctypes.c_size_t), ('QuotaPeakPagedPoolUsage', ctypes.c_size_t),
                ('QuotaPagedPoolUsage', ctypes.c_size_t), ('QuotaPeakNonPagedPoolUsage', ctypes.c_size_t),
                ('QuotaNonPagedPoolUsage', ctypes.c_size_t), ('PagefileUsage', ctypes.c_size_t),
                ('PeakPagefileUsage', ctypes.c_size_t), ('PrivateUsage', ctypes.c_size_t)]


def process_memory_gb():
    # Returns (private memory, peak private memory since the process started) of the Fusion process, in GiB.
    k = ctypes.WinDLL('kernel32')
    k.GetCurrentProcess.restype = wt.HANDLE
    ps = ctypes.WinDLL('psapi')
    ps.GetProcessMemoryInfo.argtypes = [wt.HANDLE, ctypes.POINTER(_PMC), wt.DWORD]
    p = _PMC()
    p.cb = ctypes.sizeof(p)
    ps.GetProcessMemoryInfo(k.GetCurrentProcess(), ctypes.byref(p), p.cb)
    return round(p.PrivateUsage / 2**30, 3), round(p.PeakPagefileUsage / 2**30, 3)


def kind_of(ent):
    return ent.objectType.split('::')[-1] if ent else 'None'


def mem_gb():
    private, peak = process_memory_gb()
    return {'private': private, 'peak_private_since_fusion_start': peak}


def main(cfg):
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    tl = design.timeline
    start = tl.markerPosition
    doc = design.parentDocument
    print(json.dumps({'mem_start': mem_gb()}))
    print(json.dumps({'doc': doc.name, 'isSaved': doc.isSaved, 'isModified': doc.isModified, 'marker': start,
                      'timeline_count': tl.count, 'fusion': app.version}))
    kinds = {}
    unhealthy = []
    for i in range(tl.count):
        item = tl.item(i)
        ent = item.entity
        kind = kind_of(ent)
        kinds[kind] = kinds.get(kind, 0) + 1
        if item.healthState != adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState:
            unhealthy.append({'i': i, 'name': item.name, 'state': int(item.healthState),
                              'msg': (item.errorOrWarningMessage or '')[:120]})
    print(json.dumps({'items_non_sketch': tl.count - kinds.get('Sketch', 0), 'sketches': kinds.get('Sketch', 0),
                      'unhealthy': unhealthy}))
    root = design.rootComponent
    print(json.dumps({'root': root.name, 'root_bodies': root.bRepBodies.count,
                      'allComponents': [{'name': c.name, 'bodies': c.bRepBodies.count} for c in design.allComponents],
                      'occurrences': [{'name': o.name, 'component': o.component.name, 'bodies': o.component.bRepBodies.count}
                                      for o in root.allOccurrences],
                      'occurrence_timeline_items': [i for i in range(tl.count)
                                                    if tl.item(i).entity and 'Occurrence' in tl.item(i).entity.objectType]}))
    unread = []
    for i in range(tl.count):
        ent = tl.item(i).entity
        if ent and ent.objectType.endswith('ExtrudeFeature'):
            try:
                ent.profile
            except RuntimeError as ex:  # Fusion raises RuntimeError for a profile that cannot be read
                unread.append({'i': i, 'exc': type(ex).__name__, 'msg': str(ex)[:100]})
    print(json.dumps({'extrudes_with_unreadable_profile_at_end': len(unread),
                      'exception_types': sorted(set(u['exc'] for u in unread)), 'first': unread[:2]}))
    path = os.path.join(cfg['out_dir'], 'whole.step')
    os.makedirs(cfg['out_dir'], exist_ok=True)
    t0 = time.perf_counter()
    ok = design.exportManager.execute(design.exportManager.createSTEPExportOptions(path, root))
    secs = round(time.perf_counter() - t0, 2)
    mib = round(os.path.getsize(path) / 2**20, 2) if os.path.exists(path) else None
    if os.path.exists(path):
        os.remove(path)
    print(json.dumps({'whole_root_step_s': secs, 'ok': bool(ok), 'mib': mib, 'marker_now': tl.markerPosition,
                      'marker_unchanged': tl.markerPosition == start, 'isModified': doc.isModified,
                      'mem_end': mem_gb()}))
