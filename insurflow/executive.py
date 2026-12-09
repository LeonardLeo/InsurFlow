"""Printable management brief from recorded, fingerprinted research evidence."""
from html import escape
from .evidence import fingerprint
from .investment_evidence import SCHEMA

def label(value):
    return str(value).replace("_"," ").capitalize()

def text(value):
    return escape(str(value))

def money(value):
    return "Not available" if value is None else ("−" if value<0 else "")+"£"+format(abs(value),",.2f")

def pct(value):
    return "Not available" if value is None else f"{100*value:.1f}%"

def pp(value):
    return "Not available" if value is None else f"{value:+.2f} pp"

def table(headers,rows,caption=None):
    """Semantic data table; named focusable region for narrow views."""
    cap='<caption>'+text(caption)+'</caption>' if caption is not None else ''
    body='<table>'+cap+'<thead><tr>'+''.join('<th scope="col">'+text(v)+'</th>' for v in headers)+'</tr></thead><tbody>'+''.join(
        '<tr>'+''.join(('<th scope="row">'+text(v)+'</th>') if i==0 else ('<td>'+text(v)+'</td>') for i,v in enumerate(row))+'</tr>' for row in rows)+'</tbody></table>'
    if caption is None:return body
    return REPORT_SCROLL_HINT+'<div class="report-table" tabindex="0" role="region" aria-label="'+escape(str(caption),quote=True)+'">'+body+'</div>'

REPORT_SCROLL_HINT='<p class="report-scroll-hint">Scroll the table horizontally to read all columns. Keyboard: focus the table and use the arrow keys.</p>'
REPORT_TABLE_CSS=""" .report-table{max-width:100%;overflow-x:auto}.report-table:focus-visible{outline:3px solid #9c502f;outline-offset:3px}table caption{text-align:left;font-weight:650;font-size:12px;color:#665b60;padding:6px 0}tbody th[scope=row]{background:transparent;font-weight:600;color:inherit}tbody th,td{overflow-wrap:anywhere}thead th{white-space:normal} .report-scroll-hint{display:none}.report-table td{white-space:nowrap;overflow-wrap:normal}.report-table tbody th{min-width:88px;overflow-wrap:normal}.report-table th,.report-table td{padding:8px}.report-table tbody td{background:#fff;color:#392033}.report-table tbody th[scope=row]{background:#fff;color:#392033}.report-table thead th{background:#eee7e4;color:#392033}.report-table caption{background:#fff;color:#665b60}@media(max-width:700px){.report-scroll-hint{display:block;color:#665b60;font-size:12px;margin:8px 0 3px}.report-table table{min-width:500px;font-size:12px}}@media print{.report-scroll-hint{display:none}.report-table td{white-space:normal;overflow-wrap:anywhere}.report-table tbody th{min-width:0;overflow-wrap:anywhere}.report-table{overflow:visible}.report-table table{min-width:0}table caption{break-after:avoid}thead{display:table-header-group}tr{break-inside:avoid}}@media(forced-colors:active){.report-table:focus-visible{outline:3px solid Highlight}} """

def checked(report,schema):
    if report.get("schema")!=schema or fingerprint({k:v for k,v in report.items() if k!="evidence_id"})!=report.get("evidence_id"):
        raise ValueError("Recorded evidence fingerprint mismatch")

