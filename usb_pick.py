"""USB selection before profile actions (2026-12-31).

No Stick Chosen Is Not a Mistake with Traceback: First ask questions,
which stick, then apply profile to this stick.
"""
def pick(selected, identities):
    """-> (Action, value): ok|auto|ask|none"""
    if selected in identities: return ('ok', selected)
    keys=list(identities)
    if len(keys)==1: return ('auto', keys[0])
    if keys: return ('ask', keys)
    return ('none', [])
