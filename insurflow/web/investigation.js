"use strict";
function investigationWorkbench(d,intent=null){
 const root=node("section",null,"investigation-workbench"),steps=node("div",null,"investigation-steps"),body=node("div",null,"investigation-body");
 const authoring=!accessContext.secure||accessContext.identity?.role==="analyst",viewer=accessContext.secure&&accessContext.identity?.role==="viewer";
 const names=["Discover","Design","Challenge","Verify"];
 let stage=0,inputs=JSON.parse(JSON.stringify(d.inputs)),selected=null,plan=null,recordId=null,pilot=null,csv=null,chosenStrategy="combined",stressValue=.2,openSequence=0,handoffNotice="";
 const heading=(title,description)=>{body.replaceChildren(node("div","STAGE "+(stage+1)+" / 4","eyebrow"),node("h2",title),node("p",description,"note"));};
 const action=(title,fn,secondary=false)=>{const b=node("button",title,secondary?"secondary-action":"action");b.type="button";b.addEventListener("click",fn);return b;};
 const error=(status,e)=>{status.textContent=e.message;status.dataset.state="error";status.setAttribute("role","alert");};
 root.focusStage=()=>{const h=body.querySelector("h2");if(root.isConnected&&h){h.tabIndex=-1;h.focus({preventScroll:true});h.scrollIntoView({block:"nearest",behavior:"instant"});}};
 function render(n){
  stage=n;root.dataset.stage=String(n);steps.hidden=!authoring;steps.replaceChildren();steps.setAttribute("role","list");steps.setAttribute("aria-label","Investigation stages");names.forEach((name,i)=>{const s=node("div",null,"investigation-step");s.setAttribute("role","listitem");s.dataset.active=String(i===n);s.dataset.completed=String(i<n);if(i===n)s.setAttribute("aria-current","step");s.append(node("span",String(i+1).padStart(2,"0")),node("strong",name));steps.append(s);});
  if(n===0)discover();if(n===1)design();if(n===2)challenge();if(n===3)verify();applyRole();if(root.isConnected){window.scrollTo(0,0);root.focusStage();}
 }
 function selectProblem(item){
  if(!authoring||!item||!item.model_available)return false;
  openSequence++;selected=item;inputs=JSON.parse(JSON.stringify(d.inputs));inputs.reason=item.reason;chosenStrategy="combined";stressValue=.2;plan=null;recordId=null;pilot=null;csv=null;render(1);return true;
 }
 async function openRecorded(id,status,expected=null){
  const token=++openSequence;
  try{
   const r=await fetch("/api/investigation?id="+encodeURIComponent(String(id))),v=await r.json();
   if(!r.ok)throw Error(v.error||"Recorded evidence unavailable");
   if(token!==openSequence||!root.isConnected)return;
   if(v.plan.dataset_id!==d.dataset_id)throw Error("Recorded investigation differs from the active dataset");
   plan=v.plan;inputs=JSON.parse(JSON.stringify(plan.inputs));chosenStrategy=plan.strategy;stressValue=plan.stress;selected=plan.workload;recordId=Number(id);pilot=v.pilots[0]?.result||null;csv=null;
   handoffNotice=expected&&expected!==v.bundle_id?"Evidence changed since the register was loaded. Showing the current decision record.":"";
   render(3);
  }catch(e){if(token===openSequence)error(status,e);}
 }
 function discover(){
  heading(authoring?"Where is the avoidable workload?":viewer?"Recorded investment decisions":"Independent review queue",authoring?"Ranked by recorded fallback handling time. This is an investigation priority, not a causal diagnosis.":"Open a recorded investigation to inspect the evidence and current assessment. New investigations are created by analysts.");
  if(authoring){
  const grid=node("div",null,"investigation-priorities"),items=d.priorities.priorities;
  const total=items.reduce((a,b)=>a+b.contact_minutes,0),max=Math.max(1,...items.map(x=>x.contact_minutes));
  const lead=node("section",null,"workload-lead"),leadText=node("div"),leadStats=node("div",null,"workload-lead-stats");
  leadText.append(node("div","WORKLOAD / OBSERVED SAMPLE","eyebrow"),node("h3","Prioritise the work that is already reaching your teams"),node("p","Ranked by recorded fallback handling, not projected savings.","note"));
  leadStats.append(node("strong",num(total/60)),node("span","recorded handling hours"),node("small",items.length+" recorded failure categories"));
  lead.append(leadText,leadStats);body.append(lead);
  for(const item of items){
   const card=node("article",null,"investigation-priority"),rank=node("span",String(item.rank).padStart(2,"0"),"priority-rank"),copy=node("div",null,"priority-description"),measure=node("div",null,"priority-measure"),support=node("div",null,"priority-support");
   copy.append(node("h3",label(item.reason)),node("p",item.investigation,"note"));
   const bar=node("div",null,"priority-track"),fill=node("span");fill.style.width=(100*item.contact_minutes/max)+"%";bar.append(fill);
   measure.append(node("strong",num(item.contact_minutes/60)+" h"),bar,node("small",num(item.cases)+" cases / "+num(item.policies)+" policies"));
   support.append(node("strong",pct(item.cohorts.support.rate)),node("small",num(item.cohorts.support.affected)+" / "+num(item.cohorts.support.digital_starts)+" support digital starts"));
   card.append(rank,copy,measure,support);
   if(item.model_available)card.append(action("Investigate "+label(item.reason),()=>selectProblem(item)));
   else card.append(node("p","Instrumentation required","note"));grid.append(card);
  }
  body.append(grid);
  }
  if(d.history.length){
   const box=node("section",null,"investigation-resume"),[l,s]=fieldSelect("resume-investigation","Recorded investigation",d.history.map(x=>[String(x.id),"#"+x.id+" / "+label(x.reason)+" / "+label(x.status)])),status=node("p",null,"note");
   box.append(node("h3",authoring?"Resume recorded work":"Select an investigation"),l,action("Open recorded investigation",()=>openRecorded(s.value,status)),status);body.append(box);
  }else if(!authoring)body.append(node("p","No investigations have been recorded for the active dataset.","note"));
 }
 function design(){
  heading("Design a response",label(selected.reason)+" / "+num(selected.contact_minutes/60)+" recorded fallback hours. Compare technology and workforce changes under four operating conditions.");
  const form=node("form"),controls={},groups={};
  const grouped=node("div",null,"design-groups");
  for(const [key,title,description] of [["strategy","Strategy and stress","Select the alternative and severity of the adverse scenarios."],["demand","Demand and contact mix","Define the representative contact-centre shift."],["intervention","Technology and costs","Set assumed reach, success, additional review and investment."],["gates","Decision safeguards","Define minimum service, affordability and customer-outcome requirements."],["servicing_share","Transfer assumptions","Declare how much of each product queue is represented by servicing demand."]]){
   const section=node("fieldset",null,"design-fieldset"),grid=node("div",null,"assumption-grid");section.append(node("legend",title),node("p",description,"note"),grid);groups[key]=grid;grouped.append(section);
  }
  const [sl,strategy]=fieldSelect("investigation-strategy","Selected strategy",[["combined","Technology and roster"],["digital_only","Technology only"],["roster_only","Roster only"]]);strategy.value=chosenStrategy;groups.strategy.append(sl);
  function field(group,k,title,min,max,step){const [l,i]=fieldNumber(title,inputs[group][k],min,max,step);groups[group].append(l);controls[group+"."+k]=i;}
  for(const [k,t,min,max,step] of [["contacts","Daily contacts",0,1000,1],["home_share","Home contact share",0,1,.01],["home_handle","Home handling minutes",.1,80,.1],["motor_handle","Motor handling minutes",.1,80,.1],["patience","Mean patience minutes",.1,120,.1],["target","Answer target minutes",0,120,.1],["hourly_cost","Hourly cost (£)",0,500,.1]])field("demand",k,t,min,max,step);
  for(const [k,t,min,max,step] of [["reach","General reach",0,1,.01],["support_reach","Support cohort reach",0,1,.01],["success","Digital success",0,1,.01],["extra_failure_risk","Additional resolution risk",0,1,.001],["review_minutes","Review minutes",0,120,.1],["investment","Investment (£)",0,6000000,1],["monthly_cost","Monthly technology cost (£)",0,600000,1]])field("intervention",k,t,min,max,step);
  for(const [k,t,min,max,step] of [["min_service","Minimum service level",0,1,.01],["max_abandonment","Maximum abandonment",0,1,.01],["max_annual_cost_change","Maximum annual cost change (£)",-100000000,100000000,1],["max_missed_break_minutes","Maximum missed break minutes",0,4800,1],["max_resolution_loss_pp","Maximum resolution loss (pp)",0,100,.1]])field("gates",k,t,min,max,step);
  for(const k of ["home","motor"])field("servicing_share",k,label(k)+" servicing share",0,1,.01);
  const [annualLabel,annual]=fieldNumber("Annual representative shifts",inputs.annual_shifts,1,366,1);groups.demand.append(annualLabel);
  const [profileLabel,profile]=fieldSelect("investigation-profile","Demand profile",["uniform","morning_peak","split_peak"].map(k=>[k,label(k)]));profile.value=inputs.demand.profile;groups.demand.append(profileLabel);
  const [stressLabel,stress]=fieldNumber("Adverse scenario magnitude (0–0.5)",stressValue,0,.5,.01);groups.strategy.append(stressLabel);
  const a=rosterEditor("Investigation baseline",inputs.baseline),b=rosterEditor("Investigation proposal",inputs.proposal),pair=node("div",null,"roster-editors");pair.append(a.element,b.element);
  const settings=node("details",null,"roster-settings");settings.append(node("summary","Edit model assumptions and teams"),grouped,node("h3","Baseline and proposed rosters","guided-section-title"),pair);
  const status=node("p",null,"note"),run=node("button","Run planning and stress tests","action");run.type="submit";status.setAttribute("role","status");
  const searchOut=node("div");searchOut.id="guided-search-result";
  function readDesign(){for(const [path,i] of Object.entries(controls)){const [g,k]=path.split(".");inputs[g][k]=Number(i.value);}inputs.baseline=a.read();inputs.proposal=b.read();inputs.annual_shifts=Number(annual.value);inputs.demand.profile=profile.value;chosenStrategy=strategy.value;stressValue=Number(stress.value);return {inputs,strategy:chosenStrategy,stress:stressValue};}
  const searchButton=action("Search roster alternatives",async()=>{
    if(!form.reportValidity())return;
    const data=readDesign();
    if(data.strategy==="digital_only"){status.textContent="Choose a strategy that changes the roster before searching.";return;}
    const locked=[...form.querySelectorAll("input,select,button")],states=locked.map(v=>v.disabled);locked.forEach(v=>v.disabled=true);searchOut.replaceChildren();delete searchOut.dataset.state;status.textContent="Searching a bounded roster neighbourhood and screening the selected candidate…";
    try{
      const r=await evidenceRequest("/api/roster-search",{...data,budget:4});
      searchOut.append(node("h3",label(r.status)),node("p",r.evaluated+" of "+r.neighbourhood_size+" neighbouring rosters evaluated. Selection is based on all stress checks, then worst annual cost.","note"),table("Roster alternatives",["Change","Unmet checks","Worst service","Worst annual cost"],r.candidates.map(v=>[v.name,num(v.checks_failed),pct(v.worst_service),moneyExact(v.worst_cost_change)])));
      if(r.selected){searchOut.append(node("p","Selected: "+r.selected.name+". Holdout: "+label(r.holdout.status),"note"));if(r.status==="candidate_for_further_review")searchOut.append(action("Use screened roster",()=>{inputs.proposal=JSON.parse(JSON.stringify(r.selected.proposal));render(1);}));}
      searchOut.append(action("Export roster search",()=>exportFile("roster-search-"+r.search_id.slice(0,12)+".json",r.rawEvidence),true),node("p",r.limitations.join(" "),"note"));searchOut.dataset.state="loaded";status.textContent="Search complete. A new planning investigation is required before recording.";
    }catch(e){error(status,e);searchOut.dataset.state="error";}finally{locked.forEach((v,i)=>v.disabled=states[i]);applyRole();}
  },true);
  const summary=node("section",null,"design-summary");summary.setAttribute("aria-label","Current design assumptions");
  function summarize(){summary.replaceChildren();for(const [title,value] of [["Strategy",strategy.selectedOptions[0]?.textContent||"Choose strategy"],["Daily contacts",controls["demand.contacts"].value||"Not set"],["Annual shifts",annual.value||"Not set"],["Adverse magnitude",stress.value===""?"Not set":pct(Number(stress.value))],["Initial investment",controls["intervention.investment"].value===""?"Not set":moneyExact(Number(controls["intervention.investment"].value))]]){const cell=node("div");cell.append(node("small",title),node("strong",value));summary.append(cell);}}
  summarize();form.append(summary,settings,run,searchButton,status,searchOut);body.append(form,action("Back to priorities",()=>render(0),true));
  form.addEventListener("invalid",()=>{settings.open=true;},true);
  form.addEventListener("input",()=>{summarize();searchOut.replaceChildren();delete searchOut.dataset.state;});
  form.addEventListener("change",summarize);
  form.addEventListener("submit",async e=>{e.preventDefault();const data=readDesign();
   const controlsToLock=[...form.querySelectorAll("input,select,button")],states=controlsToLock.map(v=>v.disabled);controlsToLock.forEach(v=>v.disabled=true);status.textContent="Evaluating baseline and adverse scenarios…";
   try{plan=await evidenceRequest("/api/investigation-plan",{...data,numerical_profile:"decimal-log-v1"});recordId=null;pilot=null;render(2);}catch(e){error(status,e);}finally{controlsToLock.forEach((v,i)=>v.disabled=states[i]);applyRole();}
  });
 }
 function challenge(){
  heading("Challenge the selected strategy","The selected strategy must meet every decision check in every scenario. A failing screen remains visible and can be recorded for further work.");
  const verdict=node("div",null,"investigation-verdict decision-lead"),left=node("div"),right=node("div",null,"decision-lead-metrics");
  const allChecks=plan.checks.flatMap(x=>Object.values(x.checks)),passed=allChecks.filter(x=>x.status==="met").length;
  left.append(node("span","PLANNING SCREEN","eyebrow"),node("h3",label(plan.status)),node("p",label(plan.option)+" / "+label(plan.reason)+" · "+(plan.numerical_profile||"legacy-libm-v1"),"note"),node("p",passed===allChecks.length?"All modelled checks met. Independent verification is still required.":"Do not advance this proposal as a favourable business case. Inspect the failed checks before revising.","decision-advice"));
  for(const [value,title] of [[passed+" / "+allChecks.length,"checks met"],[allChecks.length-passed,"unmet or insufficient"],[Math.round(plan.stress*100)+"%","stress magnitude"]]){const m=node("div");m.append(node("strong",String(value)),node("small",title));right.append(m);}
  verdict.append(left,right);body.append(verdict);
  const alternatives=node("details",null,"guided-alternatives");alternatives.append(node("summary","Compare all four strategies under base conditions"),table("Base-condition comparison",["Strategy","Queue service P05","Abandonment P95","Annual cost change P95"],plan.scenarios[0].report.options.map(o=>[label(o.option),pct(o.metrics.service_level?.p05),pct(o.metrics.abandonment_rate?.p95),moneyExact(o.metrics.annual_cost_change.p95)])));
  const grid=node("div",null,"investigation-scenarios scenario-comparison");
  const scenarioHeader=node("div",null,"scenario-header");for(const t of ["Operating condition","Service P05","Abandonment P95","Annual cost P95","Checks met"])scenarioHeader.append(node("span",t));grid.append(scenarioHeader);
  for(const s of plan.scenarios){const o=s.report.options.find(x=>x.option===plan.strategy),m=o.metrics,card=node("article",null,"investigation-scenario"),passed=Object.values(o.checks).filter(x=>x.status==="met").length;
   card.append(node("h3",label(s.name)));
   for(const [value,title] of [[pct(m.service_level?.p05),"Service P05"],[pct(m.abandonment_rate?.p95),"Abandonment P95"],[moneyExact(m.annual_cost_change.p95),"Annual cost change P95"],[passed+" / "+Object.keys(o.checks).length,"Checks met"]]){const cell=node("div",null,"scenario-measure");cell.append(node("small",title),node("strong",value));card.append(cell);}
   grid.append(card);
  }
  body.append(node("h3","Performance under pressure","guided-section-title"),grid,alternatives);
  const [l,s]=fieldSelect("investigation-scenario","Inspect scenario",plan.scenarios.map(x=>[x.name,label(x.name)])),detail=node("div");
  function draw(){const checks=plan.checks.find(x=>x.scenario===s.value).checks,matrix=node("div",null,"workforce-gate-matrix");
  for(const [k,v] of Object.entries(checks)){const card=node("article",null,"workforce-gate"),head=node("div",null,"gate-heading"),values=node("dl"),fmt=k==="cost"?moneyExact:k==="breaks"?num:k.endsWith("_pp")?pp:pct;card.dataset.status=v.status;head.append(node("h4",label(k)),node("span",label(v.status),"gate-status"));for(const [name,value] of [["Calculated bound",v.value],["Required threshold",v.threshold]]){const e=node("div");e.append(node("dt",name),node("dd",value==null?"Not available":fmt(value)));values.append(e);}card.append(head,values);matrix.append(card);}detail.replaceChildren(matrix);}
  s.addEventListener("change",draw);const checkDetails=node("details",null,"guided-check-details");checkDetails.append(node("summary","Inspect all decision checks"),l,detail);body.append(checkDetails);draw();
  const status=node("p",null,"note"),record=action("Record investigation",async()=>{record.disabled=true;try{const result=await evidenceRequest("/api/investigation-plan",{inputs:plan.inputs,strategy:plan.strategy,stress:plan.stress,...(plan.numerical_profile?{numerical_profile:plan.numerical_profile}:{}),evidence_id:plan.evidence_id});recordId=result.audit.id;if(!d.history.some(v=>v.id===recordId))d.history.unshift({id:recordId,reason:plan.reason,strategy:plan.strategy,status:plan.status});render(3);}catch(e){error(status,e);record.disabled=false;applyRole();}});
  const actions=node("div",null,"guided-decision-actions");actions.append(record,action("Export planning evidence",()=>exportFile("investigation-"+plan.evidence_id.slice(0,12)+".json",plan.rawEvidence),true),action("Revise design",()=>render(1),true));body.append(actions,status,node("p",plan.limitations.join(" "),"note"));
 }
 function verify(){
  heading("Verify and preserve the evidence","Recorded investigation #"+recordId+" / "+label(plan.reason)+". Supplied synthetic observations cannot clear failed planning gates.");
  if(handoffNotice){const notice=node("p",handoffNotice,"handoff-notice");notice.setAttribute("role","status");body.append(notice);handoffNotice="";}
  const gateCount=plan.checks.flatMap(s=>Object.values(s.checks)),met=gateCount.filter(g=>g.status==="met").length;
  const lead=node("div",null,"verify-lead");lead.append(node("div","PLANNING POSITION","eyebrow"),node("h3",label(plan.status)),node("p",met+" of "+gateCount.length+" planning checks met. No deployment authorised.","note"));body.append(lead);
  const reviewBox=guidedReviewPanel(recordId);body.append(reviewBox);
  if(!viewer)body.append(planSensitivityPanel(recordId,()=>reviewBox.refresh()));
  if(!authoring){body.append(node("p",viewer?"Read-only evidence access. New calculations and observations are managed by analysts.":"Review the recorded evidence; analysts are responsible for recording new observations.","note"),action("Return to recorded investigations",()=>render(0),true));return;}
  if(plan.strategy==="roster_only"){body.append(node("p","A digital servicing pilot cannot validate a roster-only decision. Workforce observations are required."),action("Return to priorities",()=>render(0),true));return;}
  const [l,fixture]=fieldSelect("investigation-fixture","Synthetic benchmark fixture",[["harm","Customer outcome deterioration"],["small","Insufficient observations"],["safe","Favourable fixture"],["no_benefit","No demonstrated benefit"]]),status=node("p",null,"note"),file=node("input"),fl=node("label","Supply product-specific synthetic CSV"),results=node("div");file.type="file";file.accept=".csv";file.id="investigation-csv";fl.append(file);status.id="investigation-pilot-status";status.setAttribute("role","status");results.id="investigation-pilot-result";
  body.append(l,action("Download synthetic pilot fixture",async()=>{try{const r=await fetch("/api/investigation-template?"+new URLSearchParams({id:recordId,scenario:fixture.value}));if(!r.ok)throw Error((await r.json()).error);exportFile("investigation-pilot-"+fixture.value+".csv",await r.text(),"text/csv");}catch(e){error(status,e);}},true),fl);
  function show(){
   results.replaceChildren(node("h3",label(pilot.decision_status)));if(pilot.rawEvidence)results.append(action("Export pilot evidence",()=>exportFile("investigation-pilot-"+pilot.evidence_id.slice(0,12)+".json",pilot.rawEvidence),true));
   const grid=node("div",null,"investigation-scenarios");for(const [product,v] of Object.entries(pilot.products)){const c=node("article",null,"investigation-scenario");c.append(node("h3",label(product)),node("strong",label(v.evaluation.status)),node("p",num(v.observation_count)+" observations","note"));grid.append(c);}results.append(grid,node("p",pilot.limitations.join(" "),"note"));
  }
  const evaluate=action("Evaluate supplied pilot",async()=>{evaluate.disabled=true;file.disabled=true;save.disabled=true;pilot=null;try{if(!file.files.length||file.files[0].size>600000)throw Error("Choose a synthetic CSV under 600 KB");csv=await file.files[0].text();pilot=await evidenceRequest("/api/investigation-pilot",{investigation_id:recordId,csv});show();save.disabled=false;results.dataset.state="loaded";}catch(e){error(status,e);results.dataset.state="error";}finally{evaluate.disabled=false;file.disabled=false;applyRole();}});
  const save=action("Record investigation pilot",async()=>{save.disabled=true;try{const r=await evidenceRequest("/api/investigation-pilot",{investigation_id:recordId,csv,evidence_id:pilot.evidence_id});status.textContent="Recorded pilot #"+r.audit.id;status.dataset.state="recorded";reviewBox.refresh();}catch(e){error(status,e);save.disabled=false;}finally{applyRole();}});save.disabled=true;
  file.addEventListener("change",()=>{pilot=null;csv=null;results.replaceChildren();delete results.dataset.state;save.disabled=true;});
  body.append(evaluate,save,results,status,action("Return to priorities",()=>render(0),true));if(pilot)show();
 }
 root.append(steps,body);render(0);
 if(intent){
  const status=node("p",null,"handoff-notice");status.setAttribute("role","status");
  if(intent.dataset_id!==d.dataset_id){status.textContent="The source dataset changed. Select a problem or recorded investigation again.";body.prepend(status);}
  else if(Number.isSafeInteger(intent.id)&&intent.id>0){status.textContent="Opening recorded investigation #"+intent.id+"…";body.prepend(status);openRecorded(intent.id,status,intent.bundle_id);}
  else if(typeof intent.reason==="string"){const item=d.priorities.priorities.find(x=>x.reason===intent.reason);if(!selectProblem(item)){status.textContent="This problem is unavailable for planning in the current dataset or role.";body.prepend(status);}}
 }
 return root;
}

