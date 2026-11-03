"""Hard + branch: rank, examine two review/stock pairs, return the chosen product."""
from typedflow.tasks.templates.product_common import PRODUCT,reviewed_candidates,reviews_and_stock
NAME,DOMAIN,DIFFICULTY,REQUIRES_BRANCH='reviewed_choice','product','hard',True
OBJECTIVE=('Search {category} products costing at most PKR {max_price} and rank them by catalog rating. '
           'Compare the first two: among those stocked in {city}, return the full product record with the '
           'higher average review score, breaking ties by ranked order. If neither is stocked, abstain.')
ALLOWED=['search_products','search_products_backup','rank_items','get_reviews','check_stock','check_stock_backup','get_product','get_product_backup','get_product_summary']
DROP_FOR_INFEASIBLE='get_reviews'
OUTPUT_SCHEMA=PRODUCT
COMPARE={k:('abs_tol:0.01' if k in ['price','rating'] else 'exact') for k in PRODUCT['required']}

def candidates(): return reviewed_candidates()

def stratum(p,catalog): return solve(p,catalog)[0]['product_id']

def solve(p,catalog):
    items=catalog.call('search_products',category=p['category'],max_price=p['max_price'])['items']
    ranked=catalog.call('rank_items',items=items,key='rating')['items'][:2]
    qualified=[]
    for product in ranked:
        score,available=reviews_and_stock(catalog,product['product_id'],[p['city']])
        if available: qualified.append((score,product['product_id']))
    if not qualified: raise ValueError('Fixture candidate has no available product')
    chosen=max(qualified,key=lambda v:v[0])[1]
    return catalog.call('get_product',product_id=chosen),[]
