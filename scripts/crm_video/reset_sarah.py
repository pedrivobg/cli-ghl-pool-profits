import sys; sys.path.insert(0,'.')
from _common import load_dotenv; load_dotenv()
from cli_anything.gohighlevel.utils.agency import SERVICES, Agency
a=Agency(); LOC='hmzX5j1dPhOQKX2dH4kf'
pipe=next(p for p in a.pipelines(LOC) if p['name']=='Pool Leads'); S={s['name']:s['id'] for s in pipe['stages']}
for o in a.call('GET',SERVICES,'/opportunities/search',params={'location_id':LOC,'limit':100})['opportunities']:
    if o['name'].startswith('Sarah Mitchell'):
        a.call('PUT',SERVICES,f"/opportunities/{o['id']}",body={'pipelineId':pipe['id'],'pipelineStageId':S['🆕 New Lead'],'status':'open'}); print('Sarah -> New Lead')
