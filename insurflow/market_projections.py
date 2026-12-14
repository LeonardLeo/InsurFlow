"""Lazy, bounded portfolio previews for the generated market workspace only."""
from collections import defaultdict
from heapq import nsmallest
from .amendments import projected_contract, portfolio_projection
from .rebilling import reprice, portfolio_rebilling
from .ledger import summary as ledger_summary
from .computation import CalculationCache


class MarketProjectionDesk:
    def __init__(self, book, cache=True):
        # The workspace has already reconciled its immutable synthetic source.
        self.book=book
        self.policies={p['id']:p for p in book['policies']}
        self.adjustments=defaultdict(list);self.payments=defaultdict(list)
        for row in book['adjustments']:self.adjustments[row['policy_id']].append(row)
        for row in book['payments']:self.payments[row['policy_id']].append(row)
        self.cache=CalculationCache(entries=3,byte_limit=2_000_000,active_limit=2,enabled=cache)

    def contract(self, policy_id):
        p=self.policies.get(policy_id)
        return projected_contract(p,self.adjustments.get(policy_id,())) if p is not None else None

    def rebill(self, policy_id):
        p=self.policies.get(policy_id)
        return reprice(p,self.contract(policy_id),self.payments.get(policy_id,())) if p is not None else None

    def _contracts(self):
        empty=portfolio_projection({k:[] for k in self.book});totals=empty['totals']
        def rows():
            for policy_id in self.policies:
                r=self.contract(policy_id)
                totals['policies']+=1;totals['amended_policies']+=bool(r['adjustments']);totals['versions']+=len(r['versions'])
                for k in ('base_earned_pence','amended_earned_pence','net_adjustment_pence'):totals[k]+=r[k]
                yield dict(policy_id=policy_id,versions=len(r['versions']),adjustments=len(r['adjustments']),net_adjustment_pence=r['net_adjustment_pence'])
        preview=nsmallest(30,rows(),key=lambda r:(not bool(r['adjustments']),-abs(r['net_adjustment_pence']),r['policy_id']))
        return dict(totals=totals,limitations=empty['limitations'],preview=preview)

    def _rebilling(self):
        totals=portfolio_rebilling({k:[] for k in self.book})['totals']
        def rows():
            for policy_id in self.policies:
                r=self.rebill(policy_id)
                for k in totals:
                    if k=='policies':totals[k]+=1
                    elif k=='amended_policies':totals[k]+=bool(r['revisions'])
                    else:totals[k]+=r[k]
                yield dict(policy_id=policy_id,net_adjustment_pence=r['net_adjustment_pence'],amendments=len(r['revisions']))
        preview=nsmallest(30,rows(),key=lambda r:(not bool(r['amendments']),-abs(r['net_adjustment_pence']),r['policy_id']))
        return dict(totals=totals,preview=preview)

    def _ledger(self):
        r=ledger_summary(self.book)
        return dict(totals=r['totals'],limitations=r['limitations'],term_preview=r['terms'][:20],invoice_preview=r['invoices'][:30])

    def summary(self, kind):
        methods={'contracts':self._contracts,'rebilling':self._rebilling,'ledger':self._ledger}
        if kind not in methods:raise ValueError('Unknown projection')
        return self.cache.calculate(kind,{},lambda _:methods[kind]())
