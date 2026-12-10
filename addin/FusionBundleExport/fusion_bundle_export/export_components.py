"""Components, occurrences with their transforms, and the native tokens of each component's bodies.

`visible` is the light bulb of a body or occurrence. `is_visible` is the effective visibility: Fusion leaves a body out of
its STEP export when `is_visible` is false."""
from .common import iterate, matrix, native_token


def read_components(design):
    components = []
    for c in iterate(design.allComponents):
        bodies = [
            {"token": native_token(b), "name": b.name, "visible": b.isLightBulbOn, "is_visible": b.isVisible}
            for b in iterate(c.bRepBodies)
        ]
        components.append({"id": c.id, "name": c.name, "bodies": bodies})
    occurrences = []
    for o in iterate(design.rootComponent.allOccurrences):
        parent = o.assemblyContext
        occurrences.append({
            "name": o.fullPathName,
            "component": o.component.id,
            "parent": parent.fullPathName if parent else None,
            "transform": matrix(o.transform2),
            "visible": o.isLightBulbOn,
            "is_visible": o.isVisible,
        })
    return {"components": components, "occurrences": occurrences}
