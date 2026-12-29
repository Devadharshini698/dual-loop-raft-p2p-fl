"""Static SVG, using only the audited trial records."""
from html import escape
NAVY='#112c47'
BLUE='#255ea7'
TEAL='#00766c'
RED='#ac3920'
GRAY='#53697b'


class Chart:
    def __init__(self,title,sub,height):
        self.parts=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1040 {height}" width="1040" height="{height}">',
                    '<rect width="100%" height="100%" fill="white"/>']
        self.text(32,42,title,27,NAVY,'start',700)
        self.text(32,74,sub,17,GRAY)

    def text(self,x,y,s,size=17,color=NAVY,anchor='start',weight=400):
        self.parts.append(f'<text x="{x}" y="{y}" font-family="Arial,sans-serif" font-size="{size}" '
                          f'font-weight="{weight}" text-anchor="{anchor}" fill="{color}">{escape(str(s))}</text>')

    def line(self,x,y,x2,y2,c='#dbe3eb',w=1):
        self.parts.append(f'<path d="M{x},{y} L{x2},{y2}" stroke="{c}" stroke-width="{w}"/>')

    def dot(self,x,y,c):
        self.parts.append(f'<circle cx="{x}" cy="{y}" r="6" fill="{c}"/>')

    def save(self,out,name):
        with (out/(name+'.svg')).open('x',encoding='utf8') as f:
            f.write('\n'.join(self.parts+['</svg>']))


def grid(out,rows,paired):
    if paired:
        names=['N2-N0','C3-N2','C9-N2','C10-N2']
        title='Additional execution time by seed (seconds)'
        sub='Same-seed differences only. Each row has 4 valid pairs. NA indicates a missing completed N2 control.'
    else:
        names=['N0','N2','C3','C9','C10']
        title='Elapsed execution time by seed (seconds)'
        sub='25 attempts, 24 verified. The red cross marks elapsed time to failure, excluded from success means.'
    c=Chart(title,sub,170+70*len(names))
    for seed in range(42,47):
        c.text(210+176*(seed-42),116,f'Seed {seed}',17,NAVY,'middle',700)
    for i,name in enumerate(names):
        y=156+70*i
        c.text(32,y,name,18,NAVY,'start',700)
        for r in rows:
            if r.get('contrast',r.get('arm'))!=name:
                continue
            x=210+176*(r['seed']-42)
            v=r['difference_s'] if paired else r['total_s']
            bad=r.get('state')=='timeout'
            col=RED if bad else BLUE if r['version']=='V2.1' else TEAL
            label='NA' if v is None else ('× ' if bad else '')+(f'{v:+.2f}' if paired else f'{v:.2f}')
            c.text(x,y,label,19,GRAY if v is None else col,'middle',600)
            if v is not None:
                origin=x-57
                c.line(origin,y+14,x+69,y+14)
                c.line(origin,y+14,origin+v*(.85 if paired else .193),y+14,col,6)
                c.line(origin,y+8,origin,y+20,NAVY)
    c.text(32,y+60,'Blue = original V2.1    /    Teal = continuation B.1    /    N0 and N2 denote healthy configurations.',16)
    c.save(out,'paired' if paired else 'duration')


def plot(out,rows,pairs,stats):
    grid(out,rows,False)
    grid(out,pairs,True)
    c=Chart('Verification proportions with 95% Wilson intervals',
            'Shared seeds and one host limit independence. Recovery pools C3, C9 and C10. Groups overlap.',520)
    for i in range(6):
        x=196+i*106
        c.line(x,108,x,478)
        c.text(x,502,str(20*i)+'%',15,GRAY,'middle')
    for i,r in enumerate([a for a in stats if a['metric']=='verification'][:7]):
        y=130+i*54
        c.text(32,y+6,r['group'],18,NAVY,'start',700)
        c.line(196+530*r['lower95'],y,196+530*r['upper95'],y,BLUE,4)
        c.dot(196+530*r['rate'],y,TEAL)
        c.text(752,y+6,"{k}/{n}   {rate:.0%}   [{lower95:.1%}, {upper95:.1%}]".format(**r),16)
    c.save(out,'verification')
    c=Chart('Durable progression across two submissions',
            '15 recovery trials, five seeds per case. Each point is a completed checkpoint count, not a scheduled round.',405)
    for x,t in zip([300,565,850],['Before','At interruption*','After resubmission']):
        c.text(x,119,t,16,GRAY,'middle')
    for i,arm in enumerate(['C3','C9','C10']):
        y=165+i*76
        group=[r for r in rows if r['arm']==arm]
        assert len({r['progression'] for r in group})==1
        c.text(32,y+6,arm+'   n = '+str(len(group)),19,NAVY,'start',700)
        c.line(300,y,850,y,'#dbe3eb',4)
        for x,v in zip([300,565,850],group[0]['progression'].split('->')):
            c.line(x-24,y,x+24,y,TEAL if x==850 else BLUE,38)
            c.text(x,y+7,v,21,'white','middle',700)
    c.text(32,380,'* Durable state after submission 1. C3 lost a client. C9 and C10 lost the ServerApp.',16)
    c.save(out,'progression')
