"use strict";
const rosterDefault=()=>[{skill:"home",count:4,start:0,end:480,break_start:180,break_end:210},{skill:"motor",count:4,start:0,end:480,break_start:180,break_end:210},{skill:"flex",count:2,start:0,end:480,break_start:180,break_end:210}];
function rosterProposal(){const a=rosterDefault();a[1].break_start=210;a[1].break_end=240;a[2].break_start=240;a[2].break_end=270;return a;}
const shiftTime=m=>String(8+Math.floor(m/60)).padStart(2,"0")+":"+String(m%60).padStart(2,"0");
function rosterEditor(name,initial){
 const section=node("section",null,"roster-editor"),rows=node("div",null,"roster-rows"),add=node("button","Add team","secondary-action");let nextTeam=0;
 section.append(node("h3",name),rows,add);add.type="button";
 function row(t){
 const r=node("div",null,"roster-row"),head=node("div",null,"roster-row-head"),remove=node("button","Remove team","secondary-action");
 const [sl,s]=fieldSelect(name.toLowerCase().replaceAll(" ","-")+"-skill-"+(++nextTeam),"Skill",[["home","Home"],["motor","Motor"],["flex","Flexible"]]);s.value=t.skill;
 remove.type="button";head.append(sl,remove);r.append(head);s.dataset.field="skill";
 const fields=node("div",null,"roster-fields");
 for(const [k,l,min,max] of [["count","Agents",1,40],["start","Start",0,479],["end","End",1,480],["break_start","Break from",0,480],["break_end","Break to",0,480]]){
  const [label,input]=fieldNumber(l,t[k],min,max,1);input.dataset.field=k;
  if(k!=="count"){input.type="time";input.value=shiftTime(t[k]);input.min=shiftTime(min);input.max=shiftTime(max);input.step=60;}
  fields.append(label);
 }
 r.append(fields);rows.append(r);
 remove.addEventListener("click",()=>{r.remove();refresh();section.dispatchEvent(new Event("input",{bubbles:true}));});
 refresh();
 }
 function refresh(){add.disabled=rows.children.length>=6;for(const b of rows.querySelectorAll(".roster-row-head button"))b.disabled=rows.children.length<=1;}
 initial.forEach(row);add.addEventListener("click",()=>{row({skill:"flex",count:1,start:0,end:480,break_start:180,break_end:210});section.dispatchEvent(new Event("input",{bubbles:true}));});
 return {element:section,read:()=>[...rows.children].map(r=>Object.fromEntries([...r.querySelectorAll("[data-field]")].map(i=>[i.dataset.field,i.dataset.field==="skill"?i.value:i.type==="time"?(Number(i.value.slice(0,2))-8)*60+Number(i.value.slice(3)):Number(i.value)]))),reset:()=>refresh()};
}
function rosterTimeline(roster){
 const chart=node("div",null,"roster-timeline"),axis=node("div",null,"roster-axis");
 for(const m of [0,120,240,360,480])axis.append(node("span",shiftTime(m)));chart.append(axis);
 roster.forEach(t=>{const row=node("div",null,"roster-timeline-row"),track=svgEl("svg",{viewBox:"0 0 480 16",preserveAspectRatio:"none",role:"img","aria-label":label(t.skill)+", "+t.count+" agents, "+shiftTime(t.start)+" to "+shiftTime(t.end)+", break "+shiftTime(t.break_start)+" to "+shiftTime(t.break_end)});
 track.append(svgEl("rect",{x:0,y:1,width:480,height:14,rx:2,class:"roster-track"}),svgEl("rect",{x:t.start,y:1,width:t.end-t.start,height:14,rx:2,class:"roster-"+t.skill}));
 if(t.break_end>t.break_start)track.append(svgEl("rect",{x:t.break_start,y:1,width:t.break_end-t.break_start,height:14,class:"roster-break"}));
 row.append(node("span",label(t.skill)+" · "+t.count),track);chart.append(row);});
 return chart;
}
function workforceResults(d){
 const out=node("div",null,"workforce-results"),a=d.options.baseline,b=d.options.proposal,m=b.overall,delta=d.paired_change.staff_cost;
 const verdict=node("div",null,"workforce-verdict");verdict.dataset.verdict=d.status;
 verdict.append(node("span","ROSTER SCREEN","eyebrow"),node("h3",label(d.status)),node("p","Service and abandonment are checked for both skill groups as well as the whole operation.","note"));
 out.append(verdict,metrics([["Service level · P05",pct(m.service_level?.p05)],["Abandonment · P95",pct(m.abandonment_rate?.p95)],["Paired cost change · P95",moneyExact(delta.p95)],["Missed breaks · P95 (min)",num(m.missed_break_minutes.p95)]]));
 const comparison=node("div",null,"workforce-comparison");
 for(const [name,o] of Object.entries(d.options)){const section=node("section",null,"roster-result");section.append(node("h3",label(name)),rosterTimeline(o.roster),node("p","Mean paid hours "+num(o.overall.paid_minutes.mean/60)+" · Mean cost "+moneyExact(o.overall.staff_cost.mean),"note"));comparison.append(section);}
 out.append(comparison);
 const changes=d.paired_change;out.append(plot("Paired changes in service and abandonment (pp)",[["Service level",changes.service_level_pp?.mean,changes.service_level_pp?.p05,changes.service_level_pp?.p95],["Abandonment",changes.abandonment_rate_pp?.mean,changes.abandonment_rate_pp?.p05,changes.abandonment_rate_pp?.p95]],pp,true));
 const teamDetails=node("details",null,"workforce-team-detail");teamDetails.append(node("summary","Inspect team workload and paid time"),table("Proposed teams",["Team","Mean served","Mean paid hours","Mean utilisation","Missed breaks (min)"],b.teams.map(t=>[t.group+" / "+label(t.team.skill),num(t.served.mean),num(t.paid_minutes.mean/60),pct(t.utilisation.mean),num(t.missed_break_minutes.mean)])));out.append(teamDetails);
 const skill=node("div",null,"skill-grid");
 for(const k of ["home","motor"]){const p=node("article",null,"skill-card"),x=a.skills[k],y=b.skills[k];p.append(node("h3",label(k)),node("p","Mean service level","note"),node("strong",pct(x.service_level?.mean)+" → "+pct(y.service_level?.mean)),node("p","Mean abandonment: "+pct(x.abandonment_rate?.mean)+" → "+pct(y.abandonment_rate?.mean),"note"));skill.append(p);}out.append(skill);
 const heat=node("section",null,"interval-report");heat.append(node("h3","Half-hour demand and service"),node("p","Service shading uses the proposal mean; labels give exact values. Contacts are assigned to their arrival interval.","note"));
 const grid=node("div",null,"interval-grid");
 for(let i=0;i<b.intervals.length;i++){
  const x=a.intervals[i],y=b.intervals[i],coverage=b.coverage[i],card=node("article",null,"interval-cell"),v=y.service_level?.mean;
  card.dataset.level=v==null?"empty":v>=d.gates.min_service?"met":"review";
  card.append(node("span",shiftTime(y.minute),"interval-time"),node("strong",pct(v)),node("span",num(y.offered.mean)+" offered"),node("span","Base "+pct(x.service_level?.mean)),node("span","Planned "+num(coverage.home+coverage.motor+coverage.flex)+" agents"));grid.append(card);
 }
 heat.append(grid);out.append(heat);
 const details=node("details",null,"workforce-checks");details.open=true;
 const count=Object.values(d.checks).filter(v=>v.status==="met").length;
 const matrix=node("div",null,"workforce-gate-matrix");
 for(const [k,v] of Object.entries(d.checks)){
  const format=k==="cost_change"?moneyExact:k==="missed_breaks"?num:pct;
  const card=node("article",null,"workforce-gate");card.dataset.status=v.status;
  const heading=node("div",null,"gate-heading");heading.append(node("h4",label(k)),node("span",label(v.status),"gate-status"));
  const values=node("dl");for(const [name,value] of [["Calculated bound",v.value],["Required threshold",v.threshold]]){
   const item=node("div");item.append(node("dt",name),node("dd",value==null?"Not available":format(value)));values.append(item);
  }
  card.append(heading,values);matrix.append(card);
 }
 details.append(node("summary",count+" of "+Object.keys(d.checks).length+" decision checks met"),matrix,node("p",d.limitations.join(" "),"note"));out.append(details);
 const exportButton=node("button","Export roster experiment","secondary-action");exportButton.type="button";exportButton.addEventListener("click",()=>exportFile("workforce-"+d.report_id.slice(0,12)+".json",d.rawEvidence));out.append(exportButton);
 return out;
}
function workforcePanel(){
 if(readOnlyViewer())return readOnlyPanel("workforce-panel","Intraday roster analysis","New roster calculations require an analyst or reviewer. Inspect recorded investment evidence in Guided investigation.");
 const p=node("section",null,"panel workforce-panel"),form=node("form"),demandFields=node("div",null,"assumption-grid"),gatesFields=node("div",null,"assumption-grid"),out=node("div"),status=node("p",null,"note");
 out.id="workforce-result";status.setAttribute("role","status");
 p.append(node("div","INTRADAY WORKFORCE","eyebrow"),node("h2","Design and compare team rosters"),node("p","Compare the same contacts under two staffing plans. The operating day is 08:00–16:00. Equal break start and end means no scheduled break.","note"));
 const demand={},gates={};
 for(const [k,l,v,min,max,step] of [["contacts","Daily contacts",480,0,1500,1],["home_share","Home share (0–1)",.6,0,1,.01],["home_handle","Home handling minutes",12,.1,120,.1],["motor_handle","Motor handling minutes",8,.1,120,.1],["patience","Mean patience minutes",8,.1,120,.1],["target","Answer target minutes",2,0,120,.1],["hourly_cost","Hourly cost (£)",20,0,500,.1]]){
  const [label,input]=fieldNumber(l,v,min,max,step);demand[k]=input;demandFields.append(label);
 }
 const [pl,profile]=fieldSelect("workforce-profile","Demand profile",[["morning_peak","Morning peak"],["uniform","Uniform"],["split_peak","Split peak"]]);demandFields.append(pl);
 const baseline=rosterEditor("Baseline roster",rosterDefault()),proposal=rosterEditor("Proposed roster",rosterProposal()),pair=node("div",null,"roster-editors");pair.append(baseline.element,proposal.element);
 for(const [k,l,v,min,max,step] of [["min_service","Minimum service (0–1)",.8,0,1,.01],["max_abandonment","Maximum abandonment (0–1)",.1,0,1,.01],["max_cost_change","Maximum cost change (£/day)",0,-1000000,1000000,1],["max_missed_break_minutes","Maximum missed break minutes",30,0,4800,1]]){
  const [label,input]=fieldNumber(l,v,min,max,step);gates[k]=input;gatesFields.append(label);
 }
 const run=node("button","Compare intraday rosters","action");run.type="submit";
 const settings=node("details",null,"roster-settings");settings.open=true;settings.append(node("summary","Edit demand, rosters and thresholds"),node("h3","Demand and handling assumptions"),demandFields,pair,node("h3","Decision thresholds"),gatesFields);
 form.append(settings,run);p.append(form,status,out);
 form.addEventListener("input",()=>{out.replaceChildren();delete out.dataset.state;status.textContent="Inputs changed. Run a new comparison.";});
 form.addEventListener("submit",async e=>{
  e.preventDefault();const body={demand:{...Object.fromEntries(Object.entries(demand).map(([k,i])=>[k,Number(i.value)])),profile:profile.value},baseline:baseline.read(),proposal:proposal.read(),gates:Object.fromEntries(Object.entries(gates).map(([k,i])=>[k,Number(i.value)]))};
  const controls=[...form.querySelectorAll("input,select,button")],states=controls.map(i=>i.disabled);controls.forEach(i=>i.disabled=true);delete out.dataset.state;out.replaceChildren();status.textContent="Comparing the same generated arrivals across both rosters…";
  try{const r=await evidenceRequest("/api/workforce",body);out.append(workforceResults(r));out.dataset.state="loaded";settings.open=false;status.textContent="20 paired simulation runs complete. No staffing change authorised.";}
  catch(err){status.textContent=err.message;out.dataset.state="error";}
  finally{controls.forEach((i,n)=>i.disabled=states[n]);baseline.reset();proposal.reset();applyRole();}
 });
 return p;
}
