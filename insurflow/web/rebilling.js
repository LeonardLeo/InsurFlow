"use strict";
function rebillingDetail(r){
 const p=node("div",null,"rebilling-detail");
 const amounts=[["Original obligation",moneyExact(r.base_obligation_pence/100)],["Revised obligation",moneyExact(r.revised_obligation_pence/100)],["Recorded receipts",moneyExact(r.recorded_receipts_pence/100)],["Not covered by recorded receipts",moneyExact(r.uncovered_by_recorded_receipts_pence/100)]];
 p.append(metrics(amounts),table("Repriced charge schedule",["Projected date","Entry","Signed amount"],r.schedule.map(x=>[x.date,label(x.kind),moneyExact(x.amount_pence/100)])));
 if(r.revisions.length){
 const revisions=node("section",null,"revision-summary");revisions.append(node("h2","Amendment reconciliation"));
 for(const x of r.revisions){
  const card=node("article",null,"revision-card"),header=node("div",null,"revision-header"),values=node("dl");
  header.append(node("h3",x.effective_date),node("strong",(x.delta_pence>0?"+":"")+moneyExact(x.delta_pence/100),"revision-delta"));
  for(const [k,v] of [["Previous obligation",x.previous_target_pence],["Revised obligation",x.new_target_pence],["Frozen charges",x.frozen_pence],["Immediate correction",x.immediate_correction_pence]]){
   const item=node("div");item.append(node("dt",k),node("dd",moneyExact(v/100)));values.append(item);
  }
  card.append(header,values);revisions.append(card);
 }
 p.append(revisions);
 }
 const detail=node("details");detail.append(node("summary","Source payment evidence and limitations"),table("Recorded paid transactions",["Reference","Date","Amount"],r.source_receipts.map(x=>[x.id,x.date,moneyExact(x.amount_pence/100)])),node("p","Excess recorded receipts: "+moneyExact(r.excess_recorded_receipts_pence/100),"note"),node("p",r.limitations.join(" "),"note"));p.append(detail);return p;
}
function rebillingPanel(){
 const p=node("section",null,"panel rebilling-panel"),status=node("p",null,"note"),out=node("div");out.id="rebilling-result";status.setAttribute("role","status");
 p.append(node("div","BILLING PROJECTION","eyebrow"),node("h2","Amendment-aware instalments"),node("p","Forecast revised obligations without rewriting earlier projected charges or assuming that later payments were collected.","note"),status,out);
 fetch("/api/rebilling").then(async res=>{const d=await res.json();if(!res.ok)throw Error(d.error);const t=d.totals;
 out.append(metrics([["Policies with amendments",num(t.amended_policies)],["Revised obligations",moneyExact(t.revised_obligation_pence/100)],["Net premium changes",moneyExact(t.net_adjustment_pence/100)]]));
 if(!d.preview.length){status.textContent="No policies available.";return;}
 const [l,s]=fieldSelect("rebilling-policy","Policy reference",d.preview.map(x=>[x.policy_id,x.policy_id+" · "+moneyExact(x.net_adjustment_pence/100)]));
 const b=node("button","Inspect revised instalments","action"),detail=node("div");detail.id="rebilling-detail";b.type="button";out.append(l,b,detail);status.textContent="Choose a policy.";
 b.addEventListener("click",async()=>{b.disabled=true;s.disabled=true;delete detail.dataset.state;try{const res=await fetch("/api/rebilling?policy_id="+encodeURIComponent(s.value)),r=await res.json();if(!res.ok)throw Error(r.error);detail.replaceChildren(rebillingDetail(r));detail.dataset.state="loaded";status.textContent="Projected obligations reconciled.";}catch(err){detail.dataset.state="error";status.textContent=err.message;}finally{b.disabled=false;s.disabled=false;}});
 out.dataset.state="loaded";
 }).catch(err=>{out.dataset.state="error";status.textContent=err.message;});
 return p;
}
function registryPanel(revision){
 const p=node("section",null,"panel registry-panel");p.append(node("div","PINNED SOURCE","eyebrow"),node("h2","Active registry snapshot"),node("p",revision,"revision-id"),node("p","This workspace is pinned to this verified revision. Owner-operated activation or rollback takes effect only after restarting the workspace. Historical evidence stays scoped to its original dataset.","note"));return p;
}
