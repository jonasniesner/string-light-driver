# Unused XIAO underside pads keep Seeed's footprint (mask + paste, Jonas 2026-12-08); BAT_P's diagonal ran 0.18 mm from
# pad 44 (NFC1): corner moved so it stays >= 0.35 mm from pads 44/45.
DEL = [('BAT_P', [(18.45, 10.66), (21.45, 13.66)]), ('BAT_P', [(15.41, 10.66), (18.45, 10.66)])]
ADD = [('t', 'BAT_P', 'F', [(15.41, 10.66), (20.0, 10.66), (20.6, 11.26), (20.6, 12.4), (21.45, 13.25), (21.45, 13.66)], 0.4)]   # clear of IMON_A via (21.8, 11.8)
