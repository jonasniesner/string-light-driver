# TP10 (BAT_P test pad, B side) moves onto the C2 feed so it no longer needs a B track across Q1 (24 deleted that link).
# The autorouter's 2-via detour for it was deleted by hand (all unlocked BAT_P items off F, plus F items x 32.3-39 / y 13.5-17).
DEL = []
MOVE = [('TP10', 28.82, 21.75, 0)]
ADD = [('v', 'BAT_P', (28.82, 21.75))]
