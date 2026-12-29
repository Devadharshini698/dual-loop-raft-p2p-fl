from pathlib import Path
import csv,json,statistics as st,sys
from html import escape
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase.pdfmetrics import stringWidth
O=Path(sys.argv[1]);F=O/'figures';F.mkdir(exist_ok=True)
t=json.loads((O/'FINAL_RESULTS.json').read_bytes())['trials'];r={a['key']:a for a in t}
def data(k):return list(csv.DictReader((O/'data'/(k+'.csv')).open()))
W,H=760,522
c=Canvas(str(O/'FINAL_FIGURES.pdf'),pagesize=(W,H),invariant=1)
c.setTitle('Application-aware recovery | Native experimental evidence, 11.8B')
c.setAuthor('Devadharshini S')
ink='#132C41';teal='#007768';blue='#315D96';gray='#465D71';warm='#A34715';soft='#DFE8EE';bg='#F1F5F7'
def box(x,y,w,h,co):
 c.setFillColor(HexColor(co));c.rect(x,H-y-h,w,h,fill=1,stroke=0)
 s.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{co}"/>')
def tx(x,y,a,size=12,col=ink,b=False,anchor='start',lim=None):
 a=str(a);font='Helvetica-Bold' if b else 'Helvetica'
 width=stringWidth(a,font,size)
 if lim:assert width<lim,(a,width,lim)
 x0=x-({'start':0,'middle':.5,'end':1}[anchor])*width
 assert x0>=0 and x0+width<W-5,(a,x0+width)
 c.setFillColor(HexColor(col));c.setFont(font,size);c.drawString(x0,H-y,a)
 s.append(f'<text x="{x}" y="{y}" fill="{col}" font-size="{size}" font-weight="{700 if b else 400}" text-anchor="{anchor}">{escape(a)}</text>')
def right(x,y,a,*args):tx(x,y,a,*args,anchor='end')
def mid(x,y,a,*args):tx(x,y,a,*args,anchor='middle')
def dot(x,y,r,co):
 c.setFillColor(HexColor(co));c.circle(x,H-y,r,fill=1,stroke=0)
 s.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{co}"/>')
def start(i,title,sub,scope):
 global s
 s=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="Helvetica,Arial,sans-serif"><title>{escape(title)}</title><desc>{escape(sub)}</desc>']
 box(0,0,W,H,'#FFFFFF');box(32,23,19,3,teal)
 tx(59,29,f'FIG. {i}    /    NATIVE FLOWER RECOVERY     11.8B',10,teal,True)
 right(728,29,scope,10,gray,True)
 tx(32,64,title,23,ink,True,lim=694);tx(32,86,sub,12,gray,lim=694)
 box(32,101,696,1,soft)
def end(name,l1,l2):
 box(32,455,696,1,soft)
 for y,a in [(479,l1),(497,l2)]:tx(32,y,a,11,gray,lim=695)
 s.append('</svg>')
 (F/(name+'.svg')).write_text('\n'.join(s),encoding='utf8')
 c.showPage()
def header(x,y,text):tx(x,y,text,10,gray,True)
def band(y):box(32,y,696,1,soft)
def track(x,y,l,w,color):
 box(x,y,l,7,soft)
 if w:box(x,y,w,7,color)
start(1,'Time to the next durable round after process exit','Five runs per failure boundary. Each point is one observation. The vertical mark shows the median.','R    /    25 TRIALS     ·     SEEDS 42-46')
for x,v in [(32,'INJECTED FAILURE'),(227,'EXIT TO DURABLE PROGRESS  /  SECONDS'),(593,'MEDIAN'),(666,'RESTART*')]:header(x,130,v)
for n in range(0,126,25):
 x=228+n*2.68;box(x,146,.6,170,soft);mid(x,334,n,10,gray)
for ix,(arm,text2) in enumerate([('C3','Client after forwarding'),('C9','Before checkpoint'),('C10','Before reconciliation')]):
 y=165+ix*62;a=[q for q in t[:25] if arm in q['key']]
 vals=sorted(x['exit_to_progress_s'] for x in a)
 tx(32,y,arm+'    5/5',13,ink,True);tx(32,y+16,text2,11,gray)
 xx=lambda v:228+v*2.68
 box(xx(vals[0]),y-1,xx(vals[-1])-xx(vals[0]),2,teal)
 for h,v in enumerate(vals):dot(xx(v),y+(h-2)*5.5,3.1,teal)
 box(xx(vals[2])-1,y-16,2,32,ink)
 right(638,y+5,f'{vals[2]:.3f}',13,ink,True)
 right(722,y+5,f"{st.median(x['restart_to_progress_s'] for x in a):.3f}",13,blue,True)
band(350)
tx(32,375,'Healthy references',13,ink,True);tx(207,375,'N0    5/5 complete',13,teal,True);tx(375,375,'N2    4/5 complete',13,warm,True)
tx(32,401,'The healthy N2 run at seed 43 timed out after one round. It remains in the denominator.',12,gray)
tx(32,423,'All 15 interrupted runs used runner-managed resubmission. Each finished five rounds.',12,gray)
end('01_recovery','* Median seconds from the replacement recovery marker to the first new checkpoint. The two clocks start at different events.','The exit interval includes orchestration and waiting. These measurements do not isolate Raft election latency.')
start(2,'How many rounds survived each delivery schedule?','Each bar spans ten scheduled rounds. Numbers show durable checkpoints, including partial and zero progress.','M    /    8 PAIRS + N0     ·     SEED 42')
header(32,123,'SCHEDULE');header(264,123,'N1    DIRECT ONLY');header(491,123,'N2    RELAY ENABLED')
for i,n in enumerate(['Healthy','One refusal','Alternating','Consecutive','Rotating client','Two clients','Both routes down','Restoration']):
 y=149+32*i;tx(32,y,'MR'+str(i+1),11,gray,True);tx(81,y,n,12,ink)
 for a,x,col in [(1,264,blue),(2,491,teal)]:
  q=r[f'MR{i+1}-N{a}']['completed']
  track(x,y-8,165,16.5*q,col)
  tx(x+176,y,str(q)+('*' if i==2 and a==2 else ''),12,warm if i in (2,3) and a==2 else col,True)
