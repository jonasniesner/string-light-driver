import pcbnew, sys
F = __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', '..', 'string-light-driver-fresh.kicad_pcb')
b=pcbnew.LoadBoard(F)
P=lambda x,y: pcbnew.VECTOR2I(pcbnew.FromMM(x+100),pcbnew.FromMM(y+100))
mm=lambda v: pcbnew.ToMM(v)-100
LAY={'F':pcbnew.F_Cu,'B':pcbnew.B_Cu,'I':pcbnew.In2_Cu}
def near(a,b): return abs(a[0]-b[0])<0.03 and abs(a[1]-b[1])<0.03
DEL_T={'SRC_BAT':[((37.9,14.6),(38.5,14.6)),((38.5,14.6),(38.8,14.3)),((38.8,14.3),(38.8,14.2)),((38.8,14.2),(39.6,13.4)),((39.6,13.4),(39.6,13.3)),((39.6,13.3),(39.7,13.2)),((39.7,13.2),(39.7,12.5)),((39.7,12.5),(40.0,12.2)),((40.0,12.2),(40.0,11.2)),((40.0,11.2),(39.0,11.2)),((39.0,11.2),(38.7,11.5)),((38.7,11.5),(38.7,14.9)),((38.7,14.9),(37.1,16.5)),((34.2,16.5),(37.1,16.5))],
 '3V3_OUT':[((34.03,19.55),(34.34,19.55)),((33.75,19.28),(34.03,19.55)),((33.75,18.83),(33.75,19.28)),((34.18,18.4),(33.75,18.83)),((35.47,18.4),(34.18,18.4)),((34.2,18.4),(35.3,18.4))],
 '/B1 Input switch/PR1':[((37.28,12.1),(38.05,12.0))]}
DEL_V={'SRC_BAT':[(40.0,11.2),(37.1,16.5)],'/B1 Input switch/PR1':[(38.05,12.0)]}
n=0
for t in list(b.GetTracks()):
    net=t.GetNetname()
    if t.Type()==pcbnew.PCB_VIA_T:
        p=(mm(t.GetPosition().x),mm(t.GetPosition().y))
        if any(near(p,q) for q in DEL_V.get(net,[])): b.Remove(t); n+=1
    else:
        s=(mm(t.GetStart().x),mm(t.GetStart().y)); e=(mm(t.GetEnd().x),mm(t.GetEnd().y))
        for a,c in DEL_T.get(net,[]):
            if (near(s,a) and near(e,c)) or (near(s,c) and near(e,a)): b.Remove(t); n+=1; break
print('deleted',n)
pcbnew.SaveBoard(F,b)
