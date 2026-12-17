import numpy as np
import cv2
from pathlib import Path
from tracking import PALM,state,norm

class Refiner:
    def __init__(self):
        import onnxruntime as ort
        ort.disable_telemetry_events()
        opt=ort.SessionOptions()
        opt.enable_mem_pattern=False
        opt.intra_op_num_threads=1
        self.engine=ort.InferenceSession(str(Path(__file__).with_name('hand.onnx')),opt,providers=['DmlExecutionProvider'])
        if self.engine.get_providers()[0]!='DmlExecutionProvider':raise RuntimeError('DirectML unavailable')
        self.run(np.zeros((224,224,3),np.uint8))

    def run(self,crop):
        return self.engine.run(None,{'input_1':crop[None].astype('f')/255})

    def locate(self,rgb,im):
        h,w=rgb.shape[:2]
        pts=im[:,:2]*[w,h]
        dy=pts[0]-pts[[5,9,13]].mean(0)
        dy/=max(1.,norm(dy))
        basis=np.array([[dy[1],dy[0]],[-dy[0],dy[1]]])
        local=pts@basis
        size=max(75,np.ptp(local,axis=0).max()*1.85)
        center=(local.max(0)+local.min(0))/2
        affine=np.column_stack([basis.T*224/size,112-center*224/size])
        crop=cv2.warpAffine(rgb,affine,(224,224))
        k,valid,right,xyz=self.run(crop)
        p=k.reshape(21,3).astype(float)
        p[:,:2]=(((p[:,:2]-112)*size/224+center)@basis.T)/[w,h]
        p[:,2]*=size/(224*w)
        world=xyz.reshape(21,3).astype(float)
        world[:,:2]=world[:,:2]@basis.T
        return p,world,float(valid.item()),float(right.item())

    def recover(self,rgb,tracks,tracker,t):
        for side,o in tracks.items():
            if o.source!='prediction':continue
            im,world,valid,right=self.locate(rgb,o.im)
            confidence=right if side=='Right' else 1-right
            if valid<.84 or confidence<.60 or not np.isfinite(im).all():continue
            size=max(.04,norm(o.im[0,:2]-o.im[9,:2]))
            if norm(im[PALM,:2]-o.im[PALM,:2],axis=1).mean()>size*.65:continue
            if any(norm(im[PALM,:2]-b.im[PALM,:2],axis=1).mean()<size*.43
                   for b in tracks.values() if b.source!='prediction'):continue
            new=state(tracker.hist[side],t,im,world,confidence,True)
            new.source='roi'
            new.pinching=new.pinch<.28
            tracks[side]=new
