"""Author the five manual product TFSMs; no solver outputs or LLM calls are used."""
import json
from pathlib import Path
from typedflow.tasks.product_builder import build_all
from typedflow.validator.types import json_type


def ref(path):return {'ref':path}
def const(value):return {'const':value}
def atom(path,op,value):return {'ref':path,'op':op,'value':value}
def available(key):return atom(key+'.available','==',const(True))


def spec_for(name: str, inputs: dict) -> dict:
    """Return the hand-authored control flow for one product template."""
    def action(tool,output_key,**args):return {'tool':tool,'args':args,'output_key':output_key}
    s={'spec_version':'tfsm/1','name':'product_'+name,
       'inputs':{k:{'type':json_type(v)} for k,v in inputs.items()},
       'initial':'start','states':[{'name':'start'}],'transitions':[],
       'output':ref('result'),'limits':{'max_visits_per_state':3,'max_steps':30}}
    current='start'
    def step(a):
        nonlocal current
        dest='after_'+str(len(s['transitions'])+1)
        s['states'].append({'name':dest})
        s['transitions'].append({'id':'t'+str(len(s['transitions'])+1),'trigger':'step_'+str(len(s['transitions'])+1),
                                 'source':current,'dest':dest,'action':a})
        current=dest
    def finish(a,guard=None):
        if not any(x['name']=='done' for x in s['states']):s['states'].append({'name':'done','terminal':'success'})
        t={'id':'t'+str(len(s['transitions'])+1),'trigger':'finish_'+str(len(s['transitions'])+1),
           'source':current,'dest':'done','action':a}
        if guard is not None:t['guard']=guard
        s['transitions'].append(t)
    def abstain():
        s['states'].append({'name':'abstain','terminal':'abstained'})
        s['transitions'].append({'id':'abstain','trigger':'abstain','source':current,'dest':'abstain'})
    if name in ['budget_shortlist','ram_shortlist']:
        step(action('search_catalog' if name=='budget_shortlist' else 'search_products','search',
                    category=ref('input.category') if name=='budget_shortlist' else const('laptop'),max_price=ref('input.max_price')))
        items='search.items'
        if name=='ram_shortlist':
            step(action('filter_min_ram','filtered',items=ref(items),min_ram_gb=ref('input.min_ram_gb')))
            items='filtered.items'
        step(action('rank_items','ranked',items=ref(items),key=const('price' if name=='budget_shortlist' else 'rating')))
        finish(action('summarize','result',items=ref('ranked.items'),limit=ref('input.limit')))
    elif name=='currency_quote':
        step(action('convert_currency','budget',amount=ref('input.budget'),from_currency=ref('input.currency'),to_currency=const('PKR')))
        step(action('get_product','product',product_id=ref('input.product_id')))
        step(action('get_reviews','reviews',product_id=ref('input.product_id')))
        step(action('check_stock','stock',product_id=ref('input.product_id'),city=ref('input.city')))
        guard={'all':[atom('product.price','<=',ref('budget.amount')),
                      atom('reviews.average_rating','>=',ref('input.min_rating')),available('stock')]}
        finish(action('convert_currency','result',amount=ref('product.price'),from_currency=const('PKR'),to_currency=ref('input.currency')),guard)
        finish(action('convert_currency','result',amount=const(0),from_currency=const('PKR'),to_currency=ref('input.currency')))
    elif name=='reviewed_choice':
        step(action('search_products','search',category=ref('input.category'),max_price=ref('input.max_price')))
        step(action('rank_items','ranked',items=ref('search.items'),key=const('rating')))
        first,second='ranked.items.0.product_id','ranked.items.1.product_id'
        step(action('get_reviews','first_reviews',product_id=ref(first)))
        step(action('check_stock','first_stock',product_id=ref(first),city=ref('input.city')))
        step(action('get_reviews','second_reviews',product_id=ref(second)))
        step(action('check_stock','second_stock',product_id=ref(second),city=ref('input.city')))
        guard={'all':[available('first_stock'),{'any':[{'not':available('second_stock')},
                     atom('first_reviews.average_rating','>=',ref('second_reviews.average_rating'))]}]}
        finish(action('get_product','result',product_id=ref(first)),guard)
        finish(action('get_product','result',product_id=ref(second)),available('second_stock'))
        abstain()
    elif name=='multicity_choice':
        for label,pid in [('first','input.first_id'),('second','input.second_id')]:
            step(action('get_reviews',label+'_reviews',product_id=ref(pid)))
            for suffix,city in [('a','input.city_a'),('b','input.city_b')]:
                step(action('check_stock',label+'_stock_'+suffix,product_id=ref(pid),city=ref(city)))
        first_available={'all':[available('first_stock_a'),available('first_stock_b')]}
        second_available={'all':[available('second_stock_a'),available('second_stock_b')]}
        guard={'all':[first_available,{'any':[{'not':second_available},
                     atom('first_reviews.average_rating','>=',ref('second_reviews.average_rating'))]}]}
        finish(action('get_product','result',product_id=ref('input.first_id')),guard)
        finish(action('get_product','result',product_id=ref('input.second_id')),second_available)
        abstain()
    else:raise ValueError(f'Unknown product template: {name}')
    return s


def main() -> None:
    """Write manual JSON artifacts from the authored control-flow templates."""
    folder=Path(__file__).parent
    for task in build_all():
        if task['split']=='dev':
            (folder/f"product_{task['template']}.json").write_text(json.dumps(spec_for(task['template'],task['inputs']),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':main()
