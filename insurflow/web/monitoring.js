"use strict";
function monitoringPanel(compact=false){
 const p=node("section",null,"panel monitoring-panel"),out=node("div"),status=node("p",null,"note");
 out.id="monitoring-result";status.setAttribute("role","status");
 p.append(node("div","HISTORICAL SURVEILLANCE","eyebrow"),node("h2","Changes in servicing performance"));
 const form=node("form"),g=node("div",null,"assumption-grid");
 const [dl,days]=fieldSelect("monitor-days","Window length",[["28","28 days"],["14","14 days"],["56","56 days"]]);
 const [pl,product]=fieldSelect("monitor-product","Product",[["all","All products"],["home","Home"],["motor","Motor"]]);
 const [cl,cohort]=fieldSelect("monitor-cohort","Customer cohort",[["all","All customers"],["support","Support required"],["other","Other"]]);
 const endLabel=node("label","End date (exclusive, optional)"),end=node("input");end.type="date";end.id="monitor-end";endLabel.append(end);
 const run=node("button","Compare historical windows","action");run.type="submit";g.append(dl,pl,cl,endLabel);form.append(g,run);
 if(!compact)p.append(form);
 p.append(status,out);
 let seq=0;
 async function update(){
  const id=++seq;run.disabled=true;delete out.dataset.state;out.replaceChildren();status.textContent="Comparing recorded case starts…";
  try{
   const q=new URLSearchParams({days:days.value,product:product.value,cohort:cohort.value});if(end.value)q.set("end",end.value);
   const res=await fetch("/api/monitoring?"+q),d=await res.json();if(!res.ok)throw Error(d.error);if(id!==seq)return;
   const grid=node("div",null,"signal-grid");
   for(const s of d.signals){
    const card=node("article",null,"signal-card");card.dataset.signal=s.status;
    card.append(node("span",s.metric==="incomplete_rate"?"Digital incomplete rate":"Customer resolution","signal-label"),
     node("strong",pp(s.change_pp)),node("span",pct(s.previous)+" → "+pct(s.current),"signal-rates"),
     node("span",label(s.status),"signal-status"));grid.append(card);
   }
   out.append(node("p",d.start+" to "+d.split+" vs "+d.split+" to "+d.end_exclusive+" (exclusive end). Historical case starts, not live monitoring.","note"),grid);
   if(compact){const b=node("button","Explore historical changes","secondary-action");b.type="button";b.addEventListener("click",()=>load("linked"));out.append(b);}
   else {
    out.append(table("Period comparison",["Metric","Previous","Current"],[["Service cases",num(d.previous.cases),num(d.current.cases)],["Distinct digital policies",num(d.previous.digital_policies),num(d.current.digital_policies)],["Digital starts",num(d.previous.digital_starts),num(d.current.digital_starts)],["Fallback hours",num(d.previous.fallback_minutes/60),num(d.current.fallback_minutes/60)]]));
    const chart=plot("Weekly digital incomplete rate",d.weekly.map(w=>[w.start,w.incomplete_rate]),pct);out.append(chart);
    const details=node("details"),head=node("summary","Inspect weekly evidence and failure drivers");
    details.append(head,table("Weekly observations",["Week starting","Digital starts","Incomplete","Resolution","Fallback minutes"],d.weekly.map(w=>[w.start,num(w.digital_starts),num(w.incomplete),pct(w.resolution_rate),num(w.fallback_minutes)])),table("Recorded failure changes",["Reason","Previous cases","Current cases","Change","Previous rate","Current rate"],d.drivers.map(r=>[label(r.reason),num(r.previous_cases),num(r.current_cases),num(r.case_change),pct(r.previous_rate),pct(r.current_rate)])));
    out.append(details,node("p",d.limitations.join(" "),"note"));
   }
   out.dataset.state="loaded";status.textContent=d.history_spans_windows?"History spans both comparison windows. Completeness is not established.":"Observed history does not span both windows.";
  }catch(err){if(id===seq){out.dataset.state="error";status.textContent="Unable to compare periods: "+err.message;}}
  finally{if(id===seq)run.disabled=false;}
 }
 form.addEventListener("submit",e=>{e.preventDefault();update();});
 update();return p;
}
function snapshotPanel(d,adapter){
 const p=node("section",null,"panel snapshot-panel");
 p.append(node("div","SOURCE INTEGRITY","eyebrow"),node("h2","Verified source revision"),
 node("p","Every imported table matches its declared record count and SHA-256 content digest. All pages belong to the same source revision.","note"),
 metrics([["Snapshot status",label(d.status)],["Verified tables",num(Object.keys(d.tables).length)],["Revision",d.snapshot_id.slice(0,12)]]));
 const details=node("details");details.append(node("summary","Inspect source manifest"),table("Verified table digests",["Table","Records","SHA-256"],Object.entries(d.tables).map(([k,v])=>[k,num(v.count),v.sha256])),node("p",d.limitations.join(" "),"note"));
 if(adapter){const source=node("div",null,"source-provenance");source.append(node("strong","Source adapter: "+label(adapter.kind)),node("p",adapter.package_id?"Portable package fingerprint: "+adapter.package_id:"Snapshot identity retained; no portable package fingerprint is attached to this adapter.","note"));p.append(source);}
 p.append(details);return p;
}
