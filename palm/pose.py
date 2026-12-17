import numpy as np
from pathlib import Path
PAIRS=np.triu_indices(21,1)
def feature(h):
    return np.linalg.norm(h[PAIRS[0]]-h[PAIRS[1]],axis=1)/max(.001,np.linalg.norm(h[0]-h[9])+np.linalg.norm(h[5]-h[17]))
class Pose:
    def __init__(self):
        with np.load(Path(__file__).with_name("pose.npz")) as data:
            self.x,self.weights,self.labels=[data[k] for k in ('x','w','labels')]
    def predict(self,h):
        diff=self.x-feature(h)
        vals=np.exp(-.32*np.einsum('ij,ij->i',diff,diff))@self.weights
        best=vals.argmax()
        return str(self.labels[best]) if vals[best]>.56 and vals[best]-np.partition(vals,-2)[-2]>.24 else ''
