"""Build three self-contained review dashboards from the shareable coded tables.

No private transcript, raw quote, original filename, or guest identity is read.
The historical role trace uses controlled classifications and evidence IDs.
"""
from pathlib import Path
from collections import defaultdict,Counter
import argparse,csv,json,re,html

def read(folder,name):
    with (folder/name).open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))
def ids(value):
    if not value:return []
    if isinstance(value,list):return value
    try:
        arr=json.loads(value)
        if isinstance(arr,list):return arr
    except ValueError:pass
    return [x.strip() for x in re.split(r";|\s+\|\s+",value) if x.strip()]
def unique(values):return list(dict.fromkeys(v for v in values if v and v!="[withheld]"))
def clean(v):return "" if not v or v=="[withheld]" else v
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data",type=Path,default=Path(__file__).parent.parent/"data-availability/tables")
    ap.add_argument("--output",type=Path,default=Path(__file__).parent)
    a=ap.parse_args();f=a.data;o=a.output;o.mkdir(parents=True,exist_ok=True)
    inv=read(f,"hope_episode_inventory.csv")
    human=sorted({r["interview_unit"] for r in inv if r["reviewed_source_format"]=="interview_or_panel" and r["interview_unit"]})
    by_source={r["source_id"]:r["interview_unit"] for r in inv}
    by_case={c:r["interview_unit"] for r in inv if r["interview_unit"] for c in ids(r["case_ids"])}
    source_units=defaultdict(list);guests=defaultdict(list)
    for r in inv:
        if r["interview_unit"] in human:
            source_units[r["interview_unit"]].append(r["source_id"])
            guests[r["interview_unit"]].extend(ids(r.get("guest_codes","")))
    def unit(value):return by_source.get(value) or by_case.get(value) or (value if value in human else "OUTSIDE")
    # Evidence index retains only the coded role/status and stable passage locator.
    evidence=defaultdict(list)
    for r in read(f,"hope_construct_evidence.csv"):
        eid=r["evidence_id"]
        item={"p":clean(r["paragraph_id"]),"role":clean(r["anchor_role"]),"verified":r["exact_quote_verified"],"scope":clean(r["speaker_scope"])}
        if eid and item not in evidence[eid]:evidence[eid].append(item)
        if item["p"] and item not in evidence[item["p"]]:evidence[item["p"]].append(item)
    for r in read(f,"hope_emotion_evidence.csv"):
        p=r["emotion_paragraph_id"]
        for eid in unique([p,*ids(r["emotion_evidence_ids"])]):
            item={"p":p,"role":"Emotion evidence","verified":"Reviewed","scope":r["voice"]}
            if item not in evidence[eid]:evidence[eid].append(item)
    goals=read(f,"hope_reporting_goals.csv");orig={r["goal_account_id"]:r for r in read(f,"hope_goal_crosswalk.csv")}
    paths=read(f,"hope_rq2_rq3_pathway_results.csv")
    pg=read(f,"hope_goal_pathway_barrier_emotion.csv")
    cross={r["pathway_id"]:r["reporting_pathway_id"] for r in read(f,"hope_pathway_crosswalk.csv")}
    by_goal=defaultdict(list);by_path=defaultdict(list)
    for row in pg:
        by_goal[row["reporting_goal_id"] or row["goal_account_id"]].append(row)
        if row.get("reporting_pathway_id"):by_path[row["reporting_pathway_id"]].append(row)
    rqs={1:[],2:[],3:[]}
    for g in goals:
        gid=g["reporting_goal_id"] or g["goal_account_id"];u=unit(g["episode_unit"])
        rows=by_goal[gid]
        merged={}
        for r in rows:
            pid=r["reporting_pathway_id"] or r["pathway_id"]
            if not pid:continue
            m=merged.setdefault(pid,{"id":pid,"title":clean(r["pathway"]),"status":r["tie_status"],"realization":clean(r["pathway_realization"]),"barrier":clean(r["barrier_description"]),"barrierCode":r["barrier_link_code"],"ids":[],"barrierIds":[],"originals":[]})
            if not m["title"]:m["title"]=clean(r["pathway"])
            if not m["barrier"]:m["barrier"]=clean(r["barrier_description"])
            m["ids"]=unique(m["ids"]+ids(r["pathway_evidence_ids"])+ids(r["goal_pathway_tie_evidence_ids"]))
            m["barrierIds"]=unique(m["barrierIds"]+ids(r["barrier_evidence_ids"]))
            m["originals"]=unique(m["originals"]+[r["pathway_id"]])
        ties={}
        for member in ids(g["source_goal_accounts"]) or [g["goal_account_id"]]:
            for t in json.loads(orig.get(member,g)["ties"] or "[]"):
                rec={"id":t["id"],"type":t["type"],"source":t["source"],"target":t["target"],"status":t["status"],"ids":t["evidence_ids"]}
                ties[t["id"]]=rec
        goalids=ids(g["all_goal_evidence_ids"])
        rqs[1].append({"id":gid,"unit":u,"title":g["goal"],"configuration":g["deduplicated_configuration"],"goalStatus":g["goal_status"],"paths":list(merged.values()),"ties":list(ties.values()),"ids":goalids,"sourceAccounts":ids(g["source_goal_accounts"])})
    # Historical role trace remains a selected cohort. Repeated versions are
    # displayed as supporting role records, never as additional reporting routes.
    role=defaultdict(list)
    for r in read(o,"rq2_role_trace.csv"):
        rid=cross.get(r["pathway_id"],r["pathway_id"])
        role[rid].append({"id":r["pathway_id"],"goal":r["goal_basis"],"choice":r["choice_basis"],"action":r["action_basis"],
                         "goalIds":ids(r["goal_evidence_ids"]),"choiceIds":ids(r["choice_evidence_ids"]),"actionIds":ids(r["action_evidence_ids"]),"ids":ids(r["rq2_exact_role_evidence_ids"])})
    supplemental=defaultdict(list)
    for file in ("hope_supplement_154_routes.csv","hope_supplement_155_156_routes.csv"):
        for r in read(f,file):
            rid=cross.get(r["pathway_id"],r["pathway_id"])
            supplemental[rid].append({"id":r["pathway_id"],"goal":clean(r.get("goal_setter","")),"choice":clean(r.get("pathway_chooser","")),
                 "action":clean(r.get("affected_party_action","")),"implementer":clean(r.get("actors_who_acted","")),"beneficiary":clean(r.get("affected_parties","")),
                 "goalIds":ids(r.get("goal_evidence_id","")),"choiceIds":ids(r.get("pathway_evidence_id","")),"actionIds":ids(r.get("outcome_evidence_ids",""))})
    integrated={cross.get(r["pathway_id"],r["pathway_id"]):r for r in read(f,"hope_rq123_integrated.csv")}
    for r in paths:
        pid=r["pathway_id"];u=unit(r["transcript_unit"])
        if u=="OUTSIDE":
            for source in by_path.get(pid,[]):
                if source["interview_unit"] in human:u=source["interview_unit"];break
        common={"id":pid,"unit":u,"title":r["pathway"],"goal":r["goal"],"ids":unique(ids(r["all_version_evidence_ids"])+ids(r["cited_evidence_ids"])),"originals":ids(r["original_pathway_ids"])}
        rt=role[pid]+supplemental[pid]
        rqs[2].append(common|{"judgement":r["judgement_code"],"response":r["response_code"],"responseText":clean(r["response_classification"]),
                 "roles":rt,"responseIds":ids(r["response_evidence_ids"])})
        integ=integrated.get(pid,{})
        dimensions=[]
        for key in ("money","work","risk","waiting"):
            value=clean(r.get(key+"_burden_actor","")) or (clean(integ.get(key+"_reported_bearers","")) if key in {"money","risk"} else "")
            refs=ids(r.get(key+"_evidence_ids",""))+ids(integ.get(key+"_rq1_evidence_ids",""))+ids(integ.get(key+"_rq3_evidence_ids",""))
            if value:dimensions.append({"type":key,"actor":value,"ids":unique(refs)})
        rqs[3].append(common|{"burden":r["burden_side_recorded"],"beneficiaryBurden":clean(r["beneficiary_burden"]),"otherBurden":clean(r["other_actor_burden"]),
                    "relief":r["relief_code"],"reliefText":clean(r["relief_classification"]),"removed":clean(r["relief_removed_or_reduced"]),"retained":clean(r["retained_burden"]),
                    "stage":clean(r["allocation_stage"]),"outcomeCode":r["prior_rq3_outcome_code"] or "UNLINKED","outcome":clean(r["reported_outcome"]) or clean(integ.get("outcome_reading","")),
                    "reliefIds":ids(r["relief_evidence_ids"]),"outcomeIds":unique(ids(r.get("outcome_evidence_ids",""))+ids(integ.get("outcome_rq1_evidence_ids",""))+ids(integ.get("outcome_rq3_evidence_ids",""))),"dimensions":dimensions})
    assert [len(rqs[i]) for i in (1,2,3)]==[650,586,586]
    summaries={
      1:Counter(x["configuration"] for x in rqs[1]),
      2:Counter(x["judgement"] for x in rqs[2]),
      3:Counter(x["burden"] for x in rqs[3])
    }
    title={1:"Goal, pathway & agency",2:"Actors & influence",3:"Burden & outcomes"}
    question={1:"Which desired futures and routes are connected to the same goal?",2:"Who shapes the route and what role does the affected party have?",3:"Who carries the burden and what outcome is supported?"}
    payloads={}
    all_evidence={}
    for rq,rows in rqs.items():
        counter=Counter(r["unit"] for r in rows)
        roster=[{"id":u,"count":counter[u],"sources":source_units[u],"guests":unique(guests[u])} for u in human]
        if counter["OUTSIDE"]:roster.append({"id":"OUTSIDE","count":counter["OUTSIDE"],"sources":[],"guests":[]})
        wanted=set()
        def walk(val,key=""):
            if isinstance(val,dict):
                for k,v in val.items():walk(v,k)
            elif isinstance(val,list):
                for v in val:walk(v,key)
            elif isinstance(val,str) and key.lower().endswith("ids"):wanted.add(val)
        walk(rows)
        all_evidence.update({k:evidence[k] for k in sorted(wanted) if k in evidence})
        payloads[str(rq)]={"rq":rq,"title":title[rq],"question":question[rq],"records":rows,"roster":roster,"summary":dict(summaries[rq]),"roleTraceCount":sum(bool(x.get("roles")) for x in rows)}
        print(f"RQ{rq}: {len(rows)} records, {len(roster)} source groups")
    embedded=json.dumps({"rqs":payloads,"evidence":all_evidence},ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    markup='''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Hope research | Evidence explorer</title><link rel="stylesheet" href="dashboards/styles.css"><script src="dashboards/app.js" defer></script></head>
<body><header class="top"><a class="brand" href="index.html">Hope research</a><nav aria-label="Research questions"><a href="#rq1" data-rq="1" aria-current="page">RQ1 · Goals</a><a href="#rq2" data-rq="2">RQ2 · Actors</a><a href="#rq3" data-rq="3">RQ3 · Burden</a><a href="data-availability/README.md">Data & code</a></nav></header>
<main><div class="page-title"><div><p class="kicker">Evidence explorer · Provisional coding</p><h1 id="rq-title"></h1><p id="rq-question"></p></div><span class="badge">Pseudonymized corpus</span></div>
<div id="metrics" class="metrics" aria-label="Corpus totals"></div>
<div class="workbench"><aside class="panel"><h2>Interviews</h2><label for="search">Find a coded record or interview</label><input id="search" type="search" placeholder="Search ID or coded term"><label for="filter">Filter records</label><select id="filter"></select><p id="list-count" class="muted" aria-live="polite"></p><div id="episodes" class="episode-list" role="list"></div></aside>
<section class="panel record-panel"><div id="episode-header"></div><label for="record-select">Selected coded record</label><select id="record-select"></select><div id="record-heading"></div><div class="graph-container"><svg id="graph" role="img" aria-label="Selected coded evidence network"></svg></div><div id="detail"></div></section>
<aside class="panel evidence-panel"><h2>Evidence register</h2><p class="muted">Registered evidence IDs and paragraph locators. Direct excerpts remain local.</p><div id="evidence" aria-live="polite"></div></aside></div>
<footer>Provisional narrative coding. The displayed links do not establish causal effects or experienced psychological hope. <a href="data-availability/README.md">Reproduction and data availability</a>.</footer></main>
''' + '<script type="application/json" id="payload">'+embedded+'</script></body></html>'
    (o.parent/"index.html").write_text(markup,encoding="utf-8")
if __name__=="__main__":main()
