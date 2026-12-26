"""Rebuild reviewed analyses from coded records. Python 3.10+ standard library only."""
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
def prepare(version):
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
    if version!='prior': revise(extended,version)
    for n,g in [('Primary_105',primary),('Sensitivity_114',extended),('Distinct_576',dist)]:
        assert sum(x['burden_changed'] for x in g)==5
        write('Hope_Final_'+n,g)
    write('Lineage_583',[dict(x,final_unit_burden=idx[x['retained']]['burden']) for x in raw])
    write('Hope_Codebook_Final',read('codebook')) if version!='prior' else None
    write('Episodes',[dict(x,primary=sum(v['ep']==x['source_id'] for v in primary),sensitivity=sum(v['ep']==x['source_id'] for v in extended)) for x in episodes])
    return [primary,extended],agreement,dec
def analyse(version):
 groups,agreement,dec=prepare(version)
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
 return groups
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

relations=key(read('relations'))
fields=list(next(iter(relations.values())))[2:10]
decisions=key(read('decisions'))
def revise(g,version):
    assert set(key(g))==set(relations)
    for x in g:
        i=x['ID'];d=decisions.get(i,{})
        assert relations[i]['ep']==x['ep']
        if d.get('agency_holder'):
            assert x['agency']=='No archived link'
            x.update(agency='Clear',holder=d['agency_holder'])
        if d.get('response')=='1':
            assert x['emotion'] in ('N','L')
            x['emotion']='D'
            if d['voice']:x['voice']=d['voice']
        if d.get('timing_exception')=='1':assert relations[i][fields[3]]=='Contrary'
        if version=='context' and d.get('context_only')=='1':
            assert relations[i][fields[6]]=='Contextual'
            x['emotion']={'D':'B','N':'U'}[x['emotion']]
            if not x['voice']:x['voice']='relayed' if i=='F553' else 'self_report'
        assert (x['emotion']=='N')==(not x['voice'])
def execute():
    root=ROOT/'results';root.mkdir(exist_ok=True)
    runs={}
    for v in ['prior','core','context']:
        path=root/v;path.mkdir(exist_ok=True);os.chdir(path)
        runs[v]=analyse(v)
        manuscript(*runs[v])
    os.chdir(root)
    counts=[];contrast=[];log=[];roles=[];paired=[]
    for j,n in enumerate([105,114]):
        groups=[runs[v][j] for v in runs]
        for x,y,z in zip(*groups,strict=True):
            assert x['ID']==y['ID']==z['ID']
            assert all(x[k]==y[k]==z[k] for k in x if k not in ['emotion','agency','holder','voice'])
            if x!=y or y!=z or x['ID']=='F582':
                log.append(dict(cohort=n,ID=x['ID'],episode=x['ep'],before=x['emotion'],core=y['emotion'],context=z['emotion'],agency_before=x['agency'],agency_after=y['agency'],holder=y['holder']))
        for f in fields:
            h=C(relations[x['ID']][f] for x in groups[1])
            assert sum(h.values())==n
            counts.append(dict(cohort=n,relationship=f,**{k:h[k] for k in ['Explicit','Contextual','Insufficient','Contrary']},supported=h['Explicit']+h['Contextual']))
        for v,g in zip(runs,groups):
            for code in ('P','S','A','Municipal actor'):
                roles.append(dict(cohort=n,version=v,holder=code,count=sum(x['agency']=='Clear' and x['holder']==code for x in g)))
            for x in g:
                if x['emotion'] in 'BU' and x['agency']=='Clear':paired.append(dict(cohort=n,version=v,ID=x['ID'],holder=x['holder'],emotion_voice=x['voice'],note='Co-occurrence only'))
        for label,fn in [('Any expansion',lambda x:x['purpose']!='M'),('Any preservation',lambda x:x['purpose']!='X'),('Provider or partner only',lambda x:x['burden']=='Provider or partner only'),('Beneficiary only',lambda x:x['burden']=='Beneficiary only'),('Both sides',lambda x:x['burden']=='Both sides'),('Delivered relief',lambda x:x['relief']=='DELIVERED'),('Specific consequence',lambda x:x['out']=='R'),('Clear agency',lambda x:x['agency']=='Clear'),('Any linked emotion',lambda x:x['emotion']!='N'),('Broad response',lambda x:x['emotion'] in 'BD'),('Broad influence',lambda x:x['emotion'] in 'BU'),('Both directions',lambda x:x['emotion']=='B'),('Unclear direction',lambda x:x['emotion']=='L'),('Clear agency and influence',lambda x:x['emotion'] in 'BU' and x['agency']=='Clear')]:
            r=dict(cohort=n,measure=label)
            for v,g in zip(runs,groups):
                sub=[x for x in g if fn(x)]
                r[v]=len(sub);r[v+'_pct']=round(100*len(sub)/n,1);r[v+'_interviews']=len({x['ep'] for x in sub})
            contrast.append(r)
    write('Comparison',contrast);write('Relationships',counts);write('Changes',log);write('Agency_holders',roles);write('Cooccurrence',paired)
    for f in ['Manuscript_1','Manuscript_2','Manuscript_3','Manuscript_4','Manuscript_5','Gaps','Validation','Relief_Outcome_Overlap','Equal_interview']:
        assert len({(root/v/(f+'.csv')).read_bytes() for v in runs})==1
    assert [len([r for r in log if r['cohort']==n]) for n in [105,114]]==[12,12]
    return runs['core']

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

