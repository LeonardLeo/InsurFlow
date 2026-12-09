"use strict";
function composeOverview(c){
 const findings=c.querySelector(".findings"),monitor=c.querySelector(".monitoring-panel"),priority=c.querySelector(".priority-panel");
 if(!findings||!monitor||!priority)return;
 const review=node("div",null,"executive-review");
 const left=node("div",null,"executive-trends"),charts=[...c.children].filter(e=>e.classList.contains("visual"));
 c.insertBefore(review,findings);left.append(monitor,...charts);review.append(findings,left,priority);
}
function contractPanel(){
 const p=node("section",null,"panel contract-panel"),out=node("div"),status=node("p",null,"note");
 p.append(node("div","CONTRACT PROJECTION","eyebrow"),node("h2","Policy amendments and premium impact"),node("p","Illustrative contractual values. Original policy records, invoices and receipts are unchanged.","note"),status,out);
 status.setAttribute("role","status");out.id="contract-result";
 fetch("/api/contracts").then(async r=>{const d=await r.json();if(!r.ok)throw Error(d.error);const t=d.totals;
 out.append(metrics([["Amended policies",num(t.amended_policies)],["Contract versions",num(t.versions)],["Projected net adjustment",moneyExact(t.net_adjustment_pence/100)]]));
 if(!d.preview.length){status.textContent="No policies available.";return;}
 const [l,s]=fieldSelect("contract-policy","Policy reference",d.preview.map(r=>[r.policy_id,r.policy_id+" · "+r.versions+" versions"]));
 const b=node("button","Inspect contract versions","action"),detail=node("div");b.type="button";detail.id="contract-detail";
 out.append(l,b,detail,node("p",d.limitations.join(" "),"note"));status.textContent="Choose a policy to inspect.";
 let token=0;
 function show(r){
 const rows=r.versions.map(v=>[num(v.version),v.effective_from,v.effective_to,moneyExact(v.state.annual_premium_pence/100),moneyExact(v.state.excess_pence/100),moneyExact(v.state.cover_limit_pence/100),v.state.risk_zone,v.state.contact_channel]);
 detail.replaceChildren(metrics([["Base earned premium",moneyExact(r.base_earned_pence/100)],["Amended earned premium",moneyExact(r.amended_earned_pence/100)],["Net adjustment",moneyExact(r.net_adjustment_pence/100)]]),table("Effective contract versions",["Version","From","To (exclusive)","Annual premium","Excess","Cover limit","Risk zone","Contact"],rows),table("Signed premium adjustments",["Effective date","Amendment","Remaining days","Debit / credit"],r.adjustments.map(a=>[a.effective_date,a.amendment_ids.join(", "),num(a.remaining_covered_days),moneyExact(a.adjustment_pence/100)])),node("p",r.limitations.join(" "),"note"));
 }
 b.addEventListener("click",async()=>{const id=++token;b.disabled=true;s.disabled=true;delete detail.dataset.state;status.textContent="Loading contract…";
 try{const res=await fetch("/api/contracts?policy_id="+encodeURIComponent(s.value)),r=await res.json();if(!res.ok)throw Error(r.error);if(id!==token)return;
 show(r);
 if(readOnlyViewer()){detail.dataset.state="loaded";status.textContent="Read-only contract projection loaded.";return;}
 const form=node("form",null,"contract-form"),g=node("div",null,"assumption-grid");
 const dateLabel=node("label","Effective date"),when=node("input");when.type="date";when.required=true;when.min=r.policy.start;const end=new Date(r.policy.end+"T00:00:00Z");end.setUTCDate(end.getUTCDate()-1);when.max=end.toISOString().slice(0,10);when.value=r.policy.start;dateLabel.append(when);
 const [pl,premium]=fieldNumber("New annual premium (£)",r.initial.annual_premium_pence/100,0,1000000,.01);
 const [el,excess]=fieldNumber("New excess (£)",r.initial.excess_pence/100,0,1000000000,.01);
 const [cl,cover]=fieldNumber("New cover limit (£)",r.initial.cover_limit_pence/100,.01,1000000000,.01);
 const [zl,zone]=fieldSelect("preview-zone","Risk zone",[["A","A"],["B","B"],["C","C"]]);
 const [hl,channel]=fieldSelect("preview-contact","Contact channel",[["email","Email"],["phone","Phone"],["post","Post"]]);
 const run=node("button","Preview hypothetical amendment","action"),preview=node("div");preview.id="contract-preview";run.type="submit";
 g.append(dateLabel,pl,el,cl,zl,hl);form.append(node("h3","Model an alternative amendment"),node("p","This replaces the illustrative amendment history with a single hypothetical change to the original contract. It does not save or alter any source records.","note"),g,run,preview);detail.append(form);
 form.addEventListener("submit",async e=>{e.preventDefault();run.disabled=true;s.disabled=true;b.disabled=true;delete preview.dataset.state;preview.textContent="Recalculating…";
 try{const v=await evidenceRequest("/api/contract-preview",{policy_id:r.policy_id,amendments:[{id:"hypothetical",date:when.value,changes:{annual_premium_pence:Math.round(Number(premium.value)*100),excess_pence:Math.round(Number(excess.value)*100),cover_limit_pence:Math.round(Number(cover.value)*100),risk_zone:zone.value,contact_channel:channel.value}}]});
 preview.replaceChildren(metrics([["Base earned",moneyExact(v.base_earned_pence/100)],["Amended earned",moneyExact(v.amended_earned_pence/100)],["Net debit / credit",moneyExact(v.net_adjustment_pence/100)]]),node("p","Hypothetical preview only. No invoice or refund issued.","note"),rebillingDetail(v.rebilling));preview.dataset.state="loaded";
 }catch(err){preview.textContent=err.message;preview.dataset.state="error";}finally{run.disabled=false;s.disabled=false;b.disabled=false;}});
 detail.dataset.state="loaded";status.textContent="Contract projection loaded.";
 }catch(err){status.textContent=err.message;detail.dataset.state="error";}finally{b.disabled=false;s.disabled=false;}});
 out.dataset.state="loaded";
 }).catch(err=>{status.textContent="Unable to load contract projection: "+err.message;out.dataset.state="error";});
 return p;
}
function stressPanel(d){
 if(readOnlyViewer())return readOnlyPanel("stress-panel","Stress and search evidence","New model searches require an analyst or reviewer. Inspect the recorded guided investigation.");
 const p=node("section",null,"panel stress-panel");
 p.append(node("div","ROBUST DECISION SEARCH","eyebrow"),node("h2","Find feasible staffing and technology combinations"),node("p","Search a bounded staffing grid under base conditions, demand pressure, technology underperformance and both pressures together. All gates must pass in all four scenarios.","note"));
 const f=node("form"),g=node("div",null,"assumption-grid"),l=node("label","Candidate staffing levels (comma separated)"),agents=node("input");
 const current=d.options.find(o=>o.option==="current").agents;
 const alternative=d.options.find(o=>o.option==="staffing_only").agents;
 agents.id="stress-agents";agents.required=true;agents.value=[...new Set([alternative,current,Math.min(200,current+2),Math.min(200,current+4)])].sort((a,b)=>a-b).join(",");l.append(agents);
 const [sl,stress]=fieldNumber("Stress magnitude (0–0.5)",.2,0,.5,.05);
 const [al,service]=fieldNumber("Minimum service level (0–1)",.8,0,1,.01);
 const [bl,abandonment]=fieldNumber("Maximum abandonment (0–1)",.1,0,1,.01);
 const [cl,cost]=fieldNumber("Maximum annual cost change (£)",0,-10000000,10000000,1);
 const run=node("button","Search feasible combinations","action"),status=node("p",null,"note"),out=node("div");run.type="submit";status.setAttribute("role","status");out.id="stress-result";
 g.append(l,sl,al,bl,cl);f.append(g,run);p.append(f,status,out);
 f.addEventListener("input",()=>{out.replaceChildren();delete out.dataset.state;status.textContent="Inputs changed. Run a new search.";});
 f.addEventListener("submit",async e=>{e.preventDefault();run.disabled=true;for(const i of g.querySelectorAll("input"))i.disabled=true;out.replaceChildren();delete out.dataset.state;status.textContent="Evaluating candidate strategies across four scenarios…";
 try{
 const plan={reason:d.reason,strategy:"combined",demand:d.demand,intervention:d.intervention,current_agents:current,alternative_agents:alternative,servicing_share:d.servicing_share,annual_shifts:d.annual_shifts,gates:{min_service_level:Number(service.value),max_abandonment:Number(abandonment.value),max_annual_cost_change:Number(cost.value)}};
 const r=await evidenceRequest("/api/stress-search",{plan,agents:agents.value.split(",").map(s=>Number(s.trim())),stress:Number(stress.value)});
 const verdict=node("section",null,"evidence-summary");
 verdict.append(node("h3",label(r.status)),metrics([["Candidates",num(r.candidates.length)],["Feasible in all scenarios",num(r.feasible_count)],["Lowest worst-case cost candidate",r.selected?label(r.selected.strategy)+" / "+r.selected.agents+" agents":"None"]]));
 out.append(verdict,table("Robust candidate comparison",["Strategy","Agents","Worst service","Worst abandonment","Worst cost change","Failed gates","Screen"],r.candidates.map(c=>[label(c.strategy),num(c.agents),pct(c.worst_service_p05),pct(c.worst_abandonment_p95),money(c.worst_cost_change_p95),num(c.failed_checks),c.feasible?"Feasible":"Review"])));
 const [dl,ds]=fieldSelect("stress-candidate","Inspect a candidate",r.candidates.map((c,i)=>[String(i),label(c.strategy)+" / "+c.agents+" agents"]));
 const detail=node("div");function draw(){const v=r.candidates[Number(ds.value)];detail.replaceChildren(table("Scenario-by-scenario checks",["Scenario","Service P05","Abandonment P95","Cost P95","Unmet gates"],v.scenarios.map(s=>[label(s.scenario),pct(s.service_p05),pct(s.abandonment_p95),money(s.cost_change_p95),Object.entries(s.checks).filter(([k,v])=>v!=="met").map(([k])=>label(k)).join(", ")||"None"])));}
 ds.addEventListener("change",draw);out.append(dl,detail);draw();
 const download=node("button","Export stress search","secondary-action");download.type="button";download.addEventListener("click",()=>exportFile("stress-search-"+r.search_id.slice(0,12)+".json",r.rawEvidence));out.append(download,node("p",r.limitations.join(" "),"note"));out.dataset.state="loaded";status.textContent="Search complete. No deployment authorised.";
 }catch(err){out.dataset.state="error";status.textContent="Unable to search: "+err.message;}finally{run.disabled=false;for(const i of g.querySelectorAll("input"))i.disabled=false;}});
 return p;
}
