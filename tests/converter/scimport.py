"""What the fake session's import_step does with the bodies of the STEP data."""

import copy


def _free(session, wanted):
    name, n = wanted, 2
    while name in session.held_names:
        name, n = f"{wanted} ({n})", n + 1
    return name


def import_bodies(session, made, names, pick):
    """Add the bodies `made` to the design under `names`. The imported bodies are step:<n> while `pick` looks at them, as
    in SolidCraft. Returns the final names, with None for a body that `pick` removes."""
    if set(names) & set(session.bodies):
        raise ValueError("body names already in use")
    before = copy.deepcopy(session.bodies)
    created = ["step:%d" % n for n in range(len(made))]
    session.bodies.update(zip(created, copy.deepcopy(made)))
    try:
        chosen = pick(created, session.step_warnings) if pick else None
        if chosen is None and len(made) != len(names):
            raise ValueError("the STEP data holds %d bodies but %d names were given" % (len(made), len(names)))
    finally:
        session.bodies = before
    final = []
    for name, body in zip(names if chosen is None else chosen, made):
        if name is not None:
            name = _free(session, name)
            session.bodies[name] = copy.deepcopy(body)
        final.append(name)
    return final
