import numpy as np
from d5x_twin.fixed12 import layout, variant, path, feeds, load_machine

def test_independent():
    m=variant()
    assert len(m.raw['tools'])==12
    assert len(load_machine().raw['tools'])==8   # the study itself starts from the V23 file
    assert set(feeds)==set(range(12))-{4,5}
    assert [t['index'] for t in m.raw['tools']]==list(range(12))

def test_geometry():
    row=layout()
    assert np.all(np.diff(row[:,0])==42)
    assert np.all(row[1:11,1]==-281.5)
    assert np.all(row[[0,11],1]==-235)
    for i in feeds:
        p=path(i,row[i])
        assert np.allclose(p[-1],row[i]+[0,-51,205])
        assert np.all(np.diff(p[:,2])<0)
