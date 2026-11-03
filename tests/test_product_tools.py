"""Product tools are typed, deterministic, detached from fixtures, and offline."""
from copy import deepcopy
import pytest
from jsonschema import Draft202012Validator
from typedflow.catalog import load_domains
from typedflow.catalog.errors import ToolError
from typedflow.catalog.registry import apply_drift

C = load_domains()
CALLS = [
    ('search_products',{'category':'laptop','max_price':200000}),
    ('search_catalog',{'category':'laptop','max_price':200000}),
    ('filter_min_ram',{'items':C.call('search_products',category='laptop',max_price=200000)['items'],'min_ram_gb':16}),
    ('rank_items',{'items':C.call('search_products',category='laptop',max_price=200000)['items'],'key':'rating'}),
    ('summarize',{'items':C.call('search_products',category='laptop',max_price=200000)['items'],'limit':2}),
    ('get_product',{'product_id':'P-001'}),
    ('get_product_summary',{'product_id':'P-001'}),
    ('get_reviews',{'product_id':'P-001'}),
    ('check_stock',{'product_id':'P-001','city':'Karachi'}),
    ('convert_currency',{'amount':280,'from_currency':'PKR','to_currency':'USD'})
]


@pytest.mark.parametrize('name,args',CALLS)
def test_calls_satisfy_contracts_and_do_not_mutate_inputs(name,args):
    original = deepcopy(args)
    spec = C.describe(name)
    Draft202012Validator.check_schema(spec['input_schema'])
    Draft202012Validator.check_schema(spec['output_schema'])
    Draft202012Validator(spec['input_schema']).validate(args)
    a,b = C.call(name,**args),C.call(name,**args)
    assert a==b and args==original
    Draft202012Validator(spec['output_schema']).validate(a)


@pytest.mark.parametrize('name,args',[c for c in CALLS if C.get(c[0]).alternates])
def test_alternate_contract_behavior_and_drift(name,args):
    spec = C.get(name)
    alt = spec.alternates[0]
    assert C.describe(alt)['input_schema']==C.describe(name)['input_schema']
    assert C.describe(alt)['output_schema']==C.describe(name)['output_schema']
    assert C.call(alt,**args)==C.call(name,**args)
    drifted = apply_drift(spec,C.call(name,**args))
    Draft202012Validator(C.describe(name,2)['output_schema']).validate(drifted)
    assert list(Draft202012Validator(C.describe(name)['output_schema']).iter_errors(drifted))


@pytest.mark.parametrize('name,args',[
    ('get_product',{'product_id':'missing'}),
    ('check_stock',{'product_id':'P-001','city':'missing'}),
    ('search_products',{'category':'laptop','max_price':'200000'}),
    ('filter_min_ram',{'items':[],'min_ram_gb':True}),
    ('rank_items',{'items':[],'key':'stars'}),
    ('summarize',{'items':[],'limit':-1}),
    ('convert_currency',{'amount':1,'from_currency':'XXX','to_currency':'USD'}),
    ('convert_currency',{'amount':float('nan'),'from_currency':'PKR','to_currency':'USD'}),
    ('get_product',{'product_id':'P-001','extra':1})])
def test_invalid_inputs_are_tool_errors(name,args):
    with pytest.raises(ToolError): C.call(name,**args)


def test_empty_and_detached_outputs():
    assert C.call('search_products',category='missing',max_price=100)['items']==[]
    assert C.call('summarize',items=[],limit=2)=={'summary':'','count':0}
    assert C.call('get_reviews',product_id='P-007')['average_rating']==0
    product = C.call('get_product',product_id='P-001')
    product['price']=0
    assert C.call('get_product',product_id='P-001')['price']==185000


def test_price_rating_order_and_currency_rounding():
    items=C.call('search_products',category='laptop',max_price=200000)['items']
    assert C.call('rank_items',items=items,key='price')['items'][0]['product_id']=='P-003'
    assert C.call('rank_items',items=items,key='rating')['items'][0]['product_id']=='P-004'
    assert C.call('convert_currency',amount=1.005,from_currency='USD',to_currency='USD')['amount']==1.01
