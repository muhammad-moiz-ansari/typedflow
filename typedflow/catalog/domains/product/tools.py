"""Typed deterministic product tools, migrated without modifying Phase 1 evidence."""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal, ROUND_HALF_UP
from functools import wraps
import math
from typing import Any, Callable

from jsonschema import Draft202012Validator
from typedflow.catalog.errors import ToolError
from typedflow.catalog.registry import load_fixtures, register_alternate, tool

FX = load_fixtures('product')
STRING = {'type': 'string'}
NUMBER = {'type': 'number', 'minimum': 0}
PRODUCT = {'type':'object', 'required':['product_id','name','category','price','ram_gb','rating'],
           'properties':{'product_id':STRING,'name':STRING,'category':STRING,'price':NUMBER,
                         'ram_gb':{'type':'integer','minimum':0},'rating':{'type':'number','minimum':0,'maximum':5}},
           'additionalProperties':False}
ITEMS = {'type':'array','items':PRODUCT}
ITEMS_OUT = {'type':'object','required':['items','count'],
             'properties':{'items':ITEMS,'count':{'type':'integer','minimum':0}},'additionalProperties':False}
SUMMARY = {'type':'object','required':['summary','count'],
           'properties':{'summary':STRING,'count':{'type':'integer','minimum':0}},'additionalProperties':False}


def _input(**props: dict) -> dict:
    return {'type':'object','required':list(props),'properties':props,'additionalProperties':False}


def _typed(name: str, input_schema: dict, output_schema: dict, **metadata: Any) -> Callable:
    """Register a product tool with input validation even for direct solver calls."""
    def decorate(fn: Callable) -> Callable:
        @wraps(fn)
        def checked(**args: Any) -> Any:
            errors = list(Draft202012Validator(input_schema).iter_errors(args))
            if errors:
                raise ToolError(f'{name}: {errors[0].message}')
            return fn(**args)
        tool(name,'product',input_schema,output_schema,**metadata)(checked)
        return checked
    return decorate


def _product(product_id: str) -> dict:
    for product in FX['products']:
        if product['product_id'] == product_id:
            return deepcopy(product)
    raise ToolError(f'unknown product: {product_id}')


@_typed('search_products', _input(category=STRING,max_price=NUMBER), ITEMS_OUT,
        alternates=['search_products_backup'], drift=('items','products'))
def search_products(category: str, max_price: float) -> dict:
    """Find products under a PKR price cap, retaining fixture order."""
    items = [deepcopy(p) for p in FX['products'] if p['category']==category and p['price']<=max_price]
    return {'items':items,'count':len(items)}


@_typed('search_catalog', _input(category=STRING,max_price=NUMBER), ITEMS_OUT)
def search_catalog(category: str, max_price: float) -> dict:
    """Legacy catalog search, now returning fully typed product records with IDs."""
    return search_products(category=category,max_price=max_price)


@_typed('filter_min_ram', _input(items=ITEMS,min_ram_gb={'type':'integer','minimum':0}), ITEMS_OUT)
def filter_min_ram(items: list[dict], min_ram_gb: int) -> dict:
    """Retain products meeting the minimum RAM, preserving their order."""
    chosen = deepcopy([p for p in items if p['ram_gb']>=min_ram_gb])
    return {'items':chosen,'count':len(chosen)}


@_typed('rank_items', _input(items=ITEMS,key={'type':'string','enum':['price','rating','ram_gb']}), ITEMS_OUT)
def rank_items(items: list[dict], key: str) -> dict:
    """Sort price ascending, rating or RAM descending, with stable ties."""
    ranked = sorted(deepcopy(items),key=lambda p:p[key],reverse=key!='price')
    return {'items':ranked,'count':len(ranked)}


@_typed('summarize', _input(items=ITEMS,limit={'type':'integer','minimum':0}), SUMMARY)
def summarize(items: list[dict], limit: int) -> dict:
    """Summarize at most limit products in the legacy text format."""
    chosen = items[:limit]
    return {'summary':'; '.join(f"{p['name']} (PKR {p['price']}, {p['ram_gb']} GB RAM, rating {p['rating']})" for p in chosen),'count':len(chosen)}


@_typed('get_product', _input(product_id=STRING), PRODUCT,
        alternates=['get_product_backup'],drift=('price','unit_price'))
def get_product(product_id: str) -> dict:
    """Get one structured product by ID; price is in PKR."""
    return _product(product_id)


@_typed('get_product_summary',_input(product_id=STRING),{'type':'string'})
def get_product_summary(product_id: str) -> str:
    """DECOY: a human-readable string, not a structured product record."""
    p = _product(product_id)
    return f"{p['name']}: PKR {p['price']}"


REVIEW = _input(review_id=STRING,score={'type':'integer','minimum':1,'maximum':5},text=STRING)
REVIEWS = _input(product_id=STRING,reviews={'type':'array','items':REVIEW},
                 average_rating={'type':'number','minimum':0,'maximum':5},count={'type':'integer','minimum':0})


@_typed('get_reviews',_input(product_id=STRING),REVIEWS,
        alternates=['get_reviews_backup'],drift=('average_rating','mean_score'))
def get_reviews(product_id: str) -> dict:
    """Get fixture reviews; average_rating is zero when no reviews exist."""
    _product(product_id)
    reviews = deepcopy(FX['reviews'][product_id])
    average = round(sum(r['score'] for r in reviews)/len(reviews),2) if reviews else 0.0
    return {'product_id':product_id,'reviews':reviews,'average_rating':average,'count':len(reviews)}


STOCK = _input(product_id=STRING,city=STRING,available={'type':'boolean'},quantity={'type':'integer','minimum':0})


@_typed('check_stock',_input(product_id=STRING,city=STRING),STOCK,
        alternates=['check_stock_backup'],drift=('available','in_stock'))
def check_stock(product_id: str, city: str) -> dict:
    """Check stock in an exact city: Karachi, Lahore or Islamabad."""
    _product(product_id)
    if city not in FX['stock']:
        raise ToolError(f'unknown city: {city}')
    quantity = FX['stock'][city][product_id]
    return {'product_id':product_id,'city':city,'available':quantity>0,'quantity':quantity}


CURRENCIES = {'type':'string','enum':list(FX['currency_to_pkr'])}
MONEY = _input(amount=NUMBER,currency=STRING)


@_typed('convert_currency',_input(amount=NUMBER,from_currency=CURRENCIES,to_currency=CURRENCIES),MONEY,
        alternates=['convert_currency_backup'],drift=('amount','converted_amount'))
def convert_currency(amount: float, from_currency: str, to_currency: str) -> dict:
    """Convert with fixed synthetic research rates, rounded half-up to two decimals."""
    if not math.isfinite(amount):
        raise ToolError('amount must be finite')
    rates = FX['currency_to_pkr']
    value = Decimal(str(amount))*Decimal(str(rates[from_currency]))/Decimal(str(rates[to_currency]))
    return {'amount':float(value.quantize(Decimal('0.01'),rounding=ROUND_HALF_UP)),'currency':to_currency}


for _name in ['search_products','get_product','get_reviews','check_stock','convert_currency']:
    register_alternate(_name,_name+'_backup')
