# Fusion spike: time and size of a STEP export of the bodies that exist after one feature.
# Run through the Fusion MCP server. The module defines main(cfg); a stub calls it.
# cfg: {"indices": [timeline indices], "out_dir": temp folder outside the repository}
# The Fusion API exports STEP only for a Component, so the bodies are copied with TemporaryBRepManager into a scratch
# document that this script creates and closes without saving. The design under test is never saved.
# The script records the marker position at the start and puts it back in a finally block.
import adsk.core
import adsk.fusion
import json
import os
import time


def feature_bodies(ent):
    bodies = getattr(ent, 'bodies', None)
    if bodies is None:
        return []
    return [bodies.item(i) for i in range(bodies.count)]


def copy_feature_bodies(tl, brep, i):
    # Moves the marker to just after item i and copies the bodies of that feature to temporary B-reps. Also reads the
    # check data of each body, to time it. Returns the row that describes the item, with the copies in it.
    item = tl.item(i)
    kind = item.entity.objectType.split('::')[-1]
    t0 = time.perf_counter()
    tl.markerPosition = i + 1
    roll_s = time.perf_counter() - t0
    t0 = time.perf_counter()
    bodies = feature_bodies(item.entity)
    copies = [brep.copy(b) for b in bodies]
    copy_s = time.perf_counter() - t0
    faces = sum(b.faces.count for b in bodies)
    t0 = time.perf_counter()
    for b in bodies:
        bb = b.boundingBox
        _ = (b.entityToken, b.name, b.faces.count, b.edges.count, b.volume, b.area,
             bb.minPoint.asArray(), bb.maxPoint.asArray())
    capture_s = time.perf_counter() - t0
    return {'i': i, 'type': kind, 'name': item.name, 'bodies': len(bodies), 'faces': faces,
            'roll_s': round(roll_s, 3), 'copy_s': round(copy_s, 3), 'capture_s': round(capture_s, 3), 'copies': copies}


def open_scratch_design(app):
    scratch = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    sdesign = adsk.fusion.Design.cast(scratch.products.itemByProductType('DesignProductType'))
    sdesign.designType = adsk.fusion.DesignTypes.DirectDesignType
    return scratch, sdesign


def export_row(sdesign, g, out_dir):
    # Adds the copies of one item to the scratch design, exports them to STEP, then removes bodies and file.
    # Fusion raises RuntimeError when the add or the export fails; the row then holds the message in 'err'.
    sroot = sdesign.rootComponent
    row = {k: g[k] for k in ('i', 'type', 'name', 'bodies', 'faces', 'roll_s', 'copy_s', 'capture_s')}
    path = os.path.join(out_dir, 'result_%d.step' % g['i'])
    try:
        t0 = time.perf_counter()
        added = [sroot.bRepBodies.add(c) for c in g['copies']]
        row['add_s'] = round(time.perf_counter() - t0, 3)
        t0 = time.perf_counter()
        opts = sdesign.exportManager.createSTEPExportOptions(path, sroot)
        ok = sdesign.exportManager.execute(opts)
        row['step_s'] = round(time.perf_counter() - t0, 3)
        row['ok'] = bool(ok)
        row['step_kib'] = round(os.path.getsize(path) / 1024, 1) if os.path.exists(path) else None
        for b in added:
            b.deleteMe()
        if os.path.exists(path):
            os.remove(path)
    except RuntimeError as ex:
        row['err'] = type(ex).__name__ + ': ' + str(ex)[:200]
    return row


def main(cfg):
    app = adsk.core.Application.get()
    orig_doc = app.activeDocument
    design = adsk.fusion.Design.cast(app.activeProduct)
    tl = design.timeline
    start = tl.markerPosition
    out_dir = cfg['out_dir']
    os.makedirs(out_dir, exist_ok=True)
    t_start = time.perf_counter()
    brep = adsk.fusion.TemporaryBRepManager.get()
    scratch = None
    try:
        # Phase 1: the marker moves; the bodies are copied to temporary B-reps.
        gathered = [copy_feature_bodies(tl, brep, i) for i in cfg['indices']]
        tl.markerPosition = start

        # Phase 2: export each set of bodies from a scratch document.
        scratch, sdesign = open_scratch_design(app)
        for g in gathered:
            print(json.dumps(export_row(sdesign, g, out_dir)))
    finally:
        try:
            tl.markerPosition = start
        finally:
            if scratch is not None:
                scratch.close(False)
        print(json.dumps({'active_doc': app.activeDocument.name, 'same_doc': app.activeDocument == orig_doc,
                          'marker_start': start, 'marker_now': tl.markerPosition,
                          'marker_restored': tl.markerPosition == start,
                          'isModified': design.parentDocument.isModified,
                          'total_s': round(time.perf_counter() - t_start, 2)}))
