import torch,sys
s=torch.load("models/cn25.pth",map_location='cpu',weights_only=True,mmap=True)
for k,v in s.items():
 if k.startswith(('encoder.frontend.trunk.layer2.0.','encoder.frontend.frontend3D.','encoder.embed','encoder.encoders.0.','decoder.embed','decoder.decoders.0.','ctc.')):
  print(k,list(v.shape))
print(len(s),list(s.keys())[:3])
