import subprocess,struct,re
def sh(*a): return subprocess.run(a,capture_output=True,text=True,errors='replace',stdin=subprocess.DEVNULL)
T={'gdb':['gdb','-q','-nx','-batch'],'npk':['build/npkdebug','-q','-nx','-batch']}
for n,t in T.items(): sh(*t,'-ex','break main','-ex','run','-ex',f'generate-core-file c.{n}','build/programs/values')
def notes(p):
    b=bytearray(open(p,'rb').read()); ph=struct.unpack_from('<Q',b,32)[0]; out=[]
    for i in range(struct.unpack_from('<H',b,56)[0]):
        kind,_,off,_,_,size=struct.unpack_from('<IIQQQQ',b,ph+i*56)
        if kind!=4: continue
        at=off
        while at<off+size:
            n,d,k=struct.unpack_from('<III',b,at); body=at+12+((n+3)&~3); out.append((k,body,d,at)); at=body+((d+3)&~3)
    return b,out
def ask(p):
    r=[]
    for n,t in T.items():
        o=sh(*t,'-ex','print/x $k1','-ex','print/x $ymm3.v2_int128','-ex','print/x $pkru','-ex','info registers pl3_ssp','build/programs/values',p); x=(o.stdout+o.stderr)
        r.append(n+': '+' | '.join(l[:70] for l in x.split('\n') if re.match(r'\$|Inval|warning|pl3',l)))
    return '\n      '.join(r)
for n in T:
    b,l=notes(f'c.{n}'); print('==',n,' '.join(f'{k:x}:{d}' for k,_,d,_ in l))
    for k,body,d,at in l:
        if k==0x202: print('   xstate size',d,'mask %x'%struct.unpack_from('<Q',b,body+464)[0],'has %x'%struct.unpack_from('<Q',b,body+512)[0])
        if k==0x204: print('   shadow',b[body:body+d].hex())
    print('     ',ask(f'c.{n}'))
b,l=notes('c.npk'); k,body,d,at=next(x for x in l if x[0]==0x202)
for mask in (0x2e7,0xe7,0x2ff,7,0x207):
    c=bytearray(b); struct.pack_into('<Q',c,body+464,mask); open('c.x','wb').write(c); print('-- mask %x'%mask,ask('c.x').split('\n')[0])
