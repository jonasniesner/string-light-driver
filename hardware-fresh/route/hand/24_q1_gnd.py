# Fable: Q1 (reverse-battery FET) source needs 3-4 GND vias. Clear In2/B under Q1:
# 3V3_OUT In2 jog moves left of Q1; BAT_P's B link to TP10 is re-routed by autofix (keep-out added there).
V3 = '3V3_OUT'
DEL = [(V3, [(31.6, 11.9), (30.5, 13.0)]), (V3, [(30.5, 13.0), (30.5, 15.1)]), (V3, [(30.5, 15.1), (31.6, 16.2)]),
       ('BAT_P', [(33.0, 12.84), (31.19, 14.66)]), ('BAT_P', [(33.0, 12.0), (33.0, 12.84)]), ('via', 'BAT_P', (31.19, 14.66)),
       ('BAT_P', [(31.19, 14.89), (31.19, 14.66)]), ('BAT_P', [(31.29, 15.0), (31.19, 14.89)]), ('BAT_P', [(32.17, 15.0), (31.29, 15.0)])]
ADD = [('t', V3, 'I', [(31.6, 11.9), (29.9, 13.6), (29.9, 14.5), (31.6, 16.2)], 0.2)]
