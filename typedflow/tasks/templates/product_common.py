"""Fixture-driven parameters shared by the product task templates."""
from itertools import combinations
from typedflow.catalog.domains.product.tools import FX, PRODUCT, SUMMARY, MONEY


def quote_candidates() -> list[dict]:
    """Vary eligibility using product, city, review threshold and currency budget."""
    return [{'product_id':p['product_id'],'city':city,'min_rating':rating,
             'budget':budget,'currency':currency}
            for p in FX['products'] for city in FX['stock'] for rating in [3.0,4.5]
            for budget,currency in [(700,'USD'),(800,'USD'),(600,'EUR')]]


def reviewed_candidates() -> list[dict]:
    """Budgets always leave two candidates and at least one stocked choice."""
    result=[]
    for category,cap in [('laptop',200000),('laptop',220000),('laptop',260000),('tablet',130000)]:
        ranked=sorted([p for p in FX['products'] if p['category']==category and p['price']<=cap],key=lambda p:p['rating'],reverse=True)[:2]
        for city in FX['stock']:
            if len(ranked)==2 and any(FX['stock'][city][p['product_id']]>0 for p in ranked):
                result.append({'category':category,'max_price':cap,'city':city})
    return result


def multicity_candidates() -> list[dict]:
    """Candidate pairs always include a product stocked in both requested cities."""
    result=[]
    for a,b in combinations(FX['products'],2):
        for city_a,city_b in combinations(FX['stock'],2):
            if any(FX['stock'][city_a][p['product_id']]>0 and FX['stock'][city_b][p['product_id']]>0 for p in [a,b]):
                result.append({'first_id':a['product_id'],'second_id':b['product_id'],
                               'city_a':city_a,'city_b':city_b})
    return result


def reviews_and_stock(catalog, product_id: str, cities: list[str]) -> tuple[float,bool]:
    """Independent reference operation, not a state-machine interpreter."""
    score=catalog.call('get_reviews',product_id=product_id)['average_rating']
    available=[catalog.call('check_stock',product_id=product_id,city=city)['available'] for city in cities]
    return score,all(available)
