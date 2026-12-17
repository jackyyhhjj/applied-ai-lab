"""Local JSON protocol, one UTF-8 datagram per processed frame."""
import json
import numpy as np

EDGES = [(0,1),(1,2),(2,3),(3,4),(0,5),(5,6),(6,7),(7,8),(5,9),(9,10),
         (10,11),(11,12),(9,13),(13,14),(14,15),(15,16),(13,17),(17,18),(18,19),(19,20),(0,17)]

def packet(seq,timestamp,size,tracks,action,custom=""):
    obj=dict(version=1,seq=seq,captured_ns=timestamp,mirrored=True,size=size,hands=[],hand=None,
             predicted=[],custom=custom or None,action=action or None)
    for label in ('Left','Right'):
        if label not in tracks:continue
        o=tracks[label]
        pred=o.source=='prediction'
        h=o.world
        a=h[[3,6,10,14,18]]-h[[2,5,9,13,17]]
        b=h[[4,7,11,15,19]]-h[[3,6,10,14,18]]
        cos=(a*b).sum(1)/np.maximum(1e-10,np.linalg.norm(a,axis=1)*np.linalg.norm(b,axis=1))
        bend=np.degrees(np.arccos(np.clip(cos,-1,1))).round(1).tolist()
        obj['predicted' if pred else 'hands'].append(dict(
            side=label,side_score=None if pred else round(o.score,4),source=o.source,age_ms=o.age,
            status=['predicted' if pred else 'uncertain' if bad else 'estimated' for bad in o.flags],
            image=o.im.round(6).tolist(),world_m=h.round(6).tolist(),edges=EDGES,bend_deg=bend,
            pinch_ratio=round(float(o.pinch),4),pinching=bool(o.pinching),
            gesture=o.gesture or None,gesture_score=round(o.prob,4) if o.prob>0 else None))
    if obj["hands"]:obj["hand"]=obj["hands"][0]
    return json.dumps(obj,separators=(',',':'),allow_nan=False).encode()
