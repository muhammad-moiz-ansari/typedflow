"""Hard + branch: review two products and check each in two cities."""
from typedflow.tasks.templates.product_common import PRODUCT,multicity_candidates,reviews_and_stock
NAME,DOMAIN,DIFFICULTY,REQUIRES_BRANCH='multicity_choice','product','hard',True
OBJECTIVE=('Compare {first_id} and {second_id}. Among products stocked in both {city_a} and {city_b}, '
           'return the full record with the higher average review score, preferring {first_id} on ties. '
           'If neither is stocked in both cities, abstain.')
ALLOWED=['get_reviews','get_reviews_backup','check_stock','check_stock_backup','get_product','get_product_backup','get_product_summary']
DROP_FOR_INFEASIBLE='check_stock'
OUTPUT_SCHEMA=PRODUCT
COMPARE={k:('abs_tol:0.01' if k in ['price','rating'] else 'exact') for k in PRODUCT['required']}

def candidates(): return multicity_candidates()

def stratum(p,catalog): return solve(p,catalog)[0]['product_id']==p['first_id']

def solve(p,catalog):
    qualified=[]
    for pid in [p['first_id'],p['second_id']]:
        score,available=reviews_and_stock(catalog,pid,[p['city_a'],p['city_b']])
        if available: qualified.append((score,pid))
    if not qualified: raise ValueError('Fixture candidate has no product available in both cities')
    chosen=max(qualified,key=lambda v:v[0])[1]
    return catalog.call('get_product',product_id=chosen),[]
