"""Run with Python 3.8+. No external packages needed."""
import json, socket
with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
    s.bind(('127.0.0.1',5055))
    s.settimeout(.3)
    while True:
        try:
            data,_=s.recvfrom(65535)
        except socket.timeout:
            print('Stream offline'.ljust(78),end='\r',flush=True)
            continue
        obj=json.loads(data)
        hands=obj.get('hands',[obj['hand']] if obj.get('hand') else [])
        parts=[]
        for hand in hands:
            x,y,z=hand['image'][8]
            parts.append(f"{hand['side']} {hand['gesture'] or '-'} {x:.2f},{y:.2f},{z:.2f}")
        parts.extend(h['side']+' predicted '+str(h['age_ms'])+'ms' for h in obj.get('predicted',[]))
        if obj.get('custom') or obj.get('action'): parts.append(obj.get('custom') or obj['action'])
        print((' | '.join(parts) or 'No hand').ljust(78),end='\r',flush=True)