function guidedReviewPanel(id){
 const p=node("section",null,"guided-review-panel"),status=node("p",null,"note"),details=node("div");
 status.setAttribute("role","status");
 p.append(node("div","DECISION RECORD","eyebrow"),node("h3","Recorded evidence and reviewer assessment"),status,details);
 const exportRow=node("div",null,"guided-export-row");
 for(const [format,title] of [["html","Download management brief"],["json","Export complete decision record"]]){
  const b=node("button",title,"secondary-action");b.type="button";b.addEventListener("click",async()=>{try{const r=await fetch("/api/investigation-brief?"+new URLSearchParams({id,format}));if(!r.ok)throw Error((await r.json()).error);exportFile("insurflow-decision-"+id+"."+format,await r.text(),format==="html"?"text/html":"application/json");}catch(e){status.textContent=e.message;}});exportRow.append(b);
 }p.append(exportRow);
 let sequence=0;
 p.refresh=async()=>{
  const token=++sequence;
  try{const r=await fetch("/api/investigation?id="+id),d=await r.json();if(!r.ok)throw Error(d.error);if(token!==sequence)return;
  const state=node("div",null,"review-overview");state.append(node("p","Review state: "+label(d.decision),"review-state"),node("p",num(d.pilots.length)+" recorded pilot(s) / "+num(d.reviews.length)+" reviewer assessment(s)","note"),node("p","Assumption challenges: "+label(d.sensitivity_status)+" / "+num(d.sensitivities.length)+" recorded","note"));
  details.replaceChildren(state);
  const history=node("details",null,"review-history");history.append(node("summary","Inspect recorded evidence and review history"));
  if(d.sensitivities.length)history.append(table("Recorded sensitivity",["ID","Scenario","Outcome"],d.sensitivities.map(e=>["#"+e.id,label(e.result.scenario),label(e.status)])));
  if(d.pilots.length)history.append(table("Recorded pilots",["ID","Outcome","Recorded (UTC)"],d.pilots.map(e=>["#"+e.id,label(e.result.decision_status),e.recorded_at.slice(0,19).replace("T"," ")])));
  for(const e of d.reviews){const card=node("article",null,"guided-review-note");card.append(node("strong","#"+e.id+" / "+e.result.reviewer+" / "+label(e.status)),node("p",e.result.note),node("p",e.recorded_at,"note"));history.append(card);}
  const latest=d.reviews.reduce((a,b)=>!a||b.id>a.id?b:a,null);if(latest){const summary=node("div",null,"latest-review");summary.append(node("strong","Latest assessment #"+latest.id+" · "+label(latest.status)),node("p",latest.result.note),node("small",latest.result.reviewer+" · "+latest.recorded_at.slice(0,19).replace("T"," ")));details.append(summary);}
  details.append(history);
  if(accessContext.secure&&accessContext.identity?.role==="reviewer"){
   const f=node("form",null,"review-form"),[pl,pilot]=fieldSelect("guided-review-pilot","Recorded pilot",[["","No selected pilot"],...d.pilots.map(e=>[String(e.id),"#"+e.id+" / "+label(e.result.decision_status)])]),[vl,verdict]=fieldSelect("guided-review-verdict","Reviewer assessment",[["needs_work","Needs further work"],["candidate_for_further_review","Candidate for further review"]]),nl=node("label","Review note"),note=node("textarea"),b=node("button","Record guided review","action");
   note.id="guided-review-note";note.required=true;note.maxLength=500;note.rows=3;nl.append(note);b.type="submit";f.append(pl,vl,nl,b);details.append(f);
   f.addEventListener("submit",async e=>{e.preventDefault();b.disabled=true;try{const v=await evidenceRequest("/api/investigation-review",{investigation_id:id,pilot_id:pilot.value?Number(pilot.value):null,verdict:verdict.value,note:note.value,expected_bundle_id:d.bundle_id});status.textContent="Recorded guided review #"+v.audit.id;await p.refresh();}catch(err){status.textContent=err.message;b.disabled=false;}});
  }else details.append(node("p",accessContext.secure?"A separate reviewer account records assessments.":"Sign in using an authenticated reviewer account to record an assessment.","note"));
  }catch(e){status.textContent=e.message;}
 };p.refresh();return p;
}

