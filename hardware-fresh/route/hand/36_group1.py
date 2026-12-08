# Opus layout review (2026-12-08): (a) GND vias of C4a / C18 on U1's side, so the input / output hot loops close
# short; the old vias move 0.25 mm down to keep 0.5 mm hole to hole. (b) U1's GND tracks to the two 0.2 mm vias
# 0.25 -> 0.35 mm. (c) SRC_BAT: one via instead of two inside the VIN_BB island on In2 (pinch 0.35 -> ~1.2 mm).
#   python3 ed.py 36_group1.py del ; python3 ed.py 36_group1.py add
G = 'GND'; S = 'SRC_BAT'
DEL = [('via', G, (37.25, 3.55)), ('via', G, (42.75, 3.5)),
       (G, [(39.35, 6.85), (40.0, 6.6), (40.65, 6.85)]),
       ('via', S, (32.9, 15.27)), (S, [(32.9, 16.1), (32.9, 15.27)]), (S, [(32.9, 16.1), (33.2, 15.8), (33.49, 15.8)])]
ADD = [('v', G, (37.85, 3.75)), ('t', G, 'F', [(37.25, 4.525), (37.85, 3.75)], 0.5),
       ('v', G, (37.15, 3.3)), ('t', G, 'F', [(37.25, 3.55), (37.15, 3.3)], 0.5),
       ('v', G, (42.15, 3.75)), ('t', G, 'F', [(42.75, 4.525), (42.15, 3.75)], 0.5),
       ('v', G, (42.85, 3.3)), ('t', G, 'F', [(42.75, 3.5), (42.85, 3.3)], 0.5),
       ('t', G, 'F', [(39.35, 6.85), (40.0, 6.6), (40.65, 6.85)], 0.35),
       ('t', S, 'B', [(32.9, 16.1), (33.2, 15.8), (33.7, 15.8)], 0.2)]
