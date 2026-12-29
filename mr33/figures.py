"""Vector figures drawn only from the independently audited records."""
import csv
from html import escape
from .audit import DEST, load

BLUE='#245397'
TEAL='#007467'
RED='#ab3b24'
INK='#142b43'


class Plot:
    def __init__(self, title, sub, height=590):
        self.lines=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1020 {height}" width="1020" height="{height}" role="img">',
                    f'<title>{escape(title)}</title><desc>{escape(sub)}</desc>','<rect width="100%" height="100%" fill="white"/>']
        self.text(35,45,title,26,bold=True)
        self.text(35,76,sub,16)

    def text(self,x,y,label,size=16,color=INK,bold=False,anchor='start'):
        self.lines.append(f'<text x="{x}" y="{y}" font-family="Arial,sans-serif" font-size="{size}" '
            f'fill="{color}" font-weight="{700 if bold else 400}" text-anchor="{anchor}">{escape(str(label))}</text>')

    def bar(self,x,y,width,height,color):
        self.lines.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="2" fill="{color}"/>')

    def finish(self,path):
        with path.open('x', encoding='utf8') as out:
            out.write('\n'.join(self.lines+['</svg>']))


def progress(path,trials):
    p=Plot('01   |   Training progress across all 17 configurations',
           'Each cell is a logical round. The first uncommitted round ends the observed prefix.',756)
    for j in range(10):
        p.text(183+58*j,113,j+1,15,anchor='middle')
    for i,t in enumerate(trials):
        y=126+i*32
        n=t['completed']
        p.text(36,y+16,t['key'],16,bold=True)
        for j in range(10):
            p.bar(157+j*58,y,51,21,(TEAL if j<n else RED if j==n else '#e3e9ee'))
        label={'MR3-N2':'10   Reviewed¹','MR4-N2':'9   Leader transition','MR8-N1':'10   Resubmitted'}.get(t['key'],str(n))
        p.text(757,y+16,label,16)
    p.text(36,703,'Teal  Committed      Rust  Stopped      Gray  Unreached      ¹ Initial verifier failed on a provisional reply timeout.')
    p.text(36,730,'The restored MR8-N1 round 3 is counted once. All rows use seed 42 on one Windows host.')
    p.finish(path/'progress.svg')


def compare(path,pairs,bytes_plot):
    title='03   |   Application communication per committed round' if bytes_plot else '02   |   Completed logical rounds by recovery path'
    unit='Bytes including unsuccessful attempts. MR5-N1 has no committed denominator.' if bytes_plot else 'Ten rounds requested per arm. Right column counts forwarded N2 memberships after direct refusal.'
    p=Plot(title,unit,630)
    p.text(125,111,'N1   Direct only',16,BLUE,True)
    p.text(355,111,'N2   Direct with relay option',16,TEAL,True)
    p.text(959,111,'N2 relay bytes¹' if bytes_plot else 'N2 rescued',15,INK,True,'end')
    for i,pair in enumerate(pairs):
        y=133+i*53
        p.text(37,y+20,pair['case'],17,bold=True)
        for j,(mode,color) in enumerate([('N1',BLUE),('N2',TEAL)]):
            value=pair[mode]['bytes_per_round' if bytes_plot else 'completed']
            w=(value or 0)*610/(12000 if bytes_plot else 10)
            p.bar(125,y+j*20,w,14,color)
            label='n/a' if value is None else f'{value:,.1f}' if bytes_plot else str(value)
            p.text(134+w,y+13+j*20,label,15,color)
        x=pair['N2']
        label=f"{x['relay_body_bytes']:,}" if bytes_plot else f"{x['forwarded']} / {x['direct_failures']}" if x['direct_failures'] else 'n/a'
        p.text(935,y+22,label,17,bold=True,anchor='end')
    p.text(37,582,'¹ Two relay request legs summed over the trial, excluding replies.' if bytes_plot else
           'MR4-N2 recovered three deliveries and still stopped before its final checkpoint.')
    p.text(37,608,'No gRPC, UDP or transport headers included.' if bytes_plot else
           'MR7 disabled the relay. MR8-N1 restored the direct route on runner resubmission.')
    p.finish(path/('communication.svg' if bytes_plot else 'comparison.svg'))


def latency(path,items):
    p=Plot('04   |   Time after direct refusal for 16 committed forwards',
           'Milliseconds from DIRECT_FAILURE. Each row shows authority receipt and the later durable checkpoint.',745)
    for j in range(8):
        p.text(211+85*j,112,j*1000,13,anchor='middle')
        p.bar(211+85*j,121,1,528,'#dbe3eb')
    p.text(974,112,'Receive / save',14,bold=True,anchor='end')
    for i,x in enumerate(items):
        y=132+i*32
        a,b=[float(x[f]) for f in ['failure_to_receive_ms','renewed_ms']]
        p.text(35,y+10,x['key']+'  r'+x['logical']+'  '+x['client'],15)
        p.bar(211,y+2,b*.085,5,TEAL)
        p.bar(208+a*.085,y-3,7,15,BLUE)
        p.text(976,y+10,f'{a:.0f} / {b:.0f}',15,anchor='end')
    p.text(35,687,'Blue marker  Authority received      Teal endpoint  Checkpoint persisted',16,bold=True)
    p.text(35,717,'The clock starts after refusal. The unsuccessful MR7 relay attempt has no completion latency.')
    p.finish(path/'latency.svg')


def boundaries(path,rows):
    p=Plot('05   |   Where delivery and training diverged',
           'Observed logical boundaries on the same host. Sequence only, spacing does not represent time.',524)
    for i,(key,rid,labels) in enumerate([
        ('MR3-N2',2,['Direct refused','Reply timed out','Included once','10 / 10 rounds']),
        ('MR4-N2',10,['5 direct arrivals','Split views 3 + 2','No authorization','9 / 10 rounds']),
        ('MR7-N2',3,['Direct refused','Relay unavailable','No authorization','2 / 10 rounds']),
        ('MR8-N1',3,['Direct refused','Runner resubmits','5 retained fits','10 / 10 rounds'])]):
        group=[x for x in rows if x['key']==key and int(x['logical'])==rid]
        assert len(group)==1+(i==3) and (group[-1]['completed']=='True')==(i in [0,3])
        y=126+85*i
        p.text(35,y+14,key,17,bold=True)
        p.text(35,y+36,'Round '+str(rid),15)
        for j,label in enumerate(labels):
            x=154+212*j
            color=TEAL if j>=2 and i in [0,3] else RED if j>=2 else INK
            p.bar(x,y-6,191,53,'#eef3f7')
            p.text(x+95,y+26,label,16,color,True,'middle')
            if j!=3:
                p.text(x+201,y+26,'→',18,INK,True,'middle')
    p.text(35,480,'MR3-N2 had a provisional timeout. Durable receipts and authorized membership support its reassessment.')
    p.finish(path/'boundaries.svg')


def render(source=DEST):
    path=source/'figures'
    path.mkdir()
    pairs=load(source/'pairs.json')
    progress(path,load(source/'audit.json')['trials'])
    for bytes_plot in (False,True):
        compare(path,pairs,bytes_plot)
    with (source/'preservation.csv').open() as f:
        latency(path,[x for x in csv.DictReader(f) if x['route']=='forwarded'])
    with (source/'rounds.csv').open() as f:
        boundaries(path,list(csv.DictReader(f)))


if __name__=='__main__':
    render()
