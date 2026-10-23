"""Bounded ancestry check: stop at the independently verified owned supervisor."""


def has_ancestor(process,pid,created):
    seen={process.pid}
    for _ in range(32):
        parent=process.parent()
        if parent is None or parent.pid in seen:return False
        if parent.pid==pid:return abs(parent.create_time()-created)<.01
        seen.add(parent.pid);process=parent
    return False