def render_brief(investment,pilot=None):
    checked(investment,SCHEMA)
    if pilot is not None:
        checked(pilot,"insurflow-supplied-pilot-v1")
        if any(pilot.get(k)!=investment.get(k) for k in ("dataset_id","plan_id")) or pilot["investment_evidence_id"]!=investment["evidence_id"]:
            raise ValueError("Pilot belongs to a different investment")
    plan=investment["plan"]
    selected=investment["selected_strategy"]["metrics"]
    def value(metric,key):
        return selected[metric][key] if selected[metric] else None
    status=pilot["decision_status"] if pilot else investment["status"]
    checks=investment["checks"]
    rows=[]
    for k,v in checks.items():
        fmt=money if k=="expenditure" else pct
        rows.append([label(k),v.get("bound","Screen"),v.get("screen") or fmt(v.get("value")),
                     fmt(v["threshold"]) if "threshold" in v else "Not applicable",label(v["status"])])
    alternatives=[]
    for o in investment["simulation"]["options"]:
        m=o["metrics"]
        alternatives.append([label(o["option"]),o["agents"],money(m["annual_cost_change"]["mean"]),
             money(m["annual_cost_change"]["p95"]),pct(m["service_level"]["p05"] if m["service_level"] else None),
             pct(m["abandonment_rate"]["p95"] if m["abandonment_rate"] else None),label(o["outcome_screen"])])
    pilot_section='<p>No separately supplied pilot is included. The planning pilot is simulated from the intervention assumptions.</p>'
    if pilot is not None:
        pilot_section='<p><strong>'+text(label(pilot["status"]))+'</strong> · '+text(pilot["observation_count"])+' supplied synthetic observations.</p>'+table(
            ["Cohort","Treatment / control","Fallback change","Resolution lower bound","Sample floor"],
            [[label(k),f'{r["treatment_n"]} / {r["control_n"]}',pp(r["fallback"]["change_pp"] if r["fallback"] else None),
              pp(r["resolution"]["lower_pp"] if r["resolution"] else None),"Met" if r["sufficient"] else "Insufficient"] for k,r in pilot["cohorts"].items()],caption="Supplied pilot cohort outcomes")
        pilot_section+='<p class="small">Observation fingerprint: '+text(pilot["observation_fingerprint"])+'</p>'
        pilot_section+='<p>'+text(" ".join(pilot["limitations"]))+'</p>'
    inputs=[]
    for group in ("demand","intervention","gates"):
        inputs.extend([[label(group),label(k),str(v)] for k,v in plan[group].items()])
    inputs.extend([["Operating assumptions",label(k),str(plan[k])] for k in ("current_agents","alternative_agents","servicing_share","annual_shifts")])
    failed=[label(k) for k,v in checks.items() if v["status"]!="met"]
    next_steps=("Review "+", ".join(failed)+". " if failed else "All simulated planning gates are met. ")
    next_steps+="Establish independently verified pilot provenance and obtain accountable business, technology and customer-outcome review before any operational decision."
    if pilot and pilot["decision_status"]=="review_required":
        next_steps="Resolve outstanding planning or supplied-evidence concerns. "+next_steps
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>InsurFlow | Investment review</title><style>'+CSS+REPORT_TABLE_CSS+'</style></head><body><main><header><div class="kicker">INSURFLOW / MANAGEMENT RESEARCH</div><h1>Investment review</h1><p>'+text(label(plan["reason"]))+' · '+text(label(plan["strategy"]))+'</p><div class="tag">Synthetic research only · No deployment authorised</div></header>'+
        '<section class="verdict"><h2>Decision screen</h2><strong>'+text(label(status))+'</strong><p>'+text(next_steps)+'</p></section>'+
        '<div class="cards">'+''.join('<div><span>'+text(k)+'</span><b>'+text(v)+'</b></div>' for k,v in (
            ("Annual cost change · P95",money(value("annual_cost_change","p95"))),("Service level · P05",pct(value("service_level","p05"))),
            ("Abandonment · P95",pct(value("abandonment_rate","p95")))))+'</div>'+
        '<section><h2>01 / Recorded problem</h2><p>'+text(investment["workload"]["cases"])+' recorded failures across '+text(investment["workload"]["policies"])+' policies. '+text(round(investment["workload"]["contact_minutes"]/60,2))+' recorded fallback handling hours. Workload is not necessarily avoidable.</p></section>'+
        '<section><h2>02 / Investment alternatives</h2>'+table(["Strategy","Agents","Cost change mean","Cost change P95","Service P05","Abandonment P95","Outcome screen"],alternatives,caption="Investment alternatives")+'<p class="small">First-year expenditure is conditional on a representative shift extrapolation, not realised savings.</p></section>'+
        '<section><h2>03 / Planning decision checks</h2>'+table(["Gate","Bound","Result","Threshold","Status"],rows,caption="Planning decision checks")+'</section>'+
        '<section><h2>04 / Separately supplied pilot</h2>'+pilot_section+'</section>'+
        '<section><h2>05 / Reproducibility</h2><p class="small">Dataset: '+text(investment["dataset_id"])+'<br>Plan: '+text(investment["plan_id"])+'<br>Planning evidence: '+text(investment["evidence_id"])+(('<br>Supplied evidence: '+text(pilot["evidence_id"])) if pilot else '')+'<br>Seed: '+text(investment["seed"])+' · Runs: '+text(investment["runs"])+'</p>'+table(["Group","Parameter","Value"],inputs,caption="Recorded model parameters")+'</section>'+
        '<section><h2>06 / Limitations</h2><p>'+text(" ".join(investment["limitations"]))+'</p><p>Independent prototype. No live insurer records or Guidewire connection. This brief is not regulatory approval, a production staffing recommendation or independently established financial benefit.</p></section><footer>InsurFlow · Reproducible fictional research · Exported evidence, not an authorisation</footer></main></body></html>')

CSS="""*{box-sizing:border-box}body{margin:0;background:#f6f3ee;color:#392033;font:14px/1.5 system-ui,sans-serif}main{max-width:1060px;margin:24px auto;background:white;padding:36px}header{border-bottom:2px solid #512e43;padding-bottom:18px;margin-bottom:24px}.kicker{font-size:11px;letter-spacing:2px;color:#665b60;font-weight:700}h1{font:44px/1.1 Georgia,serif;margin:10px 0}h2{font-size:16px;margin:0 0 10px}header p{font-size:17px;margin:8px 0}.tag{font-size:12px;color:#804324;font-weight:700}.verdict{background:#eee7e4;border-left:5px solid #9c502f;padding:18px;margin:18px 0}.verdict strong{font-size:24px}.cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}.cards div{border:1px solid #ded6cf;padding:14px}.cards span{display:block;color:#665b60;font-size:12px}.cards b{display:block;font-size:22px;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}section{margin:24px 0}table{border-collapse:collapse;width:100%;font-size:12px;table-layout:auto}th,td{text-align:left;padding:8px;border-bottom:1px solid #ded6cf;vertical-align:top;overflow-wrap:anywhere}th{background:#eee7e4;color:#392033}tr{break-inside:avoid}thead{display:table-header-group}.small{font-size:11px;color:#665b60;overflow-wrap:anywhere}footer{border-top:1px solid #ded6cf;padding-top:12px;color:#665b60;font-size:11px}@media(max-width:640px){main{margin:0;padding:16px}.cards{grid-template-columns:1fr}table{font-size:10px}th,td{padding:5px}h1{font-size:34px}}@media print{@page{size:A4;margin:14mm}body{background:white}main{margin:0;padding:0;max-width:none}h2{break-after:avoid}.cards,.verdict{break-inside:avoid}*{print-color-adjust:exact;-webkit-print-color-adjust:exact}}"""
