"""The tolerance that a STEP file states, and the faults that a coarse one causes in SolidCraft."""

import re

# Fusion states 0.01 mm. A body with shorter edges then fails SolidCraft's check, and SolidCraft refuses to cut or join it.
FINE_TOLERANCE_MM = 0.001

_FAULTY = "needs repair"
# The warnings of a sound solid: SolidCraft tells how it handled the tolerances, or that it kept only a piece of the surface
# below a spline face.
_SOUND_NOTES = ("the file states a tolerance", "lie off their faces' surfaces",
                "spline faces kept to the piece of their surface between creases")
_FAILED_TEST = re.compile(r"Sm\w+::Test #\d+")
# A trim curve of zero length, and an edge shorter than its tolerance.
_SHORT_EDGE_TESTS = {"SmEdgeuse::Test #11", "SmEdge::Test #7"}

_MILLIMETRE = re.compile(rb"#(\d+)\s*=\s*\([^;]*SI_UNIT\s*\(\s*\.MILLI\.\s*,\s*\.METRE\.\s*\)[^;]*;")
_UNCERTAINTY = re.compile(rb"(UNCERTAINTY_MEASURE_WITH_UNIT\s*\(\s*LENGTH_MEASURE\s*\(\s*)([-+\d.Ee]+)(\s*\)\s*,\s*#(\d+))")


def sound(warnings):
    """Did every solid come in whole and without a fault? A warning of an unknown kind counts as a fault."""
    return all(_FAULTY not in w and any(note in w for note in _SOUND_NOTES) for w in warnings)


def only_short_edges(warnings):
    """Is a body faulty, and does each faulty body fail only the tests that an edge shorter than the tolerance fails?
    A body with another fault stays faulty at a finer tolerance, and its import then takes much longer."""
    failed = [set(_FAILED_TEST.findall(w)) for w in warnings if _FAULTY in w]
    return bool(failed) and all(tests and tests <= _SHORT_EDGE_TESTS for tests in failed)


def at_fine_tolerance(data):
    """The STEP bytes with each coarser tolerance in millimetres set to FINE_TOLERANCE_MM, or None for a file that states
    none. The geometry stays the same."""
    millimetres = set(_MILLIMETRE.findall(data))

    def finer(match):
        if match.group(4) not in millimetres or float(match.group(2)) <= FINE_TOLERANCE_MM:
            return match.group(0)
        return match.group(1) + str(FINE_TOLERANCE_MM).encode("ascii") + match.group(3)

    changed = _UNCERTAINTY.sub(finer, data)
    return changed if changed != data else None
