# ed.py spec.py : spec defines DEL (list of (net, pts) polylines or ('via',net,pt)) and ADD (list of ('t',net,L,pts[,w]) / ('v',net,pt))
import pcbnew, sys, subprocess
F = __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', '..', 'string-light-driver-fresh.kicad_pcb')
ns={}; exec(open(sys.argv[1]).read(), ns)
P=lambda x,y: pcbnew.VECTOR2I(pcbnew.FromMM(x+100),pcbnew.FromMM(y+100))
mm=lambda v: pcbnew.ToMM(v)-100
LAY={'F':pcbnew.F_Cu,'B':pcbnew.B_Cu,'I':pcbnew.In2_Cu}
near=lambda a,b: abs(a[0]-b[0])<0.03 and abs(a[1]-b[1])<0.03
b=pcbnew.LoadBoard(F)
if sys.argv[2]=='del':
    segs=[];vias=[]
    for d in ns['DEL']:
        if d[0]=='via': vias.append((d[1],d[2]))
        elif d[0]=='via1': vias.append((d[1],d[2],'unlocked-one'))
        else: segs+= [(d[0],a,c) for a,c in zip(d[1],d[1][1:])]
    n=0
    for t in list(b.GetTracks()):
        net=t.GetNetname()
        if t.Type()==pcbnew.PCB_VIA_T:
            p=(mm(t.GetPosition().x),mm(t.GetPosition().y))
            hit=[v for v in vias if v[0]==net and near(p,v[1]) and (len(v)==2 or not t.IsLocked())]
            if hit:
                b.Remove(t); n+=1
                if len(hit[0])==3: vias.remove(hit[0])
        else:
            s=(mm(t.GetStart().x),mm(t.GetStart().y)); e=(mm(t.GetEnd().x),mm(t.GetEnd().y))
            if any(net==q and ((near(s,a) and near(e,c)) or (near(s,c) and near(e,a))) for q,a,c in segs): b.Remove(t); n+=1
    print('deleted',n)
else:
    for a in ns['ADD']:
        if a[0]=='t':
            net,L,pts=a[1],a[2],a[3]; w=a[4] if len(a)>4 else 0.2
            for p,q in zip(pts,pts[1:]):
                t=pcbnew.PCB_TRACK(b); t.SetStart(P(*p)); t.SetEnd(P(*q)); t.SetWidth(pcbnew.FromMM(w)); t.SetLayer(LAY[L]); t.SetNet(b.FindNet(net)); t.SetLocked(True); b.Add(t)
        else:
            v=pcbnew.PCB_VIA(b); v.SetPosition(P(*a[2])); v.SetWidth(pcbnew.FromMM(0.6)); v.SetDrill(pcbnew.FromMM(0.3)); v.SetNet(b.FindNet(a[1])); v.SetLocked(True); b.Add(v)
    print('added',len(ns['ADD']))
pcbnew.SaveBoard(F,b)
