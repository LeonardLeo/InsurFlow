"use strict";
let chosenInvestment=null;
async function evidenceRequest(path,body){
 const r=await fetch(path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
 const raw=await r.text(),d=JSON.parse(raw);if(!r.ok)throw Error(d.error||"Request failed");Object.defineProperty(d,"rawEvidence",{value:raw,enumerable:false});return d;
}
function exportFile(name,body,type="application/json"){
 const url=URL.createObjectURL(new Blob([body],{type})),a=node("a");
 a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function fieldSelect(id,title,options){
 const l=node("label",title),s=node("select");s.id=id;
 for(const [v,t] of options){const o=node("option",t);o.value=v;s.append(o);}
 l.append(s);return [l,s];
}
function fieldNumber(title,value,min,max,step){
 const l=node("label",title),i=node("input");i.type="number";i.required=true;i.value=value;i.min=min;i.max=max;i.step=step;l.append(i);return [l,i];
}
function executiveExport(actions,investmentId,pilotId,status){
 if(actions.querySelector(".executive-export"))return;
 const b=node("button","Export management brief","secondary-action executive-export");b.type="button";
 b.addEventListener("click",async()=>{b.disabled=true;try{const q=new URLSearchParams({investment_id:investmentId});if(pilotId)q.set("pilot_id",pilotId);const r=await fetch("/api/executive-report?"+q);if(!r.ok)throw Error((await r.json()).error);exportFile("insurflow-management-brief-"+investmentId+(pilotId?"-"+pilotId:"")+".html",await r.text(),"text/html");}catch(err){status.textContent="Unable to export brief: "+err.message;}finally{b.disabled=false;}});
 actions.append(b);
}
function investmentEvidencePanel(d){
 if(readOnlyViewer())return readOnlyPanel("investment-evidence","Recorded investment cases","Inspect the retained investment history.","investment");
 const p=node("section",null,"panel investment-evidence");
 p.append(node("div","INVESTMENT RECORD","eyebrow"),node("h2","Preserve this business case"),
 node("p","Capture the exact model inputs from the comparison above and set decision thresholds. Thresholds are illustrative and can be changed.","note"));
 const f=node("form"),g=node("div",null,"assumption-grid");
 const [sl,ss]=fieldSelect("investment-strategy","Strategy to assess",[["digital_only","Digital only"],["combined","Combined technology and staffing"]]);
 const [a,service]=fieldNumber("Minimum service level (0–1)",.8,0,1,.01);
 const [b,abandonment]=fieldNumber("Maximum abandonment (0–1)",.1,0,1,.01);
 const [c,cost]=fieldNumber("Maximum annual expenditure change (£)",0,-10000000,10000000,1);
 const run=node("button","Preview investment evidence","action"),out=node("div"),status=node("p",null,"note");
 run.type="submit";status.setAttribute("role","status");out.id="investment-evidence-result";
 g.append(sl,a,b,c);f.append(g,run);p.append(f,status,out);
 f.addEventListener("input",()=>{out.replaceChildren();delete out.dataset.state;status.textContent="Thresholds changed. Preview again.";});
 f.addEventListener("submit",async e=>{
  e.preventDefault();run.disabled=true;for(const input of g.querySelectorAll("select,input"))input.disabled=true;
  out.replaceChildren();delete out.dataset.state;status.textContent="Recomputing the selected business case…";
  const plan={reason:d.reason,strategy:ss.value,demand:d.demand,intervention:d.intervention,
    current_agents:d.options.find(o=>o.option==="current").agents,
    alternative_agents:d.options.find(o=>o.option==="staffing_only").agents,
    servicing_share:d.servicing_share,annual_shifts:d.annual_shifts,
    gates:{min_service_level:Number(service.value),max_abandonment:Number(abandonment.value),max_annual_cost_change:Number(cost.value)}};
  try{
   const r=await evidenceRequest("/api/investment-evidence",{plan});
   const m=r.selected_strategy.metrics;
   const summary=node("section",null,"evidence-summary");
   summary.append(node("h3",label(r.status)),metrics([["Strategy",label(r.option)],["Service level (P05)",pct(m.service_level?.p05)],["Abandonment (P95)",pct(m.abandonment_rate?.p95)],["Expenditure change (P95)",money(m.annual_cost_change.p95)]]));
   out.append(summary,table("Business case checkpoints",["Gate","Bound / result","Threshold","Status"],Object.entries(r.checks).map(([k,v])=>[label(k),v.screen?label(v.screen):v.value==null?"Not available":k==="expenditure"?money(v.value):pct(v.value),v.threshold==null?"Not applicable":k==="expenditure"?money(v.threshold):pct(v.threshold),label(v.status)])),
      node("p","Plan "+r.plan_id.slice(0,16)+" · Evidence "+r.evidence_id.slice(0,16),"note"),node("p",r.limitations.join(" "),"note"));
   const actions=node("div",null,"evidence-actions"),save=node("button","Record investment case","action"),download=node("button","Export investment case","secondary-action");
   save.type=download.type="button";actions.append(save,download);out.append(actions);out.dataset.state="loaded";
   status.textContent="Business case preview ready. No deployment authorised.";
   save.addEventListener("click",async()=>{save.disabled=true;try{
     const saved=await evidenceRequest("/api/investment-evidence",{plan,evidence_id:r.evidence_id});
     chosenInvestment=saved.audit.id;status.textContent="Recorded investment #"+saved.audit.id;executiveExport(actions,saved.audit.id,null,status);
     if(!actions.querySelector(".open-pilot")){const next=node("button","Evaluate supplied pilot observations","secondary-action open-pilot");next.type="button";next.addEventListener("click",()=>{workspacePreferences.set("verification","group:supplied");load("verification");});actions.append(next);}
    }catch(err){status.textContent="Unable to record investment: "+err.message;}finally{save.disabled=false;}});
   download.addEventListener("click",()=>exportFile("investment-"+r.plan_id.slice(0,12)+".json",r.rawEvidence));
  }catch(err){status.textContent="Unable to preview investment: "+err.message;out.dataset.state="error";}
  finally{run.disabled=false;for(const input of g.querySelectorAll("select,input"))input.disabled=false;}
 });
 return p;
}
function suppliedPilotPanel(){
 if(readOnlyViewer())return readOnlyPanel("supplied-pilot","Recorded supplied observations","New pilot assessments require an analyst or reviewer.","supplied_pilot");
 const p=node("section",null,"panel supplied-pilot");
 p.append(node("div","SUPPLIED OBSERVATIONS","eyebrow"),node("h2","Evaluate a separately supplied pilot"),
 node("p","Use synthetic observations only. This evaluator does not generate treatment effects from planning assumptions. It cannot verify the origin of the file or the assignment of policies.","note"));
 const [l,s]=fieldSelect("saved-investment","Recorded investment",[]),[bl,benchmark]=fieldSelect("pilot-benchmark","Independent synthetic benchmark",[["safe","Strong benefit, no resolution harm"],["harm","Benefit with support cohort harm"],["small","Insufficient sample"],["no_benefit","No fallback benefit"]]);
 const template=node("button","Download benchmark CSV","secondary-action"),file=node("input"),fl=node("label","Synthetic pilot CSV"),run=node("button","Evaluate supplied observations","action"),out=node("div"),status=node("p",null,"note");
 file.type="file";file.accept=".csv,text/csv";file.id="pilot-file";fl.append(file);run.type=template.type="button";status.setAttribute("role","status");out.id="supplied-pilot-result";
 template.disabled=run.disabled=true;
 const g=node("div",null,"assumption-grid");g.append(l,bl,fl);p.append(g,template,run,status,out);
 function reset(){out.replaceChildren();delete out.dataset.state;status.textContent="Select a CSV linked to the recorded investment.";}
 s.addEventListener("change",reset);file.addEventListener("change",reset);
 fetch("/api/history?kind=investment&limit=100").then(async r=>{const d=await r.json();if(!r.ok)throw Error(d.error);
 for(const e of d.entries){const o=node("option","#"+e.id+" · "+label(e.result.reason)+" / "+label(e.result.option)+" · "+e.result.plan_id.slice(0,8));o.value=String(e.id);s.append(o);}
 if(chosenInvestment&&[...s.options].some(o=>o.value===String(chosenInvestment)))s.value=String(chosenInvestment);
 template.disabled=run.disabled=!s.options.length;status.textContent=s.options.length?"Select a benchmark or upload your own synthetic CSV.":"Record an investment case first.";
 }).catch(err=>{status.textContent="Unable to load investments: "+err.message;});
 template.addEventListener("click",async()=>{try{const r=await fetch("/api/pilot-template?"+new URLSearchParams({investment_id:s.value,scenario:benchmark.value}));if(!r.ok)throw Error((await r.json()).error);exportFile("synthetic-pilot-"+benchmark.value+".csv",await r.text(),"text/csv");}catch(err){status.textContent=err.message;}});
 run.addEventListener("click",async()=>{
  if(!file.files.length){status.textContent="Choose a synthetic CSV first.";return;}
  if(file.files[0].size>600000){status.textContent="CSV exceeds 600 KB limit.";return;}
  run.disabled=true;s.disabled=true;file.disabled=true;out.replaceChildren();delete out.dataset.state;status.textContent="Evaluating supplied observations…";
  try{const body={investment_id:Number(s.value),csv:await file.files[0].text()};const d=await evidenceRequest("/api/pilot-observations",body);
   const summary=node("section",null,"evidence-summary");summary.append(node("h3",label(d.status)),node("p","Combined review: "+label(d.decision_status),"note"),metrics([["Supplied observations",num(d.observation_count)],["Fallback change",pp(d.cohorts.all.fallback?.change_pp)],["Resolution lower bound",pp(d.cohorts.all.resolution?.lower_pp)]]));
   out.append(summary,plot("Supplied fallback change",Object.entries(d.cohorts).map(([k,r])=>[label(k),r.fallback?.change_pp,r.fallback?.lower_pp,r.fallback?.upper_pp]),pp,true),
    table("Supplied pilot cohort checks",["Cohort","Treatment / control","Resolution lower bound","Sample gate"],Object.entries(d.cohorts).map(([k,r])=>[label(k),num(r.treatment_n)+" / "+num(r.control_n),pp(r.resolution?.lower_pp),r.sufficient?"Met":"Insufficient"])),
    table("Planning checks retained",["Gate","Status"],Object.entries(d.planning_checks).map(([k,v])=>[label(k),label(v.status)])),node("p",d.source+". Observation fingerprint "+d.observation_fingerprint.slice(0,16),"note"),node("p",d.limitations.join(" "),"note"));
   const actions=node("div",null,"evidence-actions"),save=node("button","Record supplied pilot","action"),download=node("button","Export supplied pilot report","secondary-action");
   save.type=download.type="button";actions.append(save,download);out.append(actions);out.dataset.state="loaded";status.textContent="Supplied pilot assessed. No deployment authorised.";
   save.addEventListener("click",async()=>{save.disabled=true;try{const saved=await evidenceRequest("/api/pilot-observations",{...body,evidence_id:d.evidence_id});status.textContent="Recorded supplied pilot #"+saved.audit.id;executiveExport(actions,body.investment_id,saved.audit.id,status);if(history.open)await refreshHistory("supplied_pilot",history);}catch(err){status.textContent="Unable to record pilot: "+err.message;}finally{save.disabled=false;}});
   download.addEventListener("click",()=>exportFile("supplied-pilot-"+d.evidence_id.slice(0,12)+".json",d.rawEvidence));
  }catch(err){out.dataset.state="error";status.textContent="Unable to evaluate CSV: "+err.message;}finally{run.disabled=false;s.disabled=false;file.disabled=false;}
 });
 const history=node("details",null,"dossier-history");history.append(node("summary","Recorded supplied pilot evaluations"));history.addEventListener("toggle",()=>{if(history.open)refreshHistory("supplied_pilot",history);});p.append(history);
 return p;
}
