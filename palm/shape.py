from numpy.linalg import norm

def geometry(h):
    def d(i,j): return norm(h[i]-h[j])
    def extension(i):
        return d(i,i+3)/max(1e-6,d(i,i+1)+d(i+1,i+2)+d(i+2,i+3))
    s=d(5,17)
    ext=[extension(i) for i in (5,9,13,17)]
    straight=[d(i+3,0)>1.13*d(i+1,0) for i in (5,9,13,17)]
    curled=[d(i+3,0)<1.04*d(i+1,0) for i in (5,9,13,17)]
    if all(straight) and min(ext)>.84 and d(8,20)>1.15*s and d(4,8)>.55*s:
        return 'Open_Palm'
    if all(straight[:2]) and all(curled[2:]) and d(8,12)>.40*s:
        return 'Victory'
    if all(curled) and d(4,5)<1.02*s and d(4,17)<1.62*s:
        return 'Closed_Fist'
    return ''


