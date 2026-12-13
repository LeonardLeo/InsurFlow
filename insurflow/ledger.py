"""Explicit fictional term and billing projection, separate from observed source events."""
from collections import defaultdict
from datetime import date,timedelta
from .lifecycle import validate_book

def project(book):
    validate_book(book)
    terms=[]
    renewals={r["policy_id"]:r for r in book["renewals"]}
    original=defaultdict(list)
    for r in book["payments"]:
        original[r["policy_id"]].append(r)
    invoices=[]
    receipts=[]
    for p in book["policies"]:
        start=date.fromisoformat(p["start"])
        end=date.fromisoformat(p["end"])
        scheduled=date.fromisoformat(p["scheduled_end"])
        term=dict(id=p["id"]+"-T1",policy_id=p["id"],customer_id=p["customer_id"],
                  product=p["product"],start=p["start"],end=p["end"],scheduled_end=p["scheduled_end"],
                  premium_pence=p["annual_premium_pence"],previous_term_id=None,
                  status=p["status"],origin="source_policy")
        chain=[term]
        renewal=renewals.get(p["id"])
        if renewal and renewal["outcome"]=="accepted" and p["status"]!="cancelled":
            chain.append(dict(id=p["id"]+"-T2",policy_id=p["id"],customer_id=p["customer_id"],
                              product=p["product"],start=str(end),end=str(end+timedelta(days=365)),
                              scheduled_end=str(end+timedelta(days=365)),premium_pence=term["premium_pence"],
                              previous_term_id=term["id"],status="projected",origin="accepted_renewal_projection",
                              renewal_id=renewal["id"]))
        for t in chain:
            terms.append(t)
            a,b,c=(date.fromisoformat(t[k]) for k in ("start","end","scheduled_end"))
            span=(c-a).days
            earned=t["premium_pence"]*(b-a).days//span
            due=[]
            for i in range(12):
                when=a+timedelta(days=span*i//12)
                if when>=b:
                    break
                amount=t["premium_pence"]//12+(t["premium_pence"]%12 if i==11 else 0)
                due.append([when,amount])
            # Credit/debit on the last due instalment brings this deliberately simple
            # pro-rata cancellation model to the earned-premium amount.
            if due:
                adjustment=earned-sum(amount for _,amount in due)
            else:
                adjustment=0
            for i,(when,amount) in enumerate(due):
                iid=f'{t["id"]}-I{i+1:02d}'
                adj=adjustment if i==len(due)-1 else 0
                invoices.append(dict(id=iid,term_id=t["id"],due_date=str(when),
                                     charge_pence=amount,adjustment_pence=adj,
                                     net_due_pence=amount+adj))
                if i==0 and t["origin"]=="source_policy":
                    for r in original[p["id"]]:
                        # The original generator supplies only the first instalment and retries.
                        if r["status"]=="paid":
                            receipts.append(dict(id=r["id"],invoice_id=iid,date=r["date"],
                                                 amount_pence=r["amount_pence"],origin="source_payment"))
                else:
                    receipts.append(dict(id=iid+"-R",invoice_id=iid,date=str(when),
                                         amount_pence=amount+adj,origin="assumed_paid"))
    result={"terms":terms,"invoices":invoices,"receipts":receipts}
    validate_projection(result,book)
    return result

def validate_projection(projection,book):
    indexes={}
    for name in ("terms","invoices","receipts"):
        rows=projection[name]
        idx={r["id"]:r for r in rows}
        if len(idx)!=len(rows):
            raise ValueError("Duplicate "+name)
        indexes[name]=idx
    source={r["id"]:r for r in book["policies"]}
    renewals={r["id"]:r for r in book["renewals"]}
    source_payments={r["id"]:r for r in book["payments"] if r["status"]=="paid"}
    terms=indexes["terms"]; invoices=indexes["invoices"]
    successors=set(); first_terms=set()
    expected_earned={}
    for t in terms.values():
        p=source.get(t["policy_id"])
        if not p or any(t[k]!=p[k] for k in ("customer_id","product")):
            raise ValueError("Term ownership mismatch")
        a,b,c=(date.fromisoformat(t[k]) for k in ("start","end","scheduled_end"))
        premium=t["premium_pence"]
        if type(premium) is not int or premium<0 or not a<b<=c or (c-a).days<12:
            raise ValueError("Invalid term")
        expected_earned[t["id"]]=premium*(b-a).days//(c-a).days
        prev=t["previous_term_id"]
        if prev is None:
            if t["origin"]!="source_policy" or any(t[k]!=p[k] for k in ("start","end","scheduled_end","status")) or premium!=p["annual_premium_pence"] or p["id"] in first_terms:
                raise ValueError("Invalid original term")
            first_terms.add(p["id"])
        else:
            old=terms.get(prev)
            offer=renewals.get(t.get("renewal_id"))
            if (not old or old["previous_term_id"] is not None or old["policy_id"]!=t["policy_id"]
                or old["end"]!=t["start"] or old["status"]=="cancelled" or prev in successors
                or not offer or offer["policy_id"]!=t["policy_id"] or offer["outcome"]!="accepted"
                or t["origin"]!="accepted_renewal_projection" or t["status"]!="projected"
                or premium!=old["premium_pence"] or b!=a+timedelta(days=365) or c!=b):
                raise ValueError("Invalid renewal chain")
            successors.add(prev)
    if first_terms!=set(source) or len(successors)!=sum(r["outcome"]=="accepted" for r in book["renewals"]):
        raise ValueError("Missing policy or renewal term")
    # Verify the prescribed dates and split, not merely the aggregate amount.
    expected_invoices={}
    for t in terms.values():
        a,b,c=(date.fromisoformat(t[k]) for k in ("start","end","scheduled_end"))
        span=(c-a).days;premium=t["premium_pence"]
        expected=[]
        for i in range(12):
            when=a+timedelta(days=span*i//12)
            if when>=b:break
            expected.append((str(when),premium//12+(premium%12 if i==11 else 0)))
        delta=expected_earned[t["id"]]-sum(v for _,v in expected)
        for i,(when,charge) in enumerate(expected):
            expected_invoices[(t["id"],when)]=(charge,delta if i==len(expected)-1 else 0)
    billed=defaultdict(int); invoice_dates=set()
    for r in invoices.values():
        t=terms.get(r["term_id"])
        key=(r["term_id"],r["due_date"])
        if (not t or not t["start"]<=r["due_date"]<t["end"] or key in invoice_dates
            or any(type(r[k]) is not int for k in ("charge_pence","adjustment_pence","net_due_pence"))
            or r["charge_pence"]<0 or r["net_due_pence"]<0
            or r["charge_pence"]+r["adjustment_pence"]!=r["net_due_pence"]
            or expected_invoices.get(key)!=(r["charge_pence"],r["adjustment_pence"])):
            raise ValueError("Invalid invoice")
        invoice_dates.add(key); billed[r["term_id"]]+=r["net_due_pence"]
    if invoice_dates!=set(expected_invoices) or any(billed[k]!=v for k,v in expected_earned.items()):
        raise ValueError("Term billing does not reconcile")
    collected=defaultdict(int); used_source=set(); assumed=set()
    for r in indexes["receipts"].values():
        invoice=invoices.get(r["invoice_id"])
        if not invoice or type(r["amount_pence"]) is not int or r["amount_pence"]<0 or r["date"]<invoice["due_date"]:
            raise ValueError("Invalid receipt")
        t=terms[invoice["term_id"]]
        if r["origin"]=="source_payment":
            p=source_payments.get(r["id"])
            if (not p or p["policy_id"]!=t["policy_id"] or t["origin"]!="source_policy"
                or invoice["due_date"]!=t["start"] or r["date"]!=p["date"] or r["amount_pence"]!=p["amount_pence"]):
                raise ValueError("Source receipt mismatch")
            used_source.add(r["id"])
        elif (r["origin"]!="assumed_paid" or (t["origin"]=="source_policy" and invoice["due_date"]==t["start"])
              or r["invoice_id"] in assumed or r["amount_pence"]!=invoice["net_due_pence"] or r["date"]!=invoice["due_date"]):
            raise ValueError("Invalid receipt origin or amount")
        else:
            assumed.add(r["invoice_id"])
        collected[r["invoice_id"]]+=r["amount_pence"]
    expected_assumed={k for k,r in invoices.items() if not (terms[r["term_id"]]["origin"]=="source_policy" and r["due_date"]==terms[r["term_id"]]["start"])}
    if assumed!=expected_assumed:
        raise ValueError("Missing assumed receipt")
    if used_source!=set(source_payments):
        raise ValueError("Missing source receipt")
    return {"terms":len(terms),"successor_terms":len(successors),"invoices":len(invoices),
            "receipts":len(indexes["receipts"]),"net_billed_pence":sum(billed.values()),
            "collected_pence":sum(collected.values()),
            "outstanding_pence":sum(max(0,r["net_due_pence"]-collected[k]) for k,r in invoices.items()),
            "credit_balance_pence":sum(max(0,collected[k]-r["net_due_pence"]) for k,r in invoices.items())}

def report(book):
    projection=project(book)
    totals=validate_projection(projection,book)
    return {"totals":totals,"terms":projection["terms"],"invoices":projection["invoices"],"receipts":projection["receipts"],
            "limitations":["Renewal successors are projections, not observed transactions; same premium assumed.",
                           "Twelve equal-period instalments with integer-pence reconciliation and simple pro-rata cancellation.",
                           "Only initial source payments are observed synthetic records; subsequent payments are assumed paid.",
                           "No tax, fees, premium finance, refunds or real insurer accounting rules."]}


def summary(book, batch_size=1000):
    """Exact portfolio totals and bounded previews, without retaining all invoice rows."""
    if type(batch_size) is not int or not 1 <= batch_size <= 2000:
        raise ValueError("Invalid ledger batch size")
    validate_book(book)
    customers = {r["id"]: r for r in book["customers"]}
    quotes = {r["id"]: r for r in book["quotes"]}
    related = {k: defaultdict(list) for k in ("payments", "adjustments", "claims", "contacts", "renewals")}
    for k, index in related.items():
        for row in book[k]:
            index[row["policy_id"]].append(row)
    # Validate each complete policy's projection and sum integer totals.
    empty = report({k: [] for k in book})
    result = {"totals": dict(empty["totals"]), "terms": [], "invoices": [], "limitations": empty["limitations"]}
    for start in range(0, len(book["policies"]), batch_size):
        policies = book["policies"][start:start+batch_size]
        batch = {"customers": [customers[k] for k in dict.fromkeys(p["customer_id"] for p in policies)],
                 "quotes": [quotes[p["quote_id"]] for p in policies], "policies": policies}
        for k, index in related.items():
            batch[k] = [r for p in policies for r in index[p["id"]]]
        projected = report(batch)
        for k, v in projected["totals"].items():
            result["totals"][k] += v
        result["terms"].extend(projected["terms"][:20-len(result["terms"])])
        result["invoices"].extend(projected["invoices"][:30-len(result["invoices"])])
    return result
