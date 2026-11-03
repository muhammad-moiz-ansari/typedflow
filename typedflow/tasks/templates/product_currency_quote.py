"""Medium + branch: five meaningful calls to qualify and quote a product."""
from typedflow.tasks.templates.product_common import MONEY,quote_candidates
NAME,DOMAIN,DIFFICULTY,REQUIRES_BRANCH='currency_quote','product','medium',True
OBJECTIVE=('For product {product_id} in {city}, convert the budget {budget} {currency} to PKR. '
           'If its price fits that budget, it is in stock, and its average review score is at least {min_rating}, '
           'return its price converted to {currency}; otherwise return amount 0 in {currency}.')
ALLOWED=['get_product','get_product_backup','get_reviews','get_reviews_backup','check_stock','check_stock_backup','convert_currency','get_product_summary']
DROP_FOR_INFEASIBLE='convert_currency'
OUTPUT_SCHEMA=MONEY
COMPARE={'amount':'abs_tol:0.01','currency':'exact'}

def candidates(): return quote_candidates()

def stratum(p,catalog): return solve(p,catalog)[0]['amount']>0

def solve(p,catalog):
    budget=catalog.call('convert_currency',amount=p['budget'],from_currency=p['currency'],to_currency='PKR')['amount']
    product=catalog.call('get_product',product_id=p['product_id'])
    review=catalog.call('get_reviews',product_id=p['product_id'])
    stock=catalog.call('check_stock',product_id=p['product_id'],city=p['city'])
    amount=product['price'] if product['price']<=budget and review['average_rating']>=p['min_rating'] and stock['available'] else 0
    return catalog.call('convert_currency',amount=amount,from_currency='PKR',to_currency=p['currency']),[]
