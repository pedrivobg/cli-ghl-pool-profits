import sys; sys.path.insert(0,'/home/user/cli-ghl-pool-profits/scripts')
import os; os.chdir('/home/user/cli-ghl-pool-profits/scripts')
from _common import load_dotenv; load_dotenv()
from cli_anything.gohighlevel.utils.agency import SERVICES, Agency
a=Agency(); LOC='hmzX5j1dPhOQKX2dH4kf'
a.call('PUT',SERVICES,f'/locations/{LOC}',body={'name':sys.argv[1]})
import time; time.sleep(2)
l=a.call('GET',SERVICES,f'/locations/{LOC}'); print('location name now:', l.get('location',l).get('name'))
