# Helpers that more than one Fusion spike script uses. The scripts import this module from the same folder, so the
# folder that holds it must be on sys.path when the Fusion MCP server runs a script.
import ctypes
import ctypes.wintypes as wt

# Properties of each feature type that hold the entities the user picked (targets, tools, faces, edges).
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
