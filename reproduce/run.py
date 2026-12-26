"""Rebuild reviewed analyses locally. Python 3.10+ standard library only."""
import os, math, csv, json, collections, statistics, hashlib, zipfile, sys, tempfile
from collections import Counter as C
from pathlib import Path
from html import escape as esc
ROOT=Path(__file__).resolve().parent
if not __debug__: raise RuntimeError("Run without -O so all research checks are active.")
def read(s):
    with (ROOT/'inputs'/(s+'.csv')).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))
def write(s,t):
    with open(s+'.csv','w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(t[0]));w.writeheader();w.writerows(t)
def key(t):
    d={r['ID']:r for r in t};assert len(d)==len(t);return d
def prepare():
    episodes=read('episodes')
    assert len(episodes)==148 and len({r['interview_unit'] for r in episodes})==130
    raw=read('lineage');lookup=key(raw);reviewed=read('reviewed');retained=key(reviewed)
    assert len(raw)==583 and len(retained)==576 and set(retained)=={x['retained'] for x in raw}
    assert {(x['component'],x['ID']) for x in reviewed if x['component']}=={(x['ID'],x['retained']) for x in raw if x['retained']!=x['ID']}
    pre=[x for x in reviewed if x['strict105']=='1']
    ps=[x for x in reviewed if x['inclusive114']=='1']
    assert len(pre)==105 and len(ps)==114 and set(key(pre))<set(key(ps))
    assert len({x['ep'] for x in pre})==len({x['ep'] for x in ps})==57
    assert all(x[k] not in ('?','') for x in ps for k in ['role','purpose','agency','act','out','emotion','burden','relief'])
    ratings=collections.defaultdict(list); flags={}
    for r in read('reviews'):
        a,b=int(r['A']),int(r['B'])
        assert {a,b}<={0,1}
        ratings[r['round'],r['field']].append((a,b))
        if r['round']=='Supplementary' and r['field']=='Burden':
            flags[r['ID']]=('Approve' if a else 'Disapprove','Approve' if b else 'Disapprove')
    agreement=[]
    for (stage,field),pairs in ratings.items():
        n=len(pairs);p=sum(a+b for a,b in pairs)/(2*n)
        pe=2*p*(1-p);pa=sum(a==b for a,b in pairs)/n
        agreement.append(dict(Round=stage,Field=field,Pairs=n,AA=pairs.count((1,1)),AD=pairs.count((1,0)),DA=pairs.count((0,1)),DD=pairs.count((0,0)),AC1=f'{(pa-pe)/(1-pe):.4f}'))
    assert len(agreement)==13 and [x['AC1'] for x in agreement[-2:]]==['0.9524','1.0000']
    write('Validation',agreement)
    dec=read('adjudication');rules=key(dec)
    assert len(flags)==30 and len(rules)==6 and set(rules)=={i for i,v in flags.items() if 'Disapprove' in v}
    for r in dec:
        i=r['ID'];r['A'],r['B']=flags[i];assert key(pre)[i]['burden']==r['original']
    write('Adjudication_6',dec)
    def apply(x):
        i=x['ID'];before=x['burden'];after=rules[i]['final'] if i in rules else before
        return dict(x,burden_pre=before,burden=after,burden_changed=int(before!=after))
    dist=list(map(apply,reviewed));idx=key(dist)
    primary=[idx[x['ID']] for x in pre];extended=[idx[x['ID']] for x in ps]
    for n,g in [('Primary_105',primary),('Sensitivity_114',extended),('Distinct_576',dist)]:
        assert sum(x['burden_changed'] for x in g)==5
        write('Hope_Final_'+n,g)
    write('Lineage_583',[dict(x,final_unit_burden=idx[x['retained']]['burden']) for x in raw])
    write('Hope_Codebook_Final',read('codebook'))
    write('Episodes',[dict(x,primary=sum(v['ep']==x['source_id'] for v in primary),sensitivity=sum(v['ep']==x['source_id'] for v in extended)) for x in episodes])
    return [primary,extended],agreement,dec
def analyse():
 groups,agreement,dec=prepare()
 primary,extended=groups
 terms=read('conditions')
 P='Provider or partner only';B='Both sides';U='Beneficiary only'
 names=['Primary 105','Sensitivity 114']
 colors=['#69798c','#006963','#aa531c']
 pro='provider_both';own='own_both'
 metrics={};rows=[]
 def add(section,name,key,values,when=lambda x:True,sets=groups,skip=-1):
  vals=[];cells=[]
  for j,g in enumerate(sets):
   h=[x for x in g if when(x)];num=sum(x[key] in values for x in h);n=len(h)
   vals.append(100*num/n if j!=skip else None);cells.append(f'{num}/{n} ({100*num/n+1e-10:.1f}%)' if j!=skip else 'n/a')
  metrics[name]=vals
  rows.append(dict(section=section,measure=name,**dict(zip(names,cells)),sensitivity_minus_primary_pp=round(vals[1]-vals[0],2)))
 def simple(section,k,items):
  for code,label in items:add(section,label,k,[code])
 simple('1. Purpose','purpose',zip('MXB',['Maintain or restore only','New possibility only','Both purposes']))
 add('1. Purpose','Any new possibility','purpose','XB')
 add('1. Purpose','Any maintenance','purpose','MB')
 for role,lab in [(pro,'Provider-shaped'),(own,'Self-directed')]:
  add('1. Purpose','Expansion • '+lab,'purpose','XB',lambda x:x['role']==role)
 roles=[(pro,'Provider-shaped'),(own,'Self-directed'),('affected_both_relayed','Affected, relayed'),('shared_choice','Shared choice'),('separate_actors','Divided roles'),('unresolved','Unresolved choice')]
 simple('2. Role arrangement','role',roles)
 bur=['Provider or partner only','Both sides','Beneficiary only']
 simple('2. Burden','burden',zip(bur,bur))
 add('2. Burden','Provider only within provider-shaped','burden',bur[:1],lambda x:x['role']==pro)
 add('2. Burden','Beneficiary only within self-directed','burden',bur[-1:],lambda x:x['role']==own)
 pos=['DELIVERED','OPERATING','OFFERED','SAFEGUARD']
 simple('2. Relief','relief',[(k,k.title()) for k in pos])
 add('2. Relief','Any relief category','relief',pos)
 for k,t in [('NO_TRANSFER','Explicit persistence'),('INSUFFICIENT_EVIDENCE','Insufficient evidence')]:add('2. Relief',t,'relief',[k])
 add('2. Relief','Delivered with provider or shared burden','relief',['DELIVERED'],lambda x:x['burden'] in bur[:2])
 for role,lab in [(pro,'Provider-shaped'),(own,'Self-directed')]:
  for k in ['DELIVERED','OPERATING']:add('2. Relief',k.title()+' • '+lab,'relief',[k],lambda x:x['role']==role)
 for k in ['Clear','Limited','Unestablished','No archived link']:add('3. Agency',k+' agency' if k!='No archived link' else k,'agency',[k])
 for k,l in [('P','Provider'),('S','Self-directed'),('A','Affected'),('Municipal actor','Municipal actor')]:add('3. Agency','Clear • '+l,'holder',[k],lambda x:x['agency']=='Clear')
 simple('3. Reporting position','act',zip('FCRPN',['First person','Group member','Relayed action','Participation expected','Action unestablished']))
 simple('3. Outcome','out',zip('OARMN',['Expected benefit','Access or participation','Specific consequence','Shortfall or trade-off','Outcome unclear']))
 for k,l in zip('FCR',['First person','Group member','Relayed']):add('3. Outcome','Consequence • '+l,'out','R',lambda x:x['act']==k)
 add('3. Emotion','Any linked emotion','emotion','DUBL')
 simple('3. Emotion','emotion',zip('DUBLN',['Downstream','Upstream','Bidirectional','Direction unclear','No link established']))
 simple('3. Emotion','voice',[('self_report','Self only'),('relayed','Relayed only'),('relayed|self_report','Both voices')])
 write('Hope_Final_Comparison',rows)

 def fr(n,d):return f'{n}/{d} ({100*n/d:.1f}%)'
 termrows=[]
 for k in ['Provider or organizer','Separate institution','External combined','Affected people','Shared or negotiated','Rule author untraced','Reported focal entry or use','Aggregate or process proxy','Proposed or illustrative','Focal access untraced','Untraced for this restriction']:
  def count(g):
   return fr(sum((x['authority'] in ['Provider or organizer','Separate institution'] if k=='External combined' else k in (x['authority'],x.get('progression',x.get('access')))) for x in g),len(g))
  termrows.append(dict(Measure=k,Current=count(terms)))
 write('Entry_conditions',termrows)
 crossrows=[]
 for name,g in zip(names,groups):
  for var,cols in [('role',['purpose','burden','relief','out','agency']),('act',['out'])]:
   for col in cols:
    for value in sorted(set(x[var] for x in g)):
     sub=[x for x in g if x[var]==value]
     for cat in sorted(set(x[col] for x in g)):
      n=sum(x[col]==cat for x in sub)
      crossrows.append(dict(cohort=name,grouping=var,group=value,field=col,category=cat,n=n,base=len(sub),percent=round(100*n/len(sub),2)))
 write('Cross_tabs',crossrows)
 gaps=[]
 for title,a,b in [('Expansion, provider minus self','Expansion • Provider-shaped','Expansion • Self-directed'),('Delivery, self minus provider','Delivered • Self-directed','Delivered • Provider-shaped'),('Consequence, first person minus relayed','Consequence • First person','Consequence • Relayed')]:
  gaps.append(dict(Percentage_points=title,**{k:round(x-y,2) for k,x,y in zip(names,metrics[a],metrics[b])}))
 write('Gaps',gaps)
 for section,num in [('1.',1),('2. Role',2),('2. Burden',3),('3. Emotion',5)]:
  write('Table'+str(num),[x for x in rows if x['section'].startswith(section) or (num==3 and x['section']=='2. Relief')])
 write('Table4',termrows)
 write('Table7',gaps)
 t6=[]
 for title,g in zip(names,groups):
  for k in ['purpose','burden','relief','act','out','agency','emotion']:
   for cat in sorted(set(x[k] for x in g)):
    counts={label:sum(x['role']==r and x[k]==cat for x in g) for r,label in roles}
    assert sum(counts.values())==sum(x[k]==cat for x in g)
    t6.append(dict(Cohort=title,Dimension=k,Code=cat,**counts,Total=sum(counts.values())))
 write('Table6',t6)
 composition=[dict(Cohort=nm,Pathways=len(g),Interviews=len({x['ep'] for x in g}),Clear_agency=sum(x['agency']=='Clear' for x in g)) for nm,g in zip(names,groups)]
 write('Cohorts',composition)
 overlap=[]
 for label,g in zip(names,groups):
  d={x['ID'] for x in g if x['relief']=='DELIVERED'};r={x['ID'] for x in g if x['out']=='R'}
  overlap.append(dict(Cohort=label,Both=len(d&r),Delivery_only=len(d-r),Consequence_only=len(r-d),Neither=len(g)-len(d|r)))
 write('Relief_Outcome_Overlap',overlap)
 assert overlap[0]['Both']==12
 def table(data):
  return '<div class="scroll"><table><tr>'+''.join('<th>'+esc(k.replace('_',' '))+'</th>' for k in data[0])+'</tr>'+''.join('<tr>'+''.join('<td>'+esc(str(c))+'</td>' for c in r.values())+'</tr>' for r in data)+'</table></div>'
 def detail(prefix):
  return ''.join('<details open><summary>'+sec+'</summary>'+table([{k:y for k,y in r.items() if k!='section'} for r in rows if r['section']==sec])+'</details>' for sec in dict.fromkeys(r['section'] for r in rows if r['section'].startswith(prefix)))
 def chart(fn,title,note,items):
  h=126+len(items)*65
  s=f'<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{esc(title)}" width="1050" height="{h}" viewBox="0 0 1050 {h}" font-family="Arial,sans-serif"><rect width="100%" height="100%" fill="#f5f8f9"/>'
  def txt(x,y,t,size=15,color='#1a3547',w=400):return f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{w}">{esc(t)}</text>'
  cs=['#00685f','#8e421e']
  s+=txt(18,31,title,23,w=700)+txt(18,57,note)
  for i,n in enumerate(names):s+=txt(315+i*365,91,n,16,cs[i],700)
  for j,(title,k) in enumerate(items):
   y=110+65*j;s+=txt(18,y+25,title,16,w=600)
   for i,n in enumerate(metrics[k]):
    x=315+i*365;w=3.1*n
    s+=txt(x,y+17,f'{n+1e-10:.1f}%',18,cs[i],700)+f'<rect x="{x}" y="{y+25}" width="310" height="9" rx="3" fill="#dfe6e8"/><rect x="{x}" y="{y+25}" width="{w}" height="9" rx="3" fill="{cs[i]}"/>'
  s+='</svg>';Path(fn+'.svg').write_text(s);return s
 def flat(keys):return [(k,k) for k in keys]
 doc="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Whose Hope? | Final findings</title><style>
 body{margin:0;background:#edf2f4;color:#193548;font:17px/1.58 Arial}main{padding:4%;max-width:1100px;margin:auto;background:white}nav{position:sticky;top:0;text-align:center;padding:14px;background:#143546}a{color:white;padding:8px;font-size:14px}h1,h2{font: bold 32px/1.2 Georgia}h1{font-size:46px}small,h3,summary{font-weight:bold;color:#00685f}section{margin:44px 0;scroll-margin-top:70px}.scroll{overflow:auto}table{width:100%;border-collapse:collapse;font-size:14px}td,th{text-align:right;padding:9px;border-bottom:1px solid #d8e1e3}td:first-child,th:first-child{text-align:left}th{background:#eef3f4}details td:nth-child(4){font-weight:bold;color:#00685f;background:#f1f9f8}details{padding:12px 0}summary{cursor:pointer}svg{width:100%;height:auto}aside{padding:18px;border-left:4px solid #00685f;background:#eef8f6;margin:24px 0}@media print{nav{display:none}main{padding:0}svg,tr,h2{break-inside:avoid}section{break-before:page}td,th{font-size:10px;padding:5px}.scroll{overflow:visible}}
 </style><body><nav><a href="#one">RQ1</a><a href="#two">RQ2</a><a href="#three">RQ3</a><a href="#review">Validation</a><a href="#check">Checks</a></nav><main><small>WHOSE HOPE? &nbsp; / &nbsp; FINAL ANALYSIS AFTER SUPPLEMENTARY REVIEW</small>
 <h1>Who shapes the route, carries the burden and reports the outcome?</h1>
 <p>Five burden classifications changed. Provider-only responsibilities now form the largest category in the primary cohort, by three records. Shared responsibilities lead in the broader cohort. The more stable finding is that who shapes the route predicts a different pattern of recorded obligations in these accounts.</p>
 <aside><b>Reading the comparisons</b><br>The main analysis includes 105 pathways across 57 interviews. The sensitivity analysis adds nine pathways from three of those interviews. Bars share a 0 to 100% scale. Changes are percentage points computed before rounding.</aside>
 <h3>Three central contrasts in percentage points</h3>"""+table(gaps)
 doc+='''<section id="one"><small>RQ1 &nbsp; / &nbsp; VALUED FUTURES</small><h2>Provider-shaped pathways more often open new possibilities</h2><p>Expansion figures in 37 of 54 provider-shaped pathways and 13 of 33 self-directed pathways. The difference is 29.1 percentage points in the primary analysis and 29.0 in the sensitivity analysis. Supplementary review left purpose unchanged.</p>'''
 doc+=chart('Fig1_Purpose','What futures do pathways serve?','Expansion includes routes that also preserve a valued condition. The last two rows use role-specific denominators.',flat(['Maintain or restore only','New possibility only','Both purposes','Expansion • Provider-shaped','Expansion • Self-directed']))+detail('1')
 doc+='''</section><section id="two"><small>RQ2 &nbsp; / &nbsp; ORGANIZATION OF PURSUIT</small><h2>Responsibility varies with the role and the inclusion rule</h2><p>In the 105 pathways, 38 placed obligations on providers or partners alone, 32 on both sides and 35 on beneficiaries alone. All nine additional pathways in the sensitivity analysis assign obligations to both sides. Six come from one interview. No category forms a majority in either analysis.</p>'''
 doc+=chart('Fig2_Burden','Where does the account place the work?','The last two rows compare recorded obligations within the respective role group.',flat(bur)+[('Provider only • provider-led','Provider only within provider-shaped'),('Beneficiary only • own route','Beneficiary only within self-directed')])+detail('2. Role')+detail('2. Burden')
 doc+='''<h3>Reported delivery remains more frequent in self-directed accounts</h3><p>The primary analysis identifies a form of relief in 75 pathways. Eighteen describe a specific reduction or transfer. Delivery appears in 11/33 self-directed and 5/54 provider-shaped pathways. Of the 70 pathways with provider or shared burdens, 13 document delivery.</p>'''
 doc+=chart('Fig3_Relief','What kind of relief is documented?','The four evidence categories use the full cohort. Delivery by role uses the corresponding subgroup.',flat(['Delivered','Operating','Offered','Safeguard','Delivered • Provider-shaped','Delivered • Self-directed']))+detail('2. Relief')
 doc+='<h3>Authority over entry conditions</h3><p>External actors set 86 of 94 conditions across the wider register. The revised register covers 93 original IDs and 92 retained pathways. Supplementary review left these conditions unchanged.</p>'+table(termrows)
 doc+='''</section><section id="three"><small>RQ3 &nbsp; / &nbsp; NARRATED PURSUIT</small><h2>Reporting position shapes what is visible</h2><p>Specific consequences appear in 12/26 first-person accounts and 1/17 relayed accounts. The gap stays near 40 percentage points across specifications. These figures describe testimony and cannot establish a difference in actual effects. Eight of 54 provider-shaped pathways have clear agency evidence, all attributed to providers.</p>'''
 doc+=chart('Fig4_Voice','Whose account documents a consequence?','Consequence rates are conditional on reporting position. Agency and emotion use the whole cohort.',flat(['Consequence • First person','Consequence • Group member','Consequence • Relayed','Clear agency','Any linked emotion']))+detail('3')
 doc+='<h3>Delivery and consequence have different meanings</h3><p>Of 18 primary pathways with delivered relief, 12 also record a specific RQ3 consequence. Four record participation and two an expected benefit. Relief can describe a change in a particular task without tracing the final outcome for the focal beneficiary.</p>'+table(overlap)
 doc+='</section><section id="review"><small>SUPPLEMENTARY REVIEW</small><h2>Six decisions, five changes</h2>'+table([{k:r[k] for k in ['ID','original','A','B','final','reason']} for r in dec])+'''<h3>Independent ratings before adjudication</h3>'''+table(agreement)+'''<p>Two reviewers each made 60 judgments across 30 purposively selected pathways from 15 interviews. AA indicates joint approval, AD approval by A only, DA approval by B only and DD joint rejection. The coefficients use two observed response categories. Neither reviewer used the uncertainty response. Unanimous supplementary relief approval does not establish accuracy elsewhere. AC1 assesses independent judgments before adjudication. F279 had agreement on rejection but different alternatives. The researcher adjudicated all six flagged items.</p></section>'''
 doc+='<section id="check"><small>COHORTS</small><h2>Primary and sensitivity samples</h2>'+table(composition)+'<p>The sensitivity sample includes the primary sample. Seven merged pairs reduce 583 eligible records to 576 distinct pathways. The supplementary review assesses burden and relief.</p></section></main></body></html>'
 Path('Hope_Final_Findings.html').write_text(doc.replace('predicts a different pattern of','is associated with different'))
 return primary,extended

def network(G):
 eps=sorted({x['ep'] for x in G})
 ink='142F43';gray='486072';cream='FCFBF7';light='DEE5E7'
 colors=dict(M='00796F',X='375BAC',B='A45023')
 soft=dict(M='96C9BB',X='A7BCE2',B='E6B994')
 goal=dict(M='Maintain or restore',X='New possibility',B='Both purposes')
 agency={'P':'Provider','A':'Affected actor','S':'Self-directed actor','Municipal actor':'Municipal actor'}
 def txt(x,y,t,size=22,c=ink,b=False,a=0,m=1800,ang=0,serif=False):
  ops.append(['t',c,x,y,ang,size,('Georgia' if serif else 'HelveticaNeue')+('-Bold' if b else ''),t,a,m])
 def dot(pt,r,c):ops.append(['c',c,*pt,r])
 def rect(x,y,w,h,c):ops.append(['r',c,x,y,w,h])
 def line(c,w,*pts):ops.append(['l',c,w,*sum([list(p) for p in pts],[])])
 def polar(a,r):return (1080+r*math.cos(a),1060+r*math.sin(a))
 def setup():ops.clear();rect(0,0,2160,2580,cream)
 ops=[]
 A=sorted({x['ep'] for x in G if x['agency']=='Clear'})
 B=sorted(set(eps)-set(A))
 assert len(A)==15 and len(B)==42
 setup()
 teal='006C68';blue='305699';rust='AC471A'
 roles=['provider_both','own_both','affected_both_relayed','shared_choice','separate_actors','unresolved']
 from collections import Counter
 c=Counter(x['role'] for x in G)
 a=Counter({'P':0,'S':0,'A':0})
 a.update(x['holder'] for x in G if x['agency']=='Clear')
 assert [c[k] for k in roles]==[54,33,4,9,1,4] and a==Counter(P=11,S=9,A=2)
 rows=[[c[k],c[k],a[h]] for k,h in zip(roles,'PSA---')]
 totals=list(map(sum,zip(*rows)))
 assert totals==[105,105,22]
 def pt(t,r):return 1080+r*math.sin(math.radians(t)),1110-r*math.cos(math.radians(t))
 def arc(l,h,r,col,w):
  n=math.ceil(h-l)
  for i in range(n):line(col,w,pt(l+(h-l)*i/n,r),pt(l+(h-l)*(i+1)/n,r))
 def around(t,r,s,size,color=ink,lim=500):
  ang=math.radians(t)
  if math.cos(ang)<0:ang+=math.pi
  x,y=pt(t,r);txt(x-size*.35*math.sin(ang),y+size*.35*math.cos(ang),s,size,color,True,.5,lim,ang)
 lbl=['Provider','Self-directed actor','Affected actor','Shared choice','Divided roles']
 arr=[(-140,-26),(26,126),(-25,25),(127,191),(192,219)]
 angles=[(l+h)/2 for l,h in arr]
 nodes=[pt(t,535) for t in angles]
 bur=['Provider or partner only','Beneficiary only','Both sides']
 rel=['DELIVERED','OPERATING','SAFEGUARD','OFFERED','INSUFFICIENT_EVIDENCE','NO_TRANSFER']
 bc=['244A75','AC4068','E7AF45']
 rc=['007467','59BCB0','71539C','BDACDD','CBD4DA','803617']
 groups=[('burden',bur,bc,'Burden'),('relief',rel,rc,'Relief')]
 hubs=[(898,1190),(1262,1190),(1080,868)]
 log=[]
 def edge(src,dst,n,col,points):
  if not n:return
  log.append([src,dst,n])
  line(cream,2.05*n+5,*points);line(col,2.05*n,*points)
 txt(1080,86,'Who carries the burden and who receives relief?',65,ink,True,.5,2050,serif=True)
 for i,(l,h) in enumerate(arr):
  t=angles[i];q=nodes[i]
  for g,(field,keys,pal,label) in enumerate(groups):
   counts=Counter(x[field] for x in G if x['role']==roles[i])
   assert sum(counts.values())==rows[i][0]
   items=[(k,n,pal[keys.index(k)]) for k in keys if (n:=counts[k])]
   split=l+(h-l)*(.38 if i in [0,1,3] else .53)
   start,end=(l+1.3,split-1) if not g else (split+1,h-1.3)
   arc(start,end,961,'ACC2D6' if not g else '93CBBF',9)
   around((start+end)/2,913,label,34,ink,14*(end-start))
   for j,(k,n,col) in enumerate(items):
    angle=start+(end-start)*(j+.5)/len(items)
    z=pt(angle,818)
    edge(lbl[i],k,n,col,[q,pt(t+(angle-t)*.25,666),pt(angle,693),z])
    dot(z,43,cream);dot(z,39,col)
    txt(z[0],z[1]+14,str(n),39,ink if col in ['CBD4DA','BDACDD','59BCB0','E7AF45'] else 'FFFFFF',True,.5)
 for k in (0,1,2):
  for j,q in enumerate(nodes):
   n=rows[j][k];h=hubs[k]
   route=[q,h]
   if j in (0,1) and k==1-j:
    sign=1 if j==0 else -1
    route=[q,(q[0]+sign*230,875),(h[0],911),h]
   if j==2 and k<2:route=[q,(q[0]+(-1 if k==0 else 1)*260,739),(h[0],896),h]
   if j>2 and k<2:route=[q,(q[0],1430),(h[0],1460),h]
   edge(['Goals','Pathways','Agency'][k],lbl[j],n,['68ADA4','88A3D5','D96B2F'][k],route)
 for i,(x,y) in enumerate(nodes):
  n=rows[i][0];r=104*math.sqrt(n/54)
  dot((x,y),r+7,cream);dot((x,y),r,ink if i<3 else '68557D')
  txt(x,y+min(18,r*.44),str(n),min(54,r*1.34),'FFFFFF',True,.5)
  t=angles[i];w=[201,362,289,279,273][i]
  rr=535+r+41
  arc(t-w/rr*28.65,t+w/rr*28.65,rr,cream,59)
  around(t,rr,lbl[i],37,ink,w)
 for (x,y),n,col,name in zip(hubs,totals,[teal,blue,rust],['Goals','Pathways','Agency']):
  r=159*math.sqrt(n/105)
  dot((x,y),r+8,cream);dot((x,y),r,col)
  txt(x,y-(11 if n==22 else 20),name,31 if n==22 else 51,'FFFFFF',True,.5,1.78*r,serif=True)
  txt(x,y+(40 if n==22 else 70),str(n),44 if n==22 else 72,'FFFFFF',True,.5)
 line(light,3,(65,2110),(2095,2110))
 for x,title,ls,cs in [(83,'Burden',bur,bc),(790,'Relief evidence',['Delivered','Operating','Safeguard'],rc[:3]),(1460,'',['Offered','Insufficient evidence','Burden persisted'],rc[3:])]:
  txt(x,2172,title,41,ink,True)
  for j,(s,col) in enumerate(zip(ls,cs)):
   y=2234+52*j;dot((x+16,y-11),16,col);txt(x+55,y,s,35,ink)
 line(light,3,(65,2380),(2095,2380))
 d={x['ID']:x['group'] for x in read('recipient_groups')}
 assert set(d)=={x['ID'] for x in G if x['relief']=='DELIVERED'} and sorted(Counter(d.values()).values())==[5,6,7]
 txt(1080,2427,'Delivered pathways by inferred recipient     •     Service user or audience  7     •     Venture or practice  6     •     Individual pursuing own goal  5',31,ink,True,.5,2030)
 txt(1080,2470,'Line width, central and role node area, and outer numbers represent pathway counts. Read Burden and Relief separately.',30,gray,False,.5,2040)
 txt(1080,2513,'The five role groups cover 101 of 105 pathways. A role describes who shaped a pathway and may differ from the relief recipient.',31,gray,False,.5,2040)
 txt(1080,2556,'Orange links show the agency holder in all 22 pathways with clear evidence. Goals and Pathways share the same role coding.',31,gray,False,.5,2040)
 for j,key in enumerate(['Goals','Pathways','Agency']):
  assert sum(n for src,dst,n in log if src==key)==[101,101,22][j]
 for keys in [bur,rel]:assert sum(n for src,dst,n in log if dst in keys)==101
 with open('Hope_Role_Weights.csv','w',encoding='utf-8-sig',newline='') as out:
  w=csv.writer(out);w.writerow(['Source','Target','Pathway count','Link basis'])
  for src,dst,n in log:w.writerow([src,dst,n,'Agency holder' if src=='Agency' else 'Role arrangement' if src in ['Goals','Pathways'] else 'Burden' if dst in bur else 'Relief evidence'])
 return ops
def svg(ops):
    out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 2160 2580" font-family="Arial,sans-serif" role="img" aria-label="Actor roles, burden and relief">']
    for kind,c,*data in ops:
        x,y,*v=data
        if kind=='c': el=f'<circle cx="{x}" cy="{y}" r="{v[0]}" fill="#{c}"/>'
        elif kind=='r':el=f'<rect x="{x}" y="{y}" width="{v[0]}" height="{v[1]}" fill="#{c}"/>'
        elif kind=='l':
            path='M '+' '.join(map(str,data[1:3]))+(' L ' if len(data)==5 else ' C ')+' '.join(map(str,data[3:]))
            el=f'<path d="{path}" stroke="#{c}" fill="none" stroke-width="{x}" stroke-linecap="round"/>'
        else:
            rot,size,font,s,anchor,limit=v
            size=min(size,limit/max(1,len(s)*.565));weight=700 if 'Bold' in font else 400
            a={0:'start',.5:'middle',1:'end'}[anchor]
            el=f'<text transform="translate({x} {y}) rotate({math.degrees(rot)})" text-anchor="{a}" font-size="{size}" font-weight="{weight}" fill="#{c}">{esc(s)}</text>'
        out.append(el)
    return ''.join(out)+'</svg>'
def manuscript(g,s):
    def count(g,k,v):return sum(x[k]==v for x in g)
    def counts(k,vs):
        return [dict(Field=k,Code=v,Primary=count(g,k,v),Sensitivity=count(s,k,v)) for v in vs]
    write('Manuscript_2',counts('purpose','MXB')+counts('role',['provider_both','own_both','affected_both_relayed','shared_choice','separate_actors','unresolved']))
    write('Manuscript_3',[r for r in csv.DictReader(open('Table6.csv',encoding='utf-8-sig')) if r['Cohort']=='Primary 105' and r['Dimension'] in ('burden','relief')])
    write('Manuscript_4',[{'Progression':k,'Count':v} for k,v in C(x['progression'] for x in read('conditions')).items()])
    write('Manuscript_5',[dict(Action=k,**{o:sum(x['act']==k and x['out']==o for x in g) for o in 'OARMN'}) for k in 'FCRPN'])
    write('Manuscript_6',[dict(Metric=k,Primary=sum(fn(x) for x in g),Sensitivity=sum(fn(x) for x in s)) for k,fn in [('Expansion',lambda x:x['purpose']!='M'),('Maintenance',lambda x:x['purpose']!='X'),('Delivery',lambda x:x['relief']=='DELIVERED'),('Agency',lambda x:x['agency']=='Clear'),('Consequence',lambda x:x['out']=='R'),('Emotion',lambda x:x['emotion']!='N')]])
    eq=[]
    for role in ('provider_both','own_both'):
        sub=[x for x in g if x['role']==role]
        for k,fn in [('Expansion',lambda x:x['purpose']!='M'),('Delivery',lambda x:x['relief']=='DELIVERED')]:
            vals=[statistics.mean(fn(x) for x in sub if x['ep']==e) for e in sorted({x['ep'] for x in sub})]
            eq.append(dict(Role=role,Metric=k,Interviews=len(vals),Percentage=round(100*statistics.mean(vals),1)))
    assert [x['Percentage'] for x in eq]==[70.5,10.0,39.3,33.9]
    write('Equal_interview',eq)
    write('Manuscript_1',list(csv.DictReader(open('Validation.csv',encoding='utf-8-sig'))))

def printed_rows(primary, extended):
    """Calculate the cells at manuscript precision from the reviewed records."""
    def matrix(i):
        with open(f'Manuscript_{i}.csv',encoding='utf-8-sig',newline='') as f:
            return list(csv.DictReader(f))
    def rate(count,total):
        return f'{count} ({100*int(count)/total:.1f})'
    totals=[len(primary),len(extended)]
    def compared(i):
        return [[rate(r[k],n) for k,n in zip(('Primary','Sensitivity'),totals)] for r in matrix(i)]
    agreement=[]
    for r in matrix(1):
        n,aa,ad,da,dd=(int(r[k]) for k in ('Pairs','AA','AD','DA','DD'))
        p=(2*aa+ad+da)/(2*n)
        chance=2*p*(1-p)
        ac=((aa+dd)/n-chance)/(1-chance)
        agreement.append([n,aa,ad+da,dd,f'{ac:.3f}'.lstrip('0')])
    roles={r['Code']:list(r.values())[3:] for r in matrix(3)}
    burden=[roles[k] for k in ('Provider or partner only','Beneficiary only','Both sides')]
    relief=[roles[k] for k in ('DELIVERED','OPERATING','OFFERED','SAFEGUARD','NO_TRANSFER','INSUFFICIENT_EVIDENCE')]
    def sums(rows):
        return [sum(map(int,col)) for col in zip(*rows)]
    assert sums(burden)==sums(relief)
    conditions={r['Progression']:int(r['Count']) for r in matrix(4)}
    order=['Reported focal entry or use','Aggregate or process proxy','Proposed or illustrative',
           'Focal access untraced','Untraced for this restriction']
    entry=[[conditions[k],f'{100*conditions[k]/sum(conditions.values()):.1f}'] for k in order]
    outcomes=[list(r.values())[1:] for r in matrix(5)]
    outcomes.append(sums(outcomes))
    for row in outcomes:
        row.append(sum(map(int,row)))
    return [agreement,compared(2),burden+relief+[sums(burden)],entry,outcomes,compared(6)]

def actor_map():
    rows=list(csv.DictReader(open('Hope_Role_Weights.csv',encoding='utf-8-sig')))[-13:]
    D={(r['Source'],r['Target']):int(r['Pathway count']) for r in rows}
    out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 710" font-family="Arial,sans-serif" font-weight="bold" text-anchor="middle">']
    def label(x,y,s,size=25,color='#18364B'):
        out.append(f'<text x="{x}" y="{y+size*.34}" font-size="{size}" fill="{color}">{s}</text>')
    def circle(x,y,r,col):
        out.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{col}" stroke="white" stroke-width="3"/>')
    G,P,A='Goals','Pathways','Agency'
    V,S,T,H,U='Provider','Self-directed actor','Affected actor','Shared choice','Divided roles'
    centres={G:(376,422),P:(704,422),A:(540,238)}
    roles={V:(125,248),S:(955,248),T:(540,72),H:(170,628),U:(910,628)}
    colors={G:'#00766F',P:'#305EA5',A:'#AE4716'}
    paths={(G,V):(235,400,155,378),(P,S):(845,400,925,378),(G,S):(560,334,730,285),(P,V):(520,334,350,285),(G,T):(316,179,372,74),(P,T):(764,179,708,74),(G,H):(331,578,226,570),(P,U):(749,578,854,570),(G,U):(467,606,652,672),(P,H):(613,606,428,672),(A,V):(385,133,252,145),(A,S):(695,133,828,145),(A,T):(540,174,540,137)}
    for (a,b),(j,k,l,m) in paths.items():
        x,y=centres[a];u,v=roles[b]
        for col,add in [('#FFFFFF',5),(colors[a],0)]:
            out.append(f'<path d="M{x} {y} C{j} {k} {l} {m} {u} {v}" fill="none" stroke="{col}" stroke-width="{2+D[a,b]*.52+add}"/>')
    for a,(x,y) in centres.items():
     n=22 if a==A else 105
     circle(x,y,115*math.sqrt(n/105),colors[a]);label(x,y-15,a,21 if a==A else 34,'#FFFFFF');label(x,y+16 if a==A else y+32,n,30 if a==A else 43,'#FFFFFF')
    for a,(x,y) in roles.items():
     circle(x,y,29,'#16354B');label(x,y,D[G,a],25,'#FFFFFF')
     label(x,y+56 if a in [H,U] else (y-117 if a in [V,S] else y-50),a,24)
    for a,(x,y) in {V:(288,169),S:(792,169),T:(540,139)}.items():
     circle(x,y,23,colors[A]);label(x,y,D[A,a],23,'#FFFFFF')
    Path('Paper_Figure_3.svg').write_text(''.join(out)+'</svg>',encoding='utf-8')

def comparison(primary):
    """Draw horizontal bars from the reviewed pathways on the fixed typeset axes."""
    import zlib,struct
    groups=[[x for x in primary if x['role']==k] for k in ('provider_both','own_both')]
    metrics=[('burden',x) for x in ('Provider or partner only','Beneficiary only','Both sides')]+[('relief','DELIVERED')]
    counts=[[sum(r[field]==level for r in group) for group in groups] for field,level in metrics]
    totals=list(map(len,groups))
    labels=[[f'{100*n/d:.1f}%  ({n})' for n,d in zip(row,totals)] for row in counts]
    W,H=2400,1260
    axes=(ROOT/'axes.bin').read_bytes()
    pixels=bytearray(zlib.decompress(axes))
    assert len(pixels)==W*H*3
    def bar(x,y,w,h,color):
        stripe=bytes.fromhex(color)*w
        for j in range(y,y+h):
            start=(W*j+x)*3
            pixels[start:start+len(stripe)]=stripe
    for i,row in enumerate(counts):
        for j,n in enumerate(row):
            bar([720,1580][j],[342,514,686,1100][i],round(720*n/totals[j]),36,('244D72','00776B')[j])
    def chunk(name,data):
        return struct.pack('>I',len(data))+name+data+struct.pack('>I',zlib.crc32(name+data))
    raw=b''.join(b'\x00'+pixels[y*W*3:(y+1)*W*3] for y in range(H))
    png=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',W,H,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(raw,6))+chunk(b'IEND',b'')
    return png,hashlib.sha256(pixels).hexdigest(),labels

def paper(primary,extended):
    """Populate the typeset layout only after verifying calculations and artwork."""
    import base64,io,re
    def sha(data): return hashlib.sha256(data).hexdigest()
    manifest=json.loads((ROOT/'paper.json').read_text(encoding='utf-8'))
    layout=(ROOT/'layout.zip').read_bytes()
    assert sha(layout)==manifest['layout']
    with zipfile.ZipFile(io.BytesIO(layout)) as template:
        parts={k:template.read(k) for k in template.namelist()}
    xml=parts['word/document.xml'].decode()
    evidence={}
    panels={}
    cells=0
    for i,(spec,values) in enumerate(zip(manifest['tables'],printed_rows(primary,extended),strict=True),1):
        rows=[spec['headers']]+[[label,*map(str,row)] for label,row in zip(spec['labels'],values,strict=True)]
        digest=sha(json.dumps(rows,ensure_ascii=False).encode())
        assert digest==spec['sha256'],f'Table {i} differs from the manuscript'
        evidence[f'Table {i}']=digest
        body=''
        with open(f'Paper_Table_{i}.csv','w',encoding='utf-8-sig',newline='') as stream:
            csv.writer(stream).writerows(rows)
        for j,row in enumerate(rows):
            body+='<tr>'
            for k,cell in enumerate(row):
                key=f'@{i}_{j}_{k}@'
                assert xml.count(key)==1
                xml=xml.replace(key,esc(cell))
                tag='th' if not j or not k else 'td'
                body+=f'<{tag}>{esc(cell)}</{tag}>'
                cells+=1
            body+='</tr>'
        panels[f'Table {i}']=(spec,'<div class="scroll"><table>'+body+'</table></div>')
    assert not re.search(r'@\d+_\d+_\d+@',xml)
    parts['word/document.xml']=xml.encode()
    for i,spec in enumerate(manifest['figures'],1):
        name=f'Figure{i}.png'
        data=(ROOT/name).read_bytes()
        assert sha(data)==spec['sha256'],f'Figure {i} artwork changed'
        if i==3:
            actor_map()
            weights=Path('Hope_Role_Weights.csv').read_text(encoding='utf-8-sig').splitlines()[-13:]
            assert sha(str(weights).encode())==spec['weights']
            Path('Paper_Figure3_links.csv').write_text('Source,Target,Pathway count,Link basis\n'+'\n'.join(weights)+'\n',encoding='utf-8')
        if i==4:
            assert sha((ROOT/'axes.bin').read_bytes())==spec['axes']
            data,pixels,labels=comparison(primary)
            assert pixels==spec['pixels']
            evidence['Figure 4 comparison RGB']=pixels
        if i in (2,5):
            # Compare all data marks and labels, allowing tiny platform differences in trig.
            drawing=Path({2:'Fig1_Purpose.svg',5:'Fig4_Voice.svg'}[i]).read_text(encoding='utf-8')
            normalized=re.sub(r'-?\d+\.\d+(?:e[+-]?\d+)?',lambda m:f'{float(m[0]):.5f}',drawing)
            assert sha(normalized.encode())==spec['drawing'],f'Figure {i} drawing changed'
            evidence[f'Figure {i} drawing']=spec['drawing']
            if i in (2,5):
                drawing=drawing.replace('viewBox="0 0 1050 451"', 'viewBox="0 66 1050 385"').replace('height="451"','height="385"')
            Path(f'Paper_Figure_{i}.svg').write_text(drawing,encoding='utf-8')
        evidence[f'Figure {i}']=sha(data)
        parts['word/media/'+name]=data
        Path('Paper_'+name).write_bytes(data)
        src=base64.b64encode(data).decode()
        panels[f'Figure {i}']=(spec,f'<img alt="{esc(spec["title"])}" src="data:image/png;base64,{src}">')
    with zipfile.ZipFile('Figures_and_Tables.docx','w') as out:
        for name,data in parts.items():
            out.writestr(zipfile.ZipInfo(name),data,compress_type=zipfile.ZIP_DEFLATED)
    html='''<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Whose Hope? | Figures and tables</title>
    <style>body{margin:auto;max-width:950px;padding:4%;font:17px/1.55 Georgia,serif;color:#163444}h1,h2{line-height:1.15}section{margin:3em 0;break-inside:avoid}img{width:100%}table{border-collapse:collapse;width:100%;font:15px/1.4 system-ui}td,th{padding:9px;border:1px solid #beccd5;text-align:center}th{background:#edf3f7}tr>:first-child{text-align:left}tr:nth-child(even){background:#f6f9fa}.scroll{overflow:auto}b{color:#00685f}</style><h1>Whose Hope?</h1>'''
    html+=f'<p>Verified five figures and {cells} table cells, including labels and headings. Scroll for all eleven exhibits.</p>'
    for key in ('Figure 1','Table 1','Table 2','Figure 2','Figure 3','Table 3','Figure 4','Table 4','Table 5','Figure 5','Table 6'):
        spec,body=panels[key]
        html+=f'<section><b>{key}</b><h2>{esc(spec["title"])}</h2>{body}<p>{esc(spec["note"])}</p></section>'
    Path('Figures_and_Tables.html').write_text(html+'</html>',encoding='utf-8')
    Path('paper_checks.json').write_text(json.dumps(dict(cells=cells,verified=evidence),indent=2))

def main():
    previous=Path.cwd()
    with tempfile.TemporaryDirectory() as temp:
        try:
            os.chdir(temp)
            primary,extended=analyse()
            manuscript(primary,extended)
            pic=svg(network(primary))
            Path('Network.svg').write_text(pic,encoding='utf-8')
            report=Path('Hope_Final_Findings.html')
            report.write_text(report.read_text(encoding='utf-8').replace('<h1>', '<div style="max-width:850px;margin:auto">'+pic+'</div><h1>',1),encoding='utf-8')
            hashes={f.name:hashlib.sha256(f.read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sorted(Path('.').glob('*.csv'))}
            expected=json.loads((ROOT/'checks.json').read_text())
            if hashes!=expected:raise ValueError('Check failed: '+str([k for k in hashes.keys()|expected.keys() if hashes.get(k)!=expected.get(k)]))
            paper(primary,extended)
            Path('verified.json').write_text(json.dumps(hashes,indent=2))
            target=ROOT/'results';target.mkdir(exist_ok=True)
            with zipfile.ZipFile(ROOT/'Hope-results.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
                for f in sorted(Path('.').iterdir()):
                    info=zipfile.ZipInfo(f.name);info.compress_type=zipfile.ZIP_DEFLATED
                    z.writestr(info,f.read_bytes());(target/f.name).write_bytes(f.read_bytes())
        finally:os.chdir(previous)
    print('Verified',len(hashes),'analysis CSVs, 5 figures and 6 tables. Open results/Figures_and_Tables.docx or Hope-results.zip')
if __name__=='__main__':main()