function planSensitivityPanel(id,onRecorded){
 const p=node("details",null,"plan-sensitivity"),summary=node("summary","Challenge recorded model assumptions"),status=node("p",null,"note"),out=node("div");
 status.setAttribute("role","status");out.id="plan-sensitivity-result";
 const [l,s]=fieldSelect("plan-sensitivity-scenario","Recorded scenario",[["base","Base conditions"],["compound_pressure","Compound pressure"]]);
 const run=node("button","Run recorded sensitivity","action");run.type="button";
 p.append(summary,node("p","Compare the recorded strategy using different queue routing and handling-time assumptions. Record both scenarios before a favourable review. Recording additional evidence makes earlier reviews historical.","note"),l,run,status,out);
 s.addEventListener("change",()=>{out.replaceChildren();delete out.dataset.state;status.textContent="";});
 run.addEventListener("click",async()=>{
  run.disabled=true;s.disabled=true;out.replaceChildren();delete out.dataset.state;status.textContent="Replaying the recorded scenario and alternative assumptions…";
  try{const r=await evidenceRequest("/api/plan-sensitivity",{investigation_id:id,scenario:s.value});
   const comparison=node("div",null,"sensitivity-comparison");
   const header=node("div",null,"sensitivity-header");for(const t of ["Assumption","Service P05","Home P05","Motor P05","Abandonment P95","Annual cost P95","Unmet"])header.append(node("span",t));comparison.append(header);
   for(const v of r.variants){const m=v.selected.metrics,row=node("article",null,"sensitivity-row");row.append(node("h4",label(v.distribution)+" / "+label(v.routing)));
    for(const [title,value] of [["Service P05",pct(m.service_level?.p05)],["Home P05",pct(m.home_service_level?.p05)],["Motor P05",pct(m.motor_service_level?.p05)],["Abandonment P95",pct(m.abandonment_rate?.p95)],["Annual cost P95",moneyExact(m.annual_cost_change.p95)],["Unmet checks",String(v.unmet_checks.length)]]){const cell=node("div");cell.append(node("small",title),node("strong",value));row.append(cell);}comparison.append(row);}
   out.append(node("h3",label(r.status)),comparison,node("p",r.limitations.join(" "),"note"));
   const b=node("button","Export recorded sensitivity","secondary-action");b.type="button";b.addEventListener("click",()=>exportFile("plan-sensitivity-"+r.report_id.slice(0,12)+".json",r.rawEvidence));out.append(b);const record=node("button","Record sensitivity evidence","action");record.type="button";record.addEventListener("click",async()=>{record.disabled=true;s.disabled=true;run.disabled=true;try{const saved=await evidenceRequest("/api/plan-sensitivity",{investigation_id:id,scenario:r.scenario,evidence_id:r.report_id});status.textContent="Recorded sensitivity #"+saved.audit.id;await onRecorded();}catch(e){status.textContent=e.message;record.disabled=false;}finally{s.disabled=false;run.disabled=false;applyRole();}});if(!accessContext.secure||accessContext.identity?.role==="analyst")out.append(record);out.dataset.state="loaded";status.textContent="Original scenario replay matched the recorded evidence.";
  }catch(e){status.textContent=e.message;out.dataset.state="error";}finally{run.disabled=false;s.disabled=false;applyRole();}
 });return p;
}
