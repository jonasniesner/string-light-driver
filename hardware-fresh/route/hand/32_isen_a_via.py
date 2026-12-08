# After 29 (R16 0.4 mm up): the ISEN_A via (42.74, 18.55) clipped R16 pad 1. Move it 0.35 mm up onto the In2 lane.
N = '/C String driver/ISEN_A'
DEL = [('via', N, (42.74, 18.55)), (N, [(43.1, 18.2), (42.74, 18.55)])]
ADD = [('v', N, (42.74, 18.2)), ('t', N, 'I', [(43.1, 18.2), (42.74, 18.2)], 0.2), ('t', N, 'F', [(42.74, 18.2), (42.74, 18.55)], 0.6)]
