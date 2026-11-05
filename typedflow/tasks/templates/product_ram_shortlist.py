"""Medium: search, filter RAM, rank by rating and summarize."""
from typedflow.tasks.templates.product_common import SUMMARY
NAME,DOMAIN,DIFFICULTY,REQUIRES_BRANCH='ram_shortlist','product','medium',False
OBJECTIVE='Find laptops costing at most PKR {max_price} with at least {min_ram_gb} GB RAM, rank by descending rating, and summarize the first {limit}.'
ALLOWED=['search_products','search_products_backup','filter_min_ram','rank_items','summarize','get_product_summary']
DROP_FOR_INFEASIBLE='filter_min_ram'
OUTPUT_SCHEMA=SUMMARY
COMPARE={'summary':'exact','count':'exact'}

def candidates():
    return [{'max_price':p,'min_ram_gb':r,'limit':k} for p in [180000,200000,230000,260000] for r in [8,16,32,64] for k in [1,2]]

def stratum(p,catalog):
    return solve(p,catalog)[0]['count']>0

def solve(p,catalog):
    items=catalog.call('search_products',category='laptop',max_price=p['max_price'])['items']
    items=catalog.call('filter_min_ram',items=items,min_ram_gb=p['min_ram_gb'])['items']
    items=catalog.call('rank_items',items=items,key='rating')['items']
    return catalog.call('summarize',items=items,limit=p['limit']),[]
