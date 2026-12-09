"use strict";
function connectedWorkforcePanel(){
 if(readOnlyViewer())return readOnlyPanel("connected-workforce-panel","Connected workforce analysis","New modelling requires an analyst or reviewer. Recorded decisions remain available in Guided investigation.");
 const p=node("section",null,"panel connected-workforce-panel"),status=node("p","Loading experiment defaults…","note"),out=node("div");
 out.id="connected-workforce-result";status.setAttribute("role","status");
 p.append(node("div","CONNECTED INVESTMENT","eyebrow"),node("h2","Evaluate technology and intraday staffing together"),node("p","Four strategies use the same generated demand and linked servicing evidence. Diverted contacts are not assumed to be resolved.","note"),status,out);
 fetch("/api/connected-workforce-template").then(async r=>{const x=await r.json();if(!r.ok)throw Error(x.error);
 const f=node("form"),settings=node("details",null,"roster-settings"),grid=node("div",null,"assumption-grid"),controls={};
 settings.append(node("summary","Edit experiment assumptions and rosters"));
 const [rl,reason]=fieldSelect("connected-reason","Failure reason",["address_lookup","eligibility","payment","technical_error"].map(k=>[k,label(k)]));reason.value=x.reason;grid.append(rl);
 const [pl,profile]=fieldSelect("connected-profile","Demand profile",["uniform","morning_peak","split_peak"].map(k=>[k,label(k)]));profile.value=x.demand.profile;grid.append(pl);
 function field(group,k,title,min,max,step){
   const obj=group?x[group]:x;
   const [l,i]=fieldNumber(title,obj[k],min,max,step);grid.append(l);controls[(group||"root")+"."+k]=i;
 }
 for(const [k,title,min,max,step] of [["contacts","Daily contacts",0,1500,1],["home_share","Home contact share",0,1,.01],["home_handle","Home handling minutes",.1,120,.1],["motor_handle","Motor handling minutes",.1,120,.1],["patience","Mean patience minutes",.1,120,.1],["target","Answer target minutes",0,120,.1],["hourly_cost","Paid hourly cost (£)",0,500,.1]])field("demand",k,title,min,max,step);
 field("servicing_share","home","Home servicing share",0,1,.01);field("servicing_share","motor","Motor servicing share",0,1,.01);
 for(const [k,title,min,max,step] of [["reach","General reach",0,1,.01],["support_reach","Support cohort reach",0,1,.01],["success","Digital success",0,1,.01],["extra_failure_risk","Additional resolution risk",0,1,.001],["review_minutes","Review minutes per attempt",0,120,.1],["investment","Technology investment (£)",0,10000000,1],["monthly_cost","Monthly technology cost (£)",0,1000000,1]])field("intervention",k,title,min,max,step);
 field(null,"annual_shifts","Annual representative shifts",1,366,1);
 for(const [k,title,min,max,step] of [["min_service","Minimum service",0,1,.01],["max_abandonment","Maximum abandonment",0,1,.01],["max_annual_cost_change","Maximum annual cost change (£)",-100000000,100000000,1],["max_missed_break_minutes","Maximum missed break minutes",0,4800,1],["max_resolution_loss_pp","Maximum resolution loss (pp)",0,100,.1]])field("gates",k,title,min,max,step);
 const a=rosterEditor("Connected baseline",x.baseline),b=rosterEditor("Connected proposal",x.proposal),pair=node("div",null,"roster-editors");pair.append(a.element,b.element);settings.append(grid,pair);
 const run=node("button","Run connected comparison","action");run.type="submit";f.append(settings,run);p.insertBefore(f,status);status.textContent="Default experiment ready. Edit assumptions if required.";applyRole();
 f.addEventListener("input",()=>{out.replaceChildren();delete out.dataset.state;status.textContent="Inputs changed. Run a new comparison.";});
 f.addEventListener("submit",async e=>{
  e.preventDefault();const body=JSON.parse(JSON.stringify(x));body.reason=reason.value;body.demand.profile=profile.value;
  for(const [path,i] of Object.entries(controls)){const [g,k]=path.split(".");(g==="root"?body:body[g])[k]=Number(i.value);}
  body.baseline=a.read();body.proposal=b.read();const elements=[...f.querySelectorAll("input,select,button")],states=elements.map(i=>i.disabled);elements.forEach(i=>i.disabled=true);out.replaceChildren();delete out.dataset.state;status.textContent="Evaluating four strategies…";
  try{const d=await evidenceRequest("/api/connected-workforce",body);
   const grid=node("div",null,"connected-strategies");
   for(const o of d.options){const m=o.metrics,card=node("article",null,"connected-strategy");card.dataset.status=o.status;
    card.append(node("h3",label(o.option)),node("p",label(o.status),"note"),node("strong",moneyExact(m.annual_cost_change.p95),"connected-cost"),node("p","Annual cost change · P95","note"),metrics([["Queue service · P05",pct(m.service_level?.p05)],["Abandonment · P95",pct(m.abandonment_rate?.p95)],["Mean diverted contacts",num(m.diverted.mean)]]),node("p",Object.values(o.checks).filter(v=>v.status==="met").length+" / "+Object.keys(o.checks).length+" checks met","note"));grid.append(card);}
   out.append(grid,table("Product-specific transfer assumptions",["Product","Linked contacts","Eligible cases","Mean transferred diversion rate"],["home","motor"].map(k=>[label(k),num(d.linked_contact_counts[k]),num(d.eligible_case_counts[k]),pct(d.transfer_rates[k].mean)])));
   const [l,s]=fieldSelect("connected-option","Inspect decision checks",d.options.map(o=>[o.option,label(o.option)]));s.value="combined";const detail=node("div");function draw(){const o=d.options.find(v=>v.option===s.value);const matrix=node("div",null,"workforce-gate-matrix");for(const [key,v] of Object.entries(o.checks)){const card=node("article",null,"workforce-gate");card.dataset.status=v.status;const format=key==="cost"?moneyExact:key==="breaks"?num:key.endsWith("_pp")?pp:pct;card.append(node("h4",label(key)),node("p",label(v.status),"gate-status"),node("p",(v.value==null?"Not available":format(v.value))+" / "+format(v.threshold)));matrix.append(card);}detail.replaceChildren(matrix);}
   s.addEventListener("change",draw);out.append(l,detail);draw();const save=node("button","Export connected comparison","secondary-action");save.type="button";save.addEventListener("click",()=>exportFile("connected-workforce-"+d.report_id.slice(0,12)+".json",d.rawEvidence));out.append(save,node("p",d.limitations.join(" "),"note"));
   out.dataset.state="loaded";settings.open=false;status.textContent="Four strategies evaluated. No deployment authorised.";
  }catch(err){out.dataset.state="error";status.textContent=err.message;settings.open=true;}finally{elements.forEach((i,n)=>i.disabled=states[n]);a.reset();b.reset();applyRole();}
 });
 }).catch(err=>{status.textContent=err.message;out.dataset.state="error";});
 return p;
}
