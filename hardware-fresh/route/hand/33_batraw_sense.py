# Fable round 2: the U4/R1 BAT_RAW sense branch ran 0.18 mm beside F1.1 and Q3.3 (a bridge bypasses the 2S cut-off).
# Now 0.2 mm wide, >= 0.45 mm from both; still crosses between F1's pads (>= 1 mm each side).
N = '/A Battery input/BAT_RAW'
DEL = [(N, [(26.54, 11.35), (24.13, 11.35)]), (N, [(24.13, 11.35), (22.22, 13.26)]), (N, [(22.22, 13.26), (22.22, 15.75)]),
       (N, [(22.22, 15.75), (24.14, 17.67)]), (N, [(24.14, 17.67), (28.25, 17.67)]), (N, [(28.25, 17.67), (28.5, 17.41)])]
ADD = [('t', N, 'F', [(26.54, 11.35), (23.3, 11.35), (22.0, 12.65), (22.0, 15.95), (23.72, 17.67), (28.25, 17.67), (28.5, 17.41)], 0.2)]
