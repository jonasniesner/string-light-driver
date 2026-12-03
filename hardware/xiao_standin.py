#!/usr/bin/env python3
"""Write lib/3d/XIAO_nRF54LM20A_standin.wrl: a generic stand-in for the XIAO module in renders and the GLB (dark
blue PCB, metal shield, USB-C receptacle, IPEX connector). Seeed's own 3D model is not used in published outputs.
Footprint coordinates (USB-C at +X); VRML units are 0.1 inch (2.54 mm) as KiCad expects."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'lib', '3d', 'XIAO_nRF54LM20A_standin.wrl')
U = 2.54


def box(x0, x1, y0, y1, z0, z1, rgb, spec=0.2):
    cx, cy, cz = (x0 + x1) / 2 / U, -(y0 + y1) / 2 / U, (z0 + z1) / 2 / U
    return ('Transform { translation %.4f %.4f %.4f children [ Shape { appearance Appearance { material Material { '
            'diffuseColor %.3f %.3f %.3f specularColor %.2f %.2f %.2f shininess 0.3 } } geometry Box { size %.4f %.4f %.4f } } ] }\n'
            % (cx, cy, cz, rgb[0], rgb[1], rgb[2], spec, spec, spec, abs(x1 - x0) / U, abs(y1 - y0) / U, abs(z1 - z0) / U))


parts = [
    box(-10.475, 10.48, -8.89, 8.89, 0.0, 1.0, (0.08, 0.10, 0.22)),          # module PCB
    box(-6.5, 5.8, -6.6, 6.6, 1.0, 1.85, (0.72, 0.72, 0.74), 0.6),          # RF shield / SoC area
    box(7.2, 12.0, -4.47, 4.47, 1.0, 4.2, (0.80, 0.80, 0.82), 0.7),         # USB-C receptacle (overhangs +X)
    box(-9.9, -7.9, -1.6, 0.4, 1.0, 1.9, (0.85, 0.75, 0.35), 0.6),          # IPEX4 connector
    box(7.6, 9.6, 5.5, 7.2, 1.0, 1.55, (0.25, 0.25, 0.25)),                 # buttons
    box(7.6, 9.6, -7.2, -5.5, 1.0, 1.55, (0.25, 0.25, 0.25)),
]
os.makedirs(os.path.dirname(OUT), exist_ok=True)
open(OUT, 'w').write('#VRML V2.0 utf8\n' + ''.join(parts))
print('wrote', OUT)
