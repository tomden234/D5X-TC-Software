"""V22 fixed row, offline Twin variant. Run python -m d5x_twin.fixed12 CACHE OUTPUT."""
import argparse
import json
from pathlib import Path
from collections import Counter
import fcl
import numpy as np
import trimesh as tm
from d5x_twin.carousel import meshes, shape
from d5x_twin.geometry import Scene
from d5x_twin.machine import Machine, default_machine_path, load_machine
from d5x_twin.kinematics import Kinematics
from d5x_twin.reach import Reachability

def layout(y=None):
    return np.array([[42*(i-5.5), (y if y is not None else -235 if i in (0,11) else -281.5), 520] for i in range(12)])

def variant(y=None):
    data = load_machine(default_machine_path().with_name("d5x_machine_v23.json")).raw
    tools = data['tools']
    for i, (x, row, z) in enumerate(layout(y)):
        if i >= len(tools):
            tools.append(dict(tools[0], index=i, name=f'T{i}', role='Duese offen'))
        tools[i]['dock'] = dict(x=float(x), y=float(row), z_tip=float(z), source='V22 study')
    return Machine(data)

feeds = dict(zip([0,1,2,3,6,7,8,9,10,11], [-206.5,-191.5,-176.5,-161.5,-146.5,146.5,161.5,176.5,191.5,206.5]))

def path(i, tip):
    t = np.linspace(0,1,33)[:,None]
    start = np.array([feeds[i],-263,1140])
    end = np.asarray(tip)+[0,-51,205]
    p = start+(end-start)*(3*t*t-2*t**3)
    p[:,2] = np.linspace(start[2],end[2],len(t))
    return p

def tube(p):
    return tm.util.concatenate([tm.creation.cylinder(radius=2,segment=[a,b],sections=12)
                                for a,b in zip(p,p[1:])])

def obj(mesh):
    return fcl.CollisionObject(shape(mesh), fcl.Transform())

def hit(a,b):
    return bool(fcl.collide(a,b,fcl.CollisionRequest(),fcl.CollisionResult()))

class Fixed12(Scene):
    def __init__(self,cache,y=None):
        super().__init__(Kinematics(variant(y)),cache,mode='full')
        self.row = layout(y)
        frame, rack, slots = [], [], [[] for _ in self.row]
        for p,m in meshes(Path(cache)):
            if p['body']!='static' or p['group'] in ('Filament','Filamentweg'):
                continue
            if p['group']!='Docks':
                frame.append(m)
            elif p['name']=='Dockleiste':
                if y is None:
                    for sign in (-1,1):
                        rack.append(tm.creation.box([42,10,50]).apply_translation([231*sign,-294,570]))
                    rack.append(m)
                    continue
                m.apply_scale([514/430,1,1])
                rack.append(m.apply_translation([0,y+281.5,0]))
            elif '_T' in p['name'] and p['name'].split('_T')[-1].isdigit():
                j=int(p['name'].split('_T')[-1])
                for i,pos in enumerate(self.row):
                    if j == (i if i<10 and i!=2 else 0):
                        slots[i].append(m.copy().apply_translation(pos-[42*(j-4.5),-281.5,520]))
        self.parts = dict(static=tm.util.concatenate(frame), rail=tm.util.concatenate(rack))
        self.parts.update({f'dock{i}':tm.util.concatenate(s) for i,s in enumerate(slots)})
        self.parts.update({f'line{i}':tube(path(i,self.row[i])) for i in feeds})
        self.objs.update({k:obj(m) for k,m in self.parts.items()})
        self.distances_default=False

    def pairs(self,with_part):
        base=super().pairs(with_part)
        return base+[(a,b) for a in self.objs if a not in self.parts and a!='shell'
                     for b in self.parts if b!='static']

    def posed_meshes(self,st,which='full'):
        return {**super().posed_meshes(st,which),**self.parts}

def inspect(cache,out):
    s=Fixed12(cache)
    reach=Reachability(s.kin)
    stats={}
    names=list(s.parts)+['shell']
    stats['fixed']=[(a,b) for i,a in enumerate(names) for b in names[i+1:]
                    if hit(s.objs[a],s.objs[b])]
    def sample(label,points):
        counts=Counter()
        examples={}
        count=bad=0
        for pt,angles,i in points:
            count+=1
            r=reach.reachable(pt,bed_angles=angles,tool=i)
            errors={q['code'] for q in r.reasons if label!='approach' or q['code']!='build_volume'}
            if r.state is not None and np.isfinite(r.state.head.zc).all():
                errors.update(p['a']+'/'+p['b'] for p in s.check(r.state)['pairs'] if not (pt[2]==0 and p['a']=='nozzle' and p['b']=='bed'))
            for e in errors:
                examples.setdefault(e,[np.round(pt,2).tolist(),angles,i])
            bad+=bool(errors)
            counts.update(errors)
        stats[label]=dict(samples=count,flagged=bad,counts=counts,examples=examples)
        out.write_text(json.dumps(stats,indent=2))
        print(label,count,bad,counts.most_common(5),flush=True)
    sample('approach',(([x,y+d,z],(0,0),i) for i,(x,y,z) in enumerate(s.row) for d in range(126)))
    sample('edge',(([r*np.cos(t),r*np.sin(t),z],(0,0),0)
             for r in (210,205,200) for z in range(0,501,10)
             for t in np.radians(range(205,336,2))))
    for a in [(0,0)]:
        sample(str(a),(([r*np.cos(t),r*np.sin(t),z],a,0)
             for z in range(500,-1,-25)
             for r in range(0,211,15)
             for t in np.radians(range(0,360,10 if r else 360))))

