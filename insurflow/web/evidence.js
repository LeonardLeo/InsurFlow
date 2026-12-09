"use strict";
// These components use the shared application helpers when invoked after app.js loads.
function priorityPanel(){
 const p=node("section",null,"panel priority-panel");
 p.append(node("div","WORKLOAD REVIEW","eyebrow"),node("h2","Investigations to prioritise"),node("p","Ranked by recorded fallback contact minutes. This is not a prediction of savings.","note"));
 const list=node("div",null,"priority-list");p.append(list);
 fetch("/api/priorities").then(async r=>{const d=await r.json();if(!r.ok)throw Error(d.error);
 if(!d.priorities.length){list.append(node("p","No recorded digital failures."));return;}
 const max=Math.max(1,...d.priorities.map(x=>x.contact_minutes));
 for(const x of d.priorities){
   const item=node("article",null,"priority-item"),copy=node("div",null,"priority-copy");
   copy.append(node("h3",x.rank+". "+label(x.reason)),node("p",num(x.cases)+" cases / "+num(x.policies)+" policies · "+num(x.contact_minutes/60)+" handling hours"),node("p","Support cohort "+pct(x.cohorts.support.rate)+" · Other "+pct(x.cohorts.other.rate),"note"));
   const chart=svgEl("svg",{viewBox:"0 0 200 7",role:"img","aria-label":num(x.contact_minutes)+" handling minutes"});
   chart.append(svgEl("rect",{x:0,y:0,width:200,height:7,rx:3,fill:"#dbe2e9"}),svgEl("rect",{x:0,y:0,width:x.contact_minutes/max*200,height:7,rx:3,fill:"#42657d"}));copy.append(chart);
   item.append(copy);const action=node("button",x.model_available?"Investigate "+label(x.reason):"Review instrumentation","action");
   action.type="button";action.addEventListener("click",()=>{if(x.model_available){$("reason").value=x.reason;custom=false;workspacePreferences.set("decisions","group:evidence");load("decisions");}else load("diagnosis");});item.append(action);list.append(item);
 }
 p.append(node("p","Dataset "+d.dataset_id.slice(0,12)+" · "+d.ranking_rule,"note"));
 }).catch(err=>{list.textContent="Priorities unavailable: "+err.message;});
 return p;
}

function evidencePanel(reason){
 if(readOnlyViewer())return readOnlyPanel("evidence-panel","Recorded decision dossiers","New modelling is not available in the viewer role.","decision");
 const p=node("section",null,"panel evidence-panel");p.append(node("div","DECISION RECORD","eyebrow"),node("h2","Build a decision dossier"),node("p","Link a recorded problem to a predefined intervention, a matching simulated pilot and an evidence record. This does not approve a deployment.","note"));
 const l=node("label","Planning option"),s=node("select"),out=node("div"),status=node("p",null,"note");s.id="evidence-option";l.htmlFor=s.id;
 for(const k of ["digital_repair","assisted_digital","combined"]){const o=node("option",label(k));o.value=k;s.append(o);}
 const run=node("button","Build evidence dossier","action");run.type="button";out.id="evidence-result";status.setAttribute("role","status");
 const history=node("details",null,"dossier-history");history.append(node("summary","Recorded decision dossiers"));history.addEventListener("toggle",()=>{if(history.open)refreshHistory("decision",history);});p.append(l,s,run,status,out,history);let report=null;
 s.addEventListener("change",()=>{report=null;out.replaceChildren();delete out.dataset.state;status.textContent="Build the dossier for the selected option.";});
 run.addEventListener("click",async()=>{run.disabled=true;s.disabled=true;report=null;out.replaceChildren();delete out.dataset.state;status.textContent="Building evidence…";
 try{const r=await fetch("/api/evidence?"+new URLSearchParams({reason,option:s.value}));const raw=await r.text(),d=JSON.parse(raw);if(!r.ok)throw Error(d.error);report=raw;
 const v=d.selected_option,a=d.pilot.cohorts.all;
 const summary=node("section",null,"evidence-summary");summary.append(node("div","EVIDENCE SCREEN","eyebrow"),node("h3",label(d.status)),metrics([["Recorded cases",num(d.observed_workload.cases)],["Distinct eligible policies",num(d.pilot.eligible_policies)],["Mean net capacity value",money(v.value.mean)],["Pilot status",label(d.pilot.status)]]));
 out.append(summary,table("Planning and pilot checkpoints",["Checkpoint","Result"],[["Planning customer outcome screen",label(v.guardrail)],["P05 net capacity value",money(v.value.p05)],["Pilot treatment / control",num(a.treatment_n)+" / "+num(a.control_n)],["Pilot fallback change",pp(a.fallback?.change_pp)],["Pilot resolution lower bound",pp(a.resolution?.lower_pp)]]),node("p","Evidence "+d.evidence_id.slice(0,16)+" · Dataset "+d.dataset_id.slice(0,12),"note"));
 out.append(table("Pilot evidence by cohort",["Cohort","Treatment / control","Fallback change","Resolution lower bound","Sample gate"],Object.entries(d.pilot.cohorts).map(([k,r])=>[label(k),num(r.treatment_n)+" / "+num(r.control_n),pp(r.fallback?.change_pp),pp(r.resolution?.lower_pp),r.sufficient?"Met":"Insufficient"])));
 const detail=node("details"),head=node("summary","Exact intervention assumptions");detail.append(head,table("Recorded configuration",["Parameter","Value"],Object.entries(d.assumptions).map(([k,v])=>[label(k),String(v)])));out.append(detail,node("p",d.limitations.join(" "),"note"));
 const actions=node("div",null,"evidence-actions"),save=node("button","Record dossier","action"),download=node("button","Export dossier JSON","secondary-action");save.type=download.type="button";actions.append(save,download);out.append(actions);out.dataset.state="loaded";status.textContent="Dossier ready. No deployment is authorised.";
 save.addEventListener("click",async()=>{save.disabled=true;try{const response=await fetch("/api/evidence",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({reason:d.reason,option:d.option})});const saved=await response.json();if(!response.ok)throw Error(saved.error);if(saved.evidence_id!==d.evidence_id)throw Error("Evidence fingerprint changed");status.textContent=(saved.audit.already_recorded?"Already recorded as #":"Recorded dossier #")+saved.audit.id;if(history.open)await refreshHistory("decision",history);}catch(err){status.textContent="Unable to record dossier: "+err.message;}finally{save.disabled=false;}});
 download.addEventListener("click",()=>{if(!report)return;const url=URL.createObjectURL(new Blob([report],{type:"application/json"}));const anchor=node("a");anchor.href=url;anchor.download="insurflow-evidence-"+d.evidence_id.slice(0,12)+".json";anchor.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});
 }catch(err){out.dataset.state="error";status.textContent="Unable to build dossier: "+err.message;}finally{run.disabled=false;s.disabled=false;}});
 return p;
}
