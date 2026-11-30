import numpy as np, scipy.signal as sg, scipy.io.wavfile as wf
SR=48000; T=76.0; N=int(SR*T); BPM=120; B=60/BPM
rng=np.random.default_rng(7)
def buf(): return np.zeros(N)
def add(dst,sig,t,g=1.0):
    i=int(t*SR);
    if i>=N: return
    n=min(len(sig),N-i); dst[i:i+n]+=sig[:n]*g
def lp(x,f,o=2): b,a=sg.butter(o,f/(SR/2),'low'); return sg.lfilter(b,a,x)
def hp(x,f,o=2): b,a=sg.butter(o,f/(SR/2),'high'); return sg.lfilter(b,a,x)
def bp(x,f1,f2,o=2): b,a=sg.butter(o,[f1/(SR/2),f2/(SR/2)],'band'); return sg.lfilter(b,a,x)
def tt(d): return np.arange(int(d*SR))/SR
def saw(f,d,det=0): t=tt(d); return 2*((t*f*(1+det))%1)-1
def env(d,a=.005,dec=.2,s=0.0,r=.05):
    t=tt(d); e=np.minimum(1,t/max(a,1e-4)); e*=s+(1-s)*np.exp(-np.maximum(0,t-a)/dec)
    rel=np.clip((d-t)/r,0,1); return e*rel
def kick(g=1.0,dur=.45,f0=160,f1=42):
    t=tt(dur); f=f1+(f0-f1)*np.exp(-t*28); ph=2*np.pi*np.cumsum(f)/SR
    s=np.sin(ph)*np.exp(-t*7.5); s[:300]+=rng.normal(0,.4,300)*np.linspace(1,0,300); return np.tanh(s*1.6)*g
def clap(): n=rng.normal(0,1,int(.25*SR)); e=env(.25,.001,.07); return bp(n,900,3500)*e*1.2
def hat(op=False): d=.18 if op else .05; n=rng.normal(0,1,int(d*SR)); return hp(n,7000)*env(d,.001,.06 if op else .015)*.5
def boom(g=1.0):
    s=kick(1,1.6,120,30); t=tt(1.6); n=lp(rng.normal(0,1,len(t)),900)*np.exp(-t*3)*.6
    return (s+n)*g
def whoosh(d=1.0,up=True):
    n=rng.normal(0,1,int(d*SR)); t=tt(d); x=t/d if up else 1-t/d
    out=np.zeros_like(n);
    # sweeping bandpass via chunks
    ch=1024
    for i in range(0,len(n),ch):
        f=300+6000*(x[i]**2); seg=n[max(0,i-2048):i+ch]
        y=bp(seg,f*.7,min(f*1.4,20000))[-len(n[i:i+ch]):]; out[i:i+ch]=y
    e=(x**2.2) if up else (1-t/d)**1.5
    return out*e*.9
def note(f): return f
A=[220,261.63,329.63]; F=[174.61,220,261.63]; C=[261.63,329.63,392]; G=[196,246.94,293.66]
prog=[(110,A),(87.31,F),(130.81,C),(98,G)]
def chord_at(t): return prog[int(t/(4*B))%4]

drums=buf(); bass=buf(); pad=buf(); arp=buf(); fx=buf(); clicks=buf()

# --- pad: whole piece, quieter in groove
for bar in range(int(T/(4*B))+1):
    t0=bar*4*B; r,ch=chord_at(t0+.01); d=4*B+.6
    s=sum(saw(f,d,dt) for f in ch for dt in (-.004,.004))+0.6*np.sin(2*np.pi*r*tt(d))
    s=lp(s,1400 if t0<10 else 2200)*env(d,.6,9,1,.6)*.05
    add(pad,s,t0)
# --- typing clicks
for a,bq in [(.25,1.25),(1.45,2.8)]:
    t=a
    while t<bq:
        c=hp(rng.normal(0,1,500),3000)*np.exp(-np.arange(500)/60)*.25; add(clicks,c,t); t+=.035+rng.random()*.05