def viewer(cache, snapshot=None):
    """Standalone offline viewer. Left/right arrows cycle through inspection poses."""
    import vtk
    from vtk.util.numpy_support import numpy_to_vtk
    scene=Fixed12(cache)
    ren=vtk.vtkRenderer()
    ren.SetBackground(.08,.11,.14)
    window=vtk.vtkRenderWindow()
    window.AddRenderer(ren)
    window.SetSize(1200,900)
    window.SetWindowName('DTC (5X) | V22 B | 12 feste Plaetze | Offline')
    if snapshot:
        window.SetOffScreenRendering(1)
    actors={}
    for name,m in scene.posed_meshes(scene.ref).items():
        pts=vtk.vtkPoints()
        pts.SetData(numpy_to_vtk(np.asarray(m.vertices),deep=True))
        cells=vtk.vtkCellArray()
        cells.SetData(3,numpy_to_vtk(m.faces.ravel().astype(np.int64),deep=True,array_type=vtk.VTK_ID_TYPE))
        mesh=vtk.vtkPolyData()
        mesh.SetPoints(pts)
        mesh.SetPolys(cells)
        mapper=vtk.vtkPolyDataMapper()
        mapper.SetInputData(mesh)
        actor=vtk.vtkActor()
        actor.SetMapper(mapper)
        prop=actor.GetProperty()
        prop.SetColor(*((.1,.94,.87) if name.startswith('line') else
                        (1,.45,.08) if name.startswith('dock') and name not in ('dock4','dock5') else
                        (.3,.34,.39) if name=='static' else (.75,.79,.81)))
        if name=='shell':
            prop.SetOpacity(.09)
        ren.AddActor(actor)
        actors[name]=actor
    camera=ren.GetActiveCamera()
    camera.SetViewUp(0,0,1)
    camera.SetPosition(410,-1690,1060)
    camera.SetFocalPoint(0,-195,570)
    text=vtk.vtkTextActor()
    text.SetPosition(18,16)
    text.GetTextProperty().SetFontSize(18)
    ren.AddViewProp(text)
    poses=[[0,0,290],[-160.87,-134.99,0],[18.3037,-209.201,300],[54.352,-202.844,300],[-189,-256.5,520],[189,-256.5,520]]+[[x,y+40,z] for x,y,z in scene.row]
    index=0
    def update():
        st=scene.kin.state(poses[index],tool=0)
        pairs=scene.check(st)['pairs']
        for k,(R,t) in scene.transforms(st).items():
            if k not in actors:
                continue
            transform=np.eye(4)
            transform[:3,:3]=R
            transform[:3,3]=t
            matrix=vtk.vtkMatrix4x4()
            matrix.DeepCopy(transform.ravel())
            actors[k].SetUserMatrix(matrix)
        label=['Mitte','Rand / Reinigung','Rand T6','Rand T7','T1 / T0','T10 / T11']+[f'T{i} + 40 mm' for i in range(12)]
        text.SetInput('V22 B   |   Pfeiltasten: Pose   |   H: Haube   |   '+label[index]+'   |   '+
                      ', '.join(p['a']+'/'+p['b'] for p in pairs))
        ren.ResetCameraClippingRange()
        window.Render()
    def key(interactor,event):
        nonlocal index
        code=interactor.GetKeySym()
        if code in ('Right','Left'):
            index=(index+(1 if code=='Right' else -1))%len(poses)
        if code=='h':
            actors['shell'].SetVisibility(not actors['shell'].GetVisibility())
        update()
    update()
    if snapshot:
        capture=vtk.vtkWindowToImageFilter()
        capture.SetInput(window)
        capture.Update()
        png=vtk.vtkPNGWriter()
        png.SetFileName(str(snapshot))
        png.SetInputConnection(capture.GetOutputPort())
        png.Write()
    else:
        ui=vtk.vtkRenderWindowInteractor()
        ui.SetRenderWindow(window)
        ui.SetInteractorStyle(vtk.vtkInteractorStyleTrackballCamera())
        ui.AddObserver('KeyPressEvent',key)
        ui.Start()
    window.Finalize()

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('cache',type=Path)
    parser.add_argument('out',type=Path,nargs='?')
    parser.add_argument('--snapshot', type=Path)
    args=parser.parse_args()
    if args.out:
        inspect(args.cache,args.out)
    else:
        viewer(args.cache,args.snapshot)
