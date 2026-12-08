import pcbnew, sys
F = __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', '..', 'string-light-driver-fresh.kicad_pcb')
b=pcbnew.LoadBoard(F)
P=lambda x,y: pcbnew.VECTOR2I(pcbnew.FromMM(x+100),pcbnew.FromMM(y+100))
mm=lambda v: pcbnew.ToMM(v)-100
LAY={'F':pcbnew.F_Cu,'B':pcbnew.B_Cu,'I':pcbnew.In2_Cu}
def near(a,b): return abs(a[0]-b[0])<0.03 and abs(a[1]-b[1])<0.03
def tr(net,L,pts,w=0.2):
    ni=b.FindNet(net)
    for a,c in zip(pts,pts[1:]):
        t=pcbnew.PCB_TRACK(b); t.SetStart(P(*a)); t.SetEnd(P(*c)); t.SetWidth(pcbnew.FromMM(w)); t.SetLayer(LAY[L]); t.SetNet(ni); t.SetLocked(True); b.Add(t)
def via(net,p):
    v=pcbnew.PCB_VIA(b); v.SetPosition(P(*p)); v.SetWidth(pcbnew.FromMM(0.6)); v.SetDrill(pcbnew.FromMM(0.3)); v.SetNet(b.FindNet(net)); v.SetLocked(True); b.Add(v)
PR='/B1 Input switch/PR1'
tr('SRC_BAT','I',[(39.0,14.6),(39.0,16.7),(38.3,17.4)])
tr('3V3_OUT','F',[(34.34,19.55),(34.9,19.55),(35.47,18.98),(35.47,18.4)])
tr(PR,'I',[(37.63,12.6),(37.0,13.23),(37.0,17.0),(36.3,17.7),(35.2,17.7),(34.6,18.3)])
tr('PWR_EN','F',[(36.26,14.6),(35.7,14.6),(35.2,14.1)]); via('PWR_EN',(35.2,14.1))
tr('PWR_EN','I',[(35.2,14.1),(35.45,14.35),(35.45,17.05)]); via('PWR_EN',(35.45,17.05))
tr('PWR_EN','F',[(35.45,17.05),(33.4,17.05),(32.86,17.6),(32.86,19.05)])
tr('PWR_EN','I',[(35.2,14.1),(35.2,12.3),(35.6,11.9),(38.3,11.9)]); via('PWR_EN',(38.3,11.9))
tr('PWR_EN','F',[(38.3,11.9),(38.3,12.5),(38.71,12.91),(39.0,12.91)])
NEWVIN=[(33.3,3.0),(38.2,3.0),(38.2,8.4),(39.9,8.4),(39.9,10.4),(34.2,10.4),(34.2,18.9),(36.2,18.9),(36.2,21.0),(32.0,21.0),(32.0,10.4),(33.3,10.4)]
for z in b.Zones():
    if z.GetNetname()=='VIN_BB' and z.GetLayer()==pcbnew.In2_Cu:
        o=z.Outline(); o.RemoveAllContours(); o.NewOutline()
        for p in NEWVIN: o.Append(P(*p))
print("saving")
pcbnew.SaveBoard(F,b)
