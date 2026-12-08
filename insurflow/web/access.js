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
function applyRole(){
 if(!accessContext.secure||!accessContext.identity)return;
 const role=accessContext.identity.role;
 const recordNames=new Set(["Record dossier","Record investment case","Record supplied pilot","Record pilot evidence","Run reconciliation"]);
 const modelNames=new Set(["Preview investment evidence","Evaluate supplied observations","Preview hypothetical amendment","Search feasible combinations"]);
 for(const b of document.querySelectorAll("#content button")){
  const name=b.textContent.trim();
  if((role!=="analyst"&&recordNames.has(name))||(role==="viewer"&&modelNames.has(name))){
   if(!b.dataset.roleBlocked){b.dataset.roleBlocked="true";b.disabled=true;b.title="Your role cannot perform this action";}
  }
 }
}
function assurancePanel(){
 const p=node("section",null,"panel assurance-panel");
 p.append(node("div","EVIDENCE GOVERNANCE","eyebrow"),node("h2","Investigation integrity"));
 const status=node("p","Checking history…","note");p.append(status);
 fetch("/api/audit-integrity").then(async r=>{const d=await r.json();if(!r.ok)throw Error(d.error);
 p.append(metrics([["History status",label(d.status)],["Sealed records",num(d.entries)],["Chain head",d.head_mac?d.head_mac.slice(0,12):"Not sealed"]]),node("p",d.limitations.join(" "),"note"));status.textContent="History check complete.";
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

window.addEventListener("DOMContentLoaded",()=>{sessionContext();new MutationObserver(applyRole).observe(document.getElementById("content"),{childList:true,subtree:true});});
