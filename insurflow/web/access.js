"use strict";
let accessContext={secure:false,identity:{username:"local-demo",role:"analyst"}};
async function sessionContext(){
 try{
 const r=await fetch("/api/session"),d=await r.json();if(!r.ok)throw Error("Session unavailable");accessContext=d;
 if(d.secure&&!d.identity){location.replace("/");return;}
 const p=$("session-context");p.replaceChildren();
 if(d.secure){p.append(node("span",d.identity.username+" / "+label(d.identity.role),"session-label"));const b=node("button","Sign out","session-logout");b.type="button";b.addEventListener("click",async()=>{await fetch("/api/logout",{method:"POST",headers:{"Content-Type":"application/json"},body:"{}"});location.replace("/");});p.append(b);}
 else p.append(node("span","Unsealed demo","session-label"));
 applyRole();
 }catch(err){$("session-context").textContent="Session unavailable";}
}
function readOnlyViewer(){return accessContext.secure&&accessContext.identity?.role==="viewer";}
function readOnlyPanel(className,title,copy,historyKind){const p=node("section",null,"panel "+className);p.append(node("h2",title),node("p",copy,"note"));if(historyKind)refreshHistory(historyKind,p);return p;}
function applyRole(){
 if(!accessContext.secure||!accessContext.identity)return;
 if(readOnlyViewer())$("custom-settings").hidden=true;
 const role=accessContext.identity.role;
 const recordNames=new Set(["Record dossier","Record investment case","Record supplied pilot","Record pilot evidence","Run reconciliation","Record investigation","Record investigation pilot","Record sensitivity evidence"]);
 const modelNames=new Set(["Preview investment evidence","Evaluate supplied observations","Preview hypothetical amendment","Search feasible combinations","Compare intraday rosters","Run connected comparison","Run planning and stress tests","Evaluate supplied pilot","Search roster alternatives","Run recorded sensitivity","Build evidence dossier","Run staffing comparison","Compare investment strategies"]);
 for(const b of document.querySelectorAll("#content button")){
  const name=b.textContent.trim();
  if((role!=="analyst"&&recordNames.has(name))||(role==="viewer"&&modelNames.has(name))){
   b.dataset.roleBlocked="true";if(!b.disabled)b.disabled=true;b.title="Your role cannot perform this action";
  }
 }
}
function assurancePanel(){
 const p=node("section",null,"panel assurance-panel");
 p.append(node("div","EVIDENCE GOVERNANCE","eyebrow"),node("h2","Investigation integrity"));
 const status=node("p","Checking history…","note");p.append(status);
 fetch("/api/audit-integrity").then(async r=>{const d=await r.json();if(!r.ok)throw Error(d.error);
 p.append(metrics([["History status",label(d.status)],["Sealed records",num(d.entries)],["Chain head",d.head_mac?d.head_mac.slice(0,12):"Not sealed"]]),node("p",d.limitations.join(" "),"note"));status.textContent="History check complete.";if(d.status==="verified"){const save=node("button","Export audit checkpoint","secondary-action");save.type="button";save.addEventListener("click",()=>exportFile("insurflow-audit-checkpoint.json",JSON.stringify({entries:d.entries,head_mac:d.head_mac},null,2)));const form=node("form"),l=node("label","Previously retained checkpoint"),file=node("input"),check=node("button","Check retained checkpoint","action"),out=node("p",null,"note");file.type="file";file.accept=".json";l.append(file);check.type="submit";form.append(l,check,out);form.addEventListener("submit",async e=>{e.preventDefault();try{if(!file.files.length||file.files[0].size>4096)throw Error("Choose a checkpoint JSON file under 4 KB");const v=JSON.parse(await file.files[0].text());const r=await fetch("/api/audit-checkpoint?"+new URLSearchParams({entries:v.entries,head_mac:v.head_mac})),a=await r.json();if(!r.ok)throw Error(a.error);out.textContent=label(a.status);}catch(err){out.textContent=err.message;}});p.append(save,node("p","Keep checkpoints outside this database. A retained trusted head can detect subsequent truncation.","note"),form);}
 }).catch(err=>{status.textContent=err.message;});
 return p;
}
function reviewPanel(){
 const p=node("section",null,"panel review-panel");
 p.append(node("div","ACCOUNTABLE REVIEW","eyebrow"),node("h2","Review recorded investment evidence"),node("p","A reviewer may request further work or identify a candidate for further review. This never authorises deployment.","note"));
 const status=node("p",null,"note");status.setAttribute("role","status");p.append(status);
 const [il,investment]=fieldSelect("review-investment","Recorded investment",[]),[pl,pilot]=fieldSelect("review-pilot","Supplied pilot",[]),[vl,verdict]=fieldSelect("review-verdict","Review outcome",[["needs_work","Needs further work"],["candidate_for_further_review","Candidate for further review"]]);
 const nl=node("label","Review note (synthetic research only)"),note=node("textarea");note.id="review-note";note.required=true;note.maxLength=500;note.rows=3;nl.append(note);
 const form=node("form"),grid=node("div",null,"assumption-grid"),b=node("button","Record independent review","action");b.type="submit";b.disabled=true;grid.append(il,pl,vl,nl);form.append(grid,b);p.append(form);
 let investments=[],pilots=[];
 function updatePilots(){pilot.replaceChildren();const empty=node("option","No supplied pilot");empty.value="";pilot.append(empty);const entry=investments.find(e=>String(e.id)===investment.value);for(const e of pilots.filter(e=>entry&&e.result.investment_evidence_id===entry.result.evidence_id)){const o=node("option","#"+e.id+" · "+label(e.status));o.value=String(e.id);pilot.append(o);}}
 investment.addEventListener("change",updatePilots);
 Promise.all(["investment","supplied_pilot"].map(k=>fetch("/api/history?kind="+k+"&limit=100").then(async r=>{const d=await r.json();if(!r.ok)throw Error(d.error);return d.entries;}))).then(([i,pil])=>{investments=i;pilots=pil;for(const e of i){const o=node("option","#"+e.id+" · "+label(e.result.reason)+" / "+label(e.result.option));o.value=String(e.id);investment.append(o);}updatePilots();b.disabled=!i.length;status.textContent=i.length?"Select recorded evidence.":"No recorded investment cases.";}).catch(err=>{status.textContent=err.message;});
 const history=node("div");p.append(history);refreshHistory("review",history);
 form.addEventListener("submit",async e=>{e.preventDefault();b.disabled=true;try{const r=await evidenceRequest("/api/review",{investment_id:Number(investment.value),pilot_id:pilot.value?Number(pilot.value):null,verdict:verdict.value,note:note.value});status.textContent="Recorded review #"+r.audit.id;await refreshHistory("review",history);}catch(err){status.textContent=err.message;}finally{b.disabled=false;}});
 return p;
}

