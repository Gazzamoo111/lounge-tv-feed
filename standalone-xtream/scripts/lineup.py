"""Read-only catalogue rehearsal. Only aggregate diagnostics leave the runner."""
import json, os, re, argparse
from collections import Counter,defaultdict
from refresh_epg import PRODUCTION_BUCKET, RELEASE_ID

def inspect(groups,rows):
    print('LINE_SCHEMA',sorted(rows[0]),sorted(groups[0]))
    print('LINE_TOTAL',len(rows),len(set(x['stream_id'] for x in rows)),len(groups))
    for g in groups:
        cat=str(g['category_id'])
        part=[x for x in rows if str(x['category_id'])==cat]
        names=[x['name'].casefold().strip() for x in part]
        print('LINE_GROUP',cat,len(part),len(names)-len(set(names)),sum(bool(x.get('epg_channel_id')) for x in part),sum(bool(x.get('stream_icon')) for x in part),sum(bool(re.search(r'^(?:uk|au|nz|usa?|tv|now tv|prime)\s*[|:-]',n)) for n in names))
    print('LINE_FIELDS',[(k,len(set(str(x.get(k)) for x in rows))) for k in rows[0]])
    print('LINE_ORDER',[str(g['category_id']) for g in groups])

def main():
    import boto3
    parser=argparse.ArgumentParser()
    parser.add_argument('--dry-run',action='store_true',required=True)
    parser.parse_args()
    account=os.environ['R2_ACCOUNT_ID']
    if not re.fullmatch('[a-f0-9]{32}',account):raise ValueError('Unexpected account')
    client=boto3.client('s3',endpoint_url=f'https://{account}.r2.cloudflarestorage.com',region_name='auto',
        aws_access_key_id=os.environ['R2_ACCESS_KEY_ID'],aws_secret_access_key=os.environ['R2_SECRET_ACCESS_KEY'])
    def read(key):
        with client.get_object(Bucket=PRODUCTION_BUCKET,Key=key)['Body'] as body:
            return json.load(body)
    release=read('current.json')['release']
    if not RELEASE_ID.fullmatch(release):raise ValueError('Invalid release')
    prefix=f'releases/{release}/catalog/'
    groups=read(prefix+'live_categories.json')
    rows=read(prefix+'live_all.json')
    inspect(groups,rows)
    if read('current.json')['release']!=release:raise ValueError('Catalogue changed during rehearsal')

if __name__=='__main__':main()