# --- intro ticks
for i in range(int(3/(B/2))): add(drums,hat(),i*B/2,.35)
# glitch at 3.0
g=np.sign(rng.normal(0,1,int(.5*SR)))*np.repeat(rng.random(int(.5*SR)//200+1),200)[:int(.5*SR)]
add(fx,lp(g,5000)*env(.5,.001,.15)*.35,3.0); add(fx,kick(.8,.8,90,30),3.0)
for t in (3.7,4.1,4.5): add(fx,boom(.9),t)
add(fx,whoosh(1.2),4.6)
# logo
add(fx,whoosh(1.3),6.0); add(fx,boom(1.2),7.35)
bell=sum(np.sin(2*np.pi*f*tt(3))*np.exp(-tt(3)*1.6)/(k+1) for k,f in enumerate([880,1318.5,1760,2637]))
add(fx,bell*.12,7.35)
# --- groove sections
def groove(t0,t1,hard=False):
    nb=int(round((t1-t0)/B))
    for i in range(nb):
        t=t0+i*B
        add(drums,kick(1.0 if hard else .85),t)
        if i%2==1: add(drums,clap(),t,.5 if hard else .35)
        add(drums,hat(),t+B/2,.5);
        if hard: add(drums,hat(),t+B/4,.25); add(drums,hat(),t+3*B/4,.25)
        # bass 8ths
        r,ch=chord_at(t+.01)
        for k in range(2):
            d=B/2; s=lp(saw(r/2 if k==0 else r/2,d)+.5*saw(r/2,d,.01),700 if hard else 500)*env(d,.003,.12,.3,.03)*.32
            add(bass,s,t+k*d)
        # arp 16ths
        for k in range(4):
            tn=t+k*B/4; f=ch[(i*4+k)%3]*(2 if (i*4+k)%6<3 else 4)
            d=B/4+.15; s=(np.sin(2*np.pi*f*tt(d))+.3*np.sin(2*np.pi*2*f*tt(d)))*env(d,.002,.09)*(.07 if hard else .05)
            add(arp,s,tn); add(arp,s*.35,tn+3*B/4)  # delay echo
groove(10,32,False)
# breakdown riser into drop
add(fx,whoosh(3.8),32.2); add(fx,boom(1.0),32.85)
rs=np.sin(2*np.pi*np.cumsum(np.linspace(200,1600,int(3.5*SR)))/SR)*np.linspace(0,1,int(3.5*SR))**3*.05; add(fx,rs,32.5)
groove(36,70,True)
add(fx,boom(1.3),36.0); add(fx,boom(1.2),41.75); add(fx,whoosh(.8),41.0)
for t in (18,26,46,56,64): add(fx,whoosh(.9),t-.85,.8); add(fx,kick(.6,.6,100,35),t)
for i in range(9): add(fx,hp(rng.normal(0,1,2400),2500)*np.exp(-np.arange(2400)/400)*.25,64.35+i*.36)
# outro
add(fx,boom(1.4),70.0); add(fx,bell*.16,70.0); add(fx,bell*.1,71.6)
# sidechain on bass/pad/arp
sc=np.ones(N)
for i in range(int(round((70-10)/B))):
    t=10+i*B;
    if 32<=t<36: continue
    j=int(t*SR); L=int(.22*SR); sc[j:j+L]=np.minimum(sc[j:j+L],1-.65*np.exp(-np.arange(L)/(.07*SR)))
# reverb
ir_t=tt(2.2); ir=rng.normal(0,1,len(ir_t))*np.exp(-ir_t*2.6); ir=lp(ir,5000); ir/=np.sqrt((ir**2).sum())
wet=sg.fftconvolve(pad+arp*1.2+fx*.35,ir)[:N]*.5
mix=drums*.9+bass*sc+pad*sc*1.0+arp*sc+fx+clicks+wet
# fade end
fe=int(1.5*SR); mix[-fe:]*=np.linspace(1,0,fe)**2
mix=hp(mix,28)
mix/=np.max(np.abs(mix)); mix=np.tanh(mix*1.4)/np.tanh(1.4)*.89
st=np.stack([mix, np.roll(mix,int(.0004*SR))],1)
wf.write('music.wav',SR,(st*32767).astype(np.int16)); print('ok')