import io, re, xml.etree.ElementTree as ET

def chart_data(main, sensitivity):
    """Use raw proportions. Word labels round to one decimal percent."""
    def share(g, field, values):
        return sum(x[field] in values for x in g)/len(g)
    def subset(g, field, val):
        return [r for r in g if r[field]==val]
    values={2:[],3:[],4:[]}
    roles=('provider_both','own_both')
    for g in (main,sensitivity):
        purpose=[share(g,'purpose',[k]) for k in 'MXB']
        purpose += [share(subset(g,'role',k),'purpose','XB') for k in roles]
        values[2].append(purpose[::-1])
        reporting=[share(subset(g,'act',k),'out',['R']) for k in 'FCR']
        reporting.extend([share(g,'agency',['Clear']),sum(x['emotion']!='N' for x in g)/len(g)])
        values[4].append(reporting[::-1])
    labels=[]
    for k in roles:
        g=subset(main,'role',k)
        counts=[sum(x['burden']==b for x in g) for b in ('Provider or partner only','Beneficiary only','Both sides')]
        assert sum(counts)==len(g)
        counts.append(sum(x['relief']=='DELIVERED' for x in g))
        labels.extend(counts[::-1])
        values[3].append([v/len(g) for v in counts[::-1]])
    return values,labels

def pack(items):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        for name,body in items.items():
            z.writestr(zipfile.ZipInfo(name),body)
    return buf.getvalue()

def make_word(tables,charts,counts):
    tags={}
    for i,t in enumerate(tables):
        for j,row in enumerate(t):
            for k,val in enumerate(row):
                tags[f'T{i}_{j}_{k}']=str(val)
    for fig,series in charts.items():
        for i,n in enumerate(v for s in series for v in s):
            tags[f'C{fig}_{i}']=repr(n)
        for i,n in enumerate(v for pair in zip(*series) for v in pair):
            tags[f'X{fig}_{i}']=format(n,'.16g')
    for i,n in enumerate(counts):
        tags[f'N{i}']=str(n)
    parts={};workbooks=collections.defaultdict(dict)
    with zipfile.ZipFile(ROOT/'layout.zip') as z:
        for name in z.namelist():
            part=re.sub(rb'@@(\w+)@@',lambda m:tags.pop(m[1].decode()).encode(),z.read(name))
            if '.xlsx/' in name:
                n,path=name.split('.xlsx/')
                workbooks[n+'.xlsx'][path]=part
            else: parts[name]=part
    assert not tags, tags
    for n,w in workbooks.items():parts[n]=pack(w)
    checks=json.loads((ROOT/'checks.json').read_text())
    assert set(parts)==set(checks)
    for n,body in parts.items():
        assert hashlib.sha256(body).hexdigest()==checks[n], 'Manuscript mismatch in '+n
    return pack(parts)

def model_summary(main, extra):
    for g in [main,extra]:
        providers=[x for x in g if x['role']=='provider_both']
        carried=[x for x in providers if x['burden']!='Provider or partner only']
        both=sum(x['agency']=='Clear' and x['relief']=='DELIVERED' for x in g)
        yield dict(cohort=len(g),provider_shaped=len(providers),beneficiary_involved=len(carried),
                    interviews=len(set(x['ep'] for x in carried)),agency_and_delivery=both)

def run():
    main,extra=execute()
    root=ROOT/'results'
    os.chdir(root/'core')
    tables=printed_rows(main,extra)
    charts,counts=chart_data(main,extra)
    word=make_word(tables,charts,counts)
    os.chdir(root)
    summary=list(model_summary(main,extra))
    write('Organizing_pathways',summary)
    def arrangement(x):
        if x['role'] in ['own_both','affected_both_relayed']:
            return 'Self-directed, own burden' if x['burden']=='Beneficiary only' else 'Supported self-direction'
        return dict(provider_both='Provider-led',shared_choice='Joint choice',separate_actors='Split authority',unresolved='Choice unclear')[x['role']]
    patterns=C(map(arrangement,main))
    assert sorted(patterns.values())==[1,4,9,13,24,54]
    write('Arrangements',[dict(pattern=k,pathways=v) for k,v in patterns.items()])
    paper=json.loads((ROOT/'paper.json').read_text())
    results={'Figures_and_Tables.docx':word}
    for i,t in enumerate(tables,1):
        info=paper['tables'][i-1]
        rows=[info['headers']]+[[label]+r for label,r in zip(info['labels'],t,strict=True)]
        s=io.StringIO();csv.writer(s).writerows(rows)
        results[f'Table_{i}.csv']=s.getvalue().encode('utf-8-sig')
    results['Verified.json']=json.dumps(dict(figures=5,tables=6,summary=summary,word_sha256=hashlib.sha256(word).hexdigest()),indent=2).encode()
    for name,obj in results.items():(root/name).write_bytes(obj)
    paths=[p for v in ('prior','core','context') for p in sorted((root/v).glob('*.csv'))]
    paths.extend(root/(k+'.csv') for k in ['Comparison','Relationships','Changes','Agency_holders','Cooccurrence','Organizing_pathways','Arrangements'])
    results.update({p.relative_to(root).as_posix():p.read_bytes() for p in paths})
    (ROOT/'Hope-results.zip').write_bytes(pack(results))
    print('Verified all five figures, six tables, three workbooks and both cohorts.')
    os.chdir(ROOT)

if __name__=='__main__':
    run()