function startAccess(){new MutationObserver(applyRole).observe(document.getElementById("content"),{childList:true,subtree:true,attributes:true,attributeFilter:["disabled"]});return sessionContext();}

// Named task groups retain every specialist panel without forcing a long report.
const workspacePreferences=new Map();
const workspaceSections={
 overview:[["summary","Operating review","Understand the book and identify the next investigation."],["book","Book and retention","Inspect payment and conversion evidence."],["register","Recorded decisions","Inspect current evidence blockers and review status for recent investigations."],["history","Fictional payment and claims history","Inspect dated original and hypothetical renewal transactions, amendments and claim outcomes."],["risk","Claims risk and customer demand","Inspect the separate severity, reported-case reserve and paired demand scenario."]],
 diagnosis:[["summary","Failure review","Compare recorded failure categories and their workload."],["journeys","Journey explorer","Inspect observed activity sequences and transitions."]],
 linked:[["summary","Servicing outcomes","Review the selected product and customer cohort."],["monitor","Historical change","Compare equal historical windows and investigate changes."],["policy","Policy investigation","Inspect individual linked policy records and timelines."]],
 decisions:[["summary","Compare interventions","Compare conditional capacity value and resolution outcomes."],["evidence","Decision dossier","Build and preserve a selected intervention's supporting evidence."]],
 staffing:[["summary","Capacity comparison","Compare aggregate staffing alternatives under the stated demand."],["roster","Intraday rosters","Design skill-based teams, shifts and breaks."]],
 joint:[["summary","Business case","Compare the base investment alternatives and their costs."],["connected","Connected workforce","Combine technology assumptions with intraday rosters."],["stress","Search and stress","Explore alternative configurations under adverse conditions."],["evidence","Evidence record","Preserve a selected investment and its planning checks."]],
 ledger:[["summary","Billing overview","Reconcile projected term and instalment balances."],["contracts","Contract amendments","Inspect effective versions and signed premium adjustments."],["rebilling","Repriced instalments","Examine the amendment-aware charge schedule."],["temporal","As-of billing replay","Inspect how late-known changes affect fictional obligations and cash."],["records","Projected records","Inspect individual term and invoice previews."]],
 verification:[["summary","Simulated pilot","Inspect the illustrative experiment and its cohort outcomes."],["supplied","Supplied observations","Evaluate separately supplied synthetic pilot observations."],["review","Reviewer assessment","Review recorded investment evidence with a separate account."]],
 integration:[["summary","Source reconciliation","Inspect the pinned source and reconciled table inventory."],["faults","Fault investigation","Test controlled source failure scenarios."],["integrity","Evidence integrity","Verify the retained evidence history."]]
};
function taskGroup(view,child,title){
 const has=k=>child.classList.contains(k);
 if(view==="overview"&&has("decision-register"))return "register";
 if(view==="overview"&&title==="Fictional payment and claims history")return "history";
 if(view==="overview"&&has("market-risk"))return "risk";
 if(view==="overview"&&["Payment and retention","Conversion by product"].includes(title))return "book";
 if(view==="diagnosis"&&(has("journey-explorer")||title==="Most frequent observed journeys"))return "journeys";
 if(view==="linked"&&has("monitoring-panel"))return "monitor";
 if(view==="linked"&&(title==="Investigate a linked policy"||title==="Policy investigation preview"))return "policy";
 if(view==="decisions"&&has("evidence-panel"))return "evidence";
 if(view==="staffing"&&has("workforce-panel"))return "roster";
 if(view==="joint"&&has("connected-workforce-panel"))return "connected";
 if(view==="joint"&&has("stress-panel"))return "stress";
 if(view==="joint"&&has("investment-evidence"))return "evidence";
 if(view==="ledger"&&has("contract-panel"))return "contracts";
 if(view==="ledger"&&has("rebilling-panel"))return "rebilling";
 if(view==="ledger"&&has("temporal-billing-panel"))return "temporal";
 if(view==="ledger"&&["Policy term preview (first 20)","Invoice preview (first 30)"].includes(title))return "records";
 if(view==="verification"&&has("supplied-pilot"))return "supplied";
 if(view==="verification"&&has("review-panel"))return "review";
 if(view==="integration"&&has("incident-panel"))return "faults";
 if(view==="integration"&&has("assurance-panel"))return "integrity";
 return "summary";
}
function workspaceOutline(view,content){
 const target=$("workspace-outline");target.replaceChildren();target.hidden=true;
 const config=workspaceSections[view];
 if(!config)return;
 const named=[];
 for(const child of content.children){
  const heading=child.querySelector("h2");
  const title=child.classList.contains("metrics")?"Key measures":child.classList.contains("visual-grid")?"Performance charts":child.classList.contains("executive-review")?"Executive investigation brief":heading?.textContent||"Supporting context";
  // Keep standalone modelling caveats visible under every focus.
  if(child.classList.contains("note"))continue;
  named.push({panel:child,title,group:taskGroup(view,child,title)});
 }
 if(named.length<2)return;
 const available=config.filter(([id])=>named.some(n=>n.group===id));
 const groups=node("div",null,"workspace-task-nav");groups.setAttribute("role","group");groups.setAttribute("aria-label","Workspace tasks");
 const title=node("h2",null,"workspace-task-title"),help=node("p",null,"workspace-task-description"),count=node("span",null,"outline-count");
 const labelEl=node("label","Focus this workspace"),select=node("select");select.id="workspace-focus";labelEl.htmlFor=select.id;
 count.setAttribute("role","status");count.setAttribute("aria-atomic","true");
 title.id="workspace-task-title";help.id="workspace-task-help";select.setAttribute("aria-describedby",help.id);
 const all=node("option","All sections");all.value="all";select.append(all);
 const groupOptions=node("optgroup");groupOptions.label="Task sections";
 const buttons=[];
 for(const [id,name] of available){
  const o=node("option",name);o.value="group:"+id;groupOptions.append(o);
  const b=node("button",name,"workspace-task");b.type="button";b.dataset.focus=o.value;b.setAttribute("aria-pressed","false");groups.append(b);buttons.push(b);
 }
 select.append(groupOptions);
 const panels=node("optgroup");panels.label="Individual panels";
 named.forEach(({title},i)=>{const option=node("option",title);option.value=String(i);panels.append(option);});
 select.append(panels);
 const complete=node("button","All sections","workspace-task workspace-all");complete.type="button";complete.dataset.focus="all";complete.setAttribute("aria-pressed","false");groups.append(complete);buttons.push(complete);
 const summary=node("div",null,"workspace-task-summary"),copy=node("div");copy.append(title,help);summary.append(copy,count);
 const picker=node("div",null,"workspace-task-picker");picker.append(labelEl,select);
 target.append(groups,summary,picker);target.hidden=false;
 function apply(value){
   if(![...select.options].some(o=>o.value===value))value="group:"+available[0][0];
   select.value=value;
   const task=value.startsWith("group:")?available.find(g=>g[0]===value.slice(6)):null;
   const index=value==="all"||task?-1:Number(value);
   let visible=0;
   named.forEach((n,i)=>{const show=value==="all"||(task?n.group===task[0]:i===index);n.panel.hidden=!show;if(show){visible++;if(typeof n.panel.ensureLoaded==="function")n.panel.ensureLoaded();}});
   for(const b of buttons)b.setAttribute("aria-pressed",String(b.dataset.focus===value));
   title.textContent=task?task[1]:value==="all"?"Complete workspace":named[index]?.title||"Selected panel";
   help.textContent=task?task[2]:value==="all"?"Every analytical panel in this workspace.":"Inspect one panel without losing access to the rest of the workspace.";
   count.textContent=visible+" of "+named.length+" panels";
   target.dataset.focus=value;
   if(task||value==="all")workspacePreferences.set(view,value);
 }
 select.addEventListener("change",()=>apply(select.value));
 for(const b of buttons)b.addEventListener("click",()=>apply(b.dataset.focus));
 apply(workspacePreferences.get(view)||"group:"+available[0][0]);
}
