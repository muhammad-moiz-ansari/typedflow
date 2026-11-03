"""Easy: search, rank and summarize a budget-constrained shortlist."""
from typedflow.tasks.templates.product_common import SUMMARY
NAME,DOMAIN,DIFFICULTY,REQUIRES_BRANCH='budget_shortlist','product','easy',False
OBJECTIVE='Find {category} products costing at most PKR {max_price}; rank by ascending price and summarize the first {limit}.'
ALLOWED=['search_catalog','rank_items','summarize','get_product_summary']
DROP_FOR_INFEASIBLE='summarize'
OUTPUT_SCHEMA=SUMMARY
COMPARE={'summary':'exact','count':'exact'}

def candidates():
    return [{'category':c,'max_price':p,'limit':k} for c,p in [('laptop',150000),('laptop',200000),('laptop',230000),('tablet',130000)] for k in [1,2,3]]

def stratum(p,catalog):
    return p['category']

def solve(p,catalog):
    items=catalog.call('search_catalog',category=p['category'],max_price=p['max_price'])['items']
    ranked=catalog.call('rank_items',items=items,key='price')['items']
    return catalog.call('summarize',items=ranked,limit=p['limit']),[]
