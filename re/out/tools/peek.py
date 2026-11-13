import sys
# peek.py BIN BASE what...   what: text:START-END  | hex:START-END | basic
d=open(sys.argv[1],'rb').read(); base=int(sys.argv[2],16)
def pet(b):
    if b==13: return '\n'
    if 32<=b<127: return chr(b)
    return '<%02X>'%b
for w in sys.argv[3:]:
    k,_,r=w.partition(':')
    if k=='basic':
        p=base
        while True:
            nx=d[p-base]|d[p-base+1]<<8
            print(hex(p),'next',hex(nx),'line',d[p-base+2]|d[p-base+3]<<8)
            if nx==0 or nx<p: break
            p=nx
        print('basic end ->', hex(p+2))
    else:
        s,e=[int(x,16) for x in r.split('-')]
        if k=='text': print(''.join(pet(b) for b in d[s-base:e-base+1]))
        else:
            for a in range(s,e+1,16):
                row=d[a-base:min(a-base+16,e-base+1)]
                print('%04X: '%a+' '.join('%02X'%x for x in row))
