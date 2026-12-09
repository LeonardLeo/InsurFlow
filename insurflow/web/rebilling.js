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

function temporalBillingPanel(){
 const p=node("section",null,"panel temporal-billing-panel");
 p.append(node("div","SEPARATE FICTIONAL JOURNAL","eyebrow"),node("h2","As-of policy and billing replay"),
   node("p","Explore a fixed fictional policy with explicit effective and recording dates. This is not a reconstruction of the imported insurance book. The exclusive cutoff excludes records on that day and later.","note"));
 const [l,s]=fieldSelect("temporal-cutoff","Knowledge and valuation cutoff (exclusive)",[
  ["2024-04-10","10 Apr 2024 · Before amendment recording"],
  ["2024-04-11","11 Apr 2024 · After amendment recording"],
  ["2024-06-20","20 Jun 2024 · Before cancellation recording"],
  ["2024-06-21","21 Jun 2024 · After cancellation recording"],
  ["2024-06-24","24 Jun 2024 · Before refund recording"],
  ["2024-06-25","25 Jun 2024 · After refund recording"]]);
 const b=node("button","Replay known events","action"),status=node("p","Choose a cutoff to replay.","note"),out=node("div");
 b.type="button";status.setAttribute("role","status");out.id="temporal-billing-result";
 p.append(l,b,status,out);
 let token=0;
 s.addEventListener("change",()=>{token++;out.replaceChildren();delete out.dataset.state;status.textContent="Cutoff changed. Replay known events.";});
 const cash=v=>moneyExact(v/100);
 b.addEventListener("click",async()=>{
  const request=++token,cutoff=s.value;b.disabled=true;s.disabled=true;out.replaceChildren();delete out.dataset.state;status.textContent="Replaying known events…";
  try{
   const res=await fetch("/api/temporal-billing?as_of="+encodeURIComponent(cutoff)),r=await res.json();
   if(!res.ok)throw Error(r.error||"Replay unavailable");
   if(request!==token)return;
   const t=r.totals;
   out.append(node("h3","Known cover end (exclusive): "+r.known_cover_end_exclusive),
    metrics([["Projected term obligation",cash(t.projected_term_obligation_pence)],["Earned to cutoff",cash(t.earned_to_cutoff_pence)],
     ["Projected unearned",cash(t.projected_unearned_pence)],["Modelled charges to cutoff",cash(t.modelled_charges_to_cutoff_pence)],
     ["Future projected charges",cash(t.future_projected_charges_pence)],["Net recorded fictional cash",cash(t.net_receipts_pence)],
     ["Modelled charge balance",cash(t.modelled_charge_balance_pence)],["Refunds recorded",cash(t.refunded_pence)]]),
    node("p","A debit balance is not established arrears; a credit is not a refund instruction. No payments are inferred.","note"),
    table("Known contract events",["ID","Event","Effective","Recorded"],r.known_contract_events.map(e=>[e.id,label(e.kind),e.effective,e.recorded])),
    table("Revision reconciliation",["Recorded","Previous obligation","Revised obligation","Preserved charges","Signed correction","Future charges"],r.revisions.map(v=>[v.recorded,cash(v.previous_obligation_pence),cash(v.new_obligation_pence),cash(v.preserved_charge_pence),cash(v.correction_pence),cash(v.future_charge_pence)])),
    table("Modelled charge schedule",["Date","Entry","Amount","Status"],[
      ...r.modelled_charges.map(x=>[x.date,label(x.kind),cash(x.amount_pence),"Before cutoff"]),
      ...r.future_projected_charges.map(x=>[x.date,label(x.kind),cash(x.amount_pence),"Future projection"])]),
    table("Known fictional cash events",["ID","Event","Occurred","Recorded","Amount","Original receipt"],r.known_cash_events.map(e=>[e.id,label(e.kind),e.date,e.recorded,cash(e.amount_pence),e.receipt_id||"—"])));
   if(!r.known_contract_events.length)out.append(node("p","No contract changes were known by this cutoff.","note"));
   const dl=node("button","Export replay evidence","secondary-action");dl.type="button";dl.addEventListener("click",()=>exportFile("temporal-billing-"+r.report_id.slice(0,12)+".json",r));
   out.append(dl,node("p",r.limitations.join(" "),"note"));out.dataset.state="loaded";status.textContent="Fictional replay reconciled.";
  }catch(e){if(request===token){out.dataset.state="error";status.textContent=e.message;}}
  finally{b.disabled=false;s.disabled=false;}
 });
 return p;
}
