"""Moves the timeline marker for the exports that need picks or results, and always puts it back."""


class RollbackGuard:
    """Context manager over a timeline. The marker returns to its first position on exit, also after an exception
    or a stop by the user."""

    def __init__(self, timeline):
        self._timeline = timeline
        self.start = None

    def __enter__(self):
        self.start = self._timeline.markerPosition
        return self

    def roll_before(self, index):
        """Puts the marker just before the item, so Fusion reports the inputs of the item."""
        self._move(index)

    def roll_after(self, index):
        """Puts the marker just after the item, so Fusion reports the result of the item."""
        self._move(index + 1)

    def _move(self, position):
        if self._timeline.markerPosition != position:
            self._timeline.markerPosition = position

    def __exit__(self, exc_type, exc, tb):
        self._move(self.start)
        return False