band(389)
tx(32,414,'Completed rounds',13,ink,True);tx(264,414,'29 / 80',15,blue,True);tx(491,414,'71 / 80',15,teal,True)
tx(32,438,'Full schedules',12,ink,True);tx(264,438,'2 / 8',12,blue,True);tx(491,438,'6 / 8',12,teal,True)
end('02_forwarding','* MR3-N2 completed on reassessment after a provisional timeout. MR4-N2 stopped at round nine after divergent leader views.','The separate N0 control reached 10/10. Direct refusals led to 16 durable forwards across 17 observed N2 exposures.')
start(3,'Extra traffic reflects both forwarding and additional work','Application frames only. Each pair shares a schedule. The bars include traffic from incomplete rounds.','M    /    16 ADAPTER RUNS     ·     SEED 42')
header(32,124,'PAIR');header(120,124,'BYTES SENT   /   SCALE 0 TO 80,000');header(554,124,'N1 BYTES');header(650,124,'N2 BYTES')
for i in range(8):
 y=152+i*31;tx(32,y,'MR'+str(i+1),12,ink,True)
 for a,col in ((1,blue),(2,teal)):
  z=r[f'MR{i+1}-N{a}']['frame_bytes'];track(120,y-13+(a-1)*10,390,z*390/80000,col)
  right(610+(a-1)*104,y,f'{z:,}',12,col,True)
band(390)
tx(32,413,'Total application bytes',13,ink,True);right(610,413,'238,519',14,blue,True);right(714,413,'540,626',14,teal,True)
tx(32,438,'Matched cost per update',12,ink,True);tx(218,438,'1,448 direct    /    2,511 forwarded    /    +1,063 bytes',12,teal,True)
end('03_communication','Sixteen matched deliveries added 17,008 bytes. The total difference of 302,107 bytes also reflects 42 additional rounds.','Raft, Flower control traffic and network headers fall outside the frame counter. No transport savings claim follows.')
start(4,'Leader replacement and quorum restoration','The clock starts at observed process exit. The times below refer to the targeted logical round.','X    /    7 CONTROLS     ·     SEED 42')
header(32,125,'CASE');header(210,125,'ELAPSED TIME  /  MILLISECONDS');header(537,125,'ELECTED');header(630,125,'CHECKPOINT')
for i in range(0,701,175):
 x=210+.42*i;box(x,144,.7,276,soft);mid(x,438,i,10,gray)
ll={x['id'][2:]:x for x in data('leadership')}
for i,k in enumerate(['L1','C11','C12','L3','CF3','L2','CF6']):
 y=163+39*i;row=ll[k]
 tx(32,y+4,k,12,ink,True)
 tx(82,y+4,dict(before='Pre-proposal',append='After append',commit='After commit',**{'quorum loss':'Quorum lost'})[row['trigger']],11,gray)
 cp=int(float(row['target_checkpoint_ms']));w=row['election_ms']
 box(210,y-1,cp*.42,2,soft);dot(210+cp*.42,y,4.5,teal)
 if w:box(207+.42*float(w),y-4,8,8,blue)
 right(585,y+4,int(float(w)) if w else 'Same term',11,blue,True)
 right(710,y+4,str(cp)+('*' if k=='C12' else ''),12,teal,True)
end('04_leadership','* C12 had prior authorization. Its checkpoint preceded the new election. The 31 ms interval does not measure failover.','Squares mark a new election. Circles mark a durable checkpoint. L2 and CF6 restored a majority without a new election.')
start(5,'Duplicate delivery, replay and combined faults','Each cell represents one scheduled round. A filled cell denotes a durable model checkpoint.','X    /    SELECTED BOUNDARIES     ·     SEED 42')
header(32,125,'CASE');header(147,125,'OBSERVATION');header(554,125,'ROUNDS');header(676,125,'ACKS')
for i,(label,desc,k) in enumerate([
 ('D1, D2, D3','Two arrival paths, one membership per identity','D1'),
 ('D4, D5, D6','Late arrivals declined at three boundaries','D4'),
 ('D8','Restart and redelivery, same logical update','D8'),
 ('D9','Conflicting payload declined','D9'),
 ('D10, D11, D12','Prior round, session or base declined','D10'),
 ('C14 / D7','Restart and delayed replay, one execution','C14'),
 ('C4 / CF2','Relay died before forwarding, safe stop','C4'),
 ('CF3','Forward and leader loss','CF3'),
 ('CF5','Lost receipt and duplicate, later reconciled','CF5'),
 ('CF6','Two refusals and loss of majority','CF6')]):
 y=151+30.4*i;n=r[k]['completed'];tx(32,y,label,11,ink,True)
 tx(147,y,desc,11.5,gray)
 for m in range(5):box(554+m*19,y-10,15,10,teal if m<n else soft)
 right(710,y,r[k]['acknowledged'],12,warm if n<5 else teal,True)
end('05_replay_combined','For grouped cases, counts apply to each run separately. C4 retained five pending contributions. Its later rounds never completed.','CF1 and CF4 reuse C3 and C9 in the recovery cohort. No duplicate or unauthorized durable application was observed.')
c.save()
