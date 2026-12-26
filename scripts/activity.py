import os, json, datetime as dt, collections, urllib.request, urllib.parse, subprocess, sys
from pathlib import Path
from html import escape
from math import log
snapshot=len(sys.argv)>1
if snapshot:
    repos=json.load(open(sys.argv[1]))
    end=dt.date(2026,12,18)
    days=collections.Counter(dt.date.fromisoformat(t[:10]) for times in repos.values() for t in times)
    stats=[('Public repos',len(repos)),('Commits sampled',sum(days.values())),('Active days',len(days))]
    bars=collections.Counter({'Web tools':4,'Campus & learning':4,'Apple apps':2,'Vue experiments':2})
    title='Project mix'
    note='Repository activity   /   Up to 30 recent commits per project, all authors'
else:
    query="""query($cursor:String){user(login:"TotoLinDev"){
      contributionsCollection {totalCommitContributions totalPullRequestContributions contributionCalendar{
        weeks{contributionDays{date contributionCount}}}}
      repositories(first:100,after:$cursor,privacy:PUBLIC,ownerAffiliations:OWNER,isFork:false){
        pageInfo{hasNextPage endCursor} nodes{name stargazerCount languages(first:20,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}}}}"""
    cursor=None
    repos=[]
    while True:
        req=urllib.request.Request('https://api.github.com/graphql',json.dumps(dict(query=query,variables=dict(cursor=cursor))).encode(),headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Content-Type':'application/json'})
        result=json.load(urllib.request.urlopen(req,timeout=40))
        if result.get('errors'): raise RuntimeError(result['errors'])
        user=result['data']['user']
        batch=user['repositories']
        repos.extend(x for x in batch['nodes'] if x['name']!='TotoLinDev')
        if not batch['pageInfo']['hasNextPage']: break
        cursor=batch['pageInfo']['endCursor']
    col=user['contributionsCollection']
    days={dt.date.fromisoformat(d['date']):d['contributionCount'] for w in col['contributionCalendar']['weeks'] for d in w['contributionDays']}
    end=max(days)
    contributions=sum(days.values())
    stats=[('Public projects',len(repos)),('Stars',sum(r['stargazerCount'] for r in repos)),('Commits · year',col['totalCommitContributions']),('PRs · year',col['totalPullRequestContributions'])]
    bars=collections.Counter()
    for r in repos:
        for edge in r['languages']['edges']: bars[edge['node']['name']]+=edge['size']
    title='Languages by bytes'
    note='GitHub contributions   /   Last 32 weeks'
colors=['#68eddb','#67adff','#b395ff','#f5a7d7']
s=['<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="430" viewBox="0 0 1080 430"><rect width="1080" height="430" rx="22" fill="#0d1734"/><g font-family="Arial,sans-serif" fill="#ecf3ff">']
def label(x,y,t,size=18,c='#c2cfed'):
    s.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{c}">{escape(str(t))}</text>')
for i,(k,v) in enumerate(stats):
    x=35+i*(640//len(stats))
    label(x,63,v,40,colors[i])
    label(x,94,k,17)
label(715,44,title,23,'white')
total=sum(bars.values())
for i,(k,v) in enumerate(bars.most_common(4)):
    y=91+i*67
    label(715,y,k,19)
    label(973,y,f'{100*v/total:.1f}%',17,colors[i])
    for w,c in [(320,'#263455'),(320*v/total,colors[i])]:
        s.append(f'<rect x="715" y="{y+12}" width="{w}" height="9" rx="4" fill="{c}"/>')
start=end-dt.timedelta(days=(end.weekday()+1)%7+31*7)
weeks=[]
points=[]
maximum=max(days.values(),default=0) or 1
for i in range(32):
    x=36+i*20
    week=start+dt.timedelta(days=i*7)
    if week.day<=7 and i<31: label(x,210,week.strftime('%b'),15)
    weekly=0
    for j in (range(7) if i%2==0 else reversed(range(7))):
        d=week+dt.timedelta(days=j)
        if d>end: continue
        n=days.get(d,0)
        weekly+=n
        y=225+j*20
        fill=colors[min(3,int(log(n+1)/log(maximum+1)*4))] if n else '#202f54'
        if n: points.append(f'{x+8},{y+8}')
        s.append(f'<rect x="{x}" y="{y}" width="16" height="16" rx="4" fill="{fill}"><title>{d} · {n}</title></rect>')
    weeks.append(weekly)
path=' '.join(f'{44+i*20},{176-56*w/(max(weeks) or 1):.2f}' for i,w in enumerate(weeks))
s.append(f'<polygon points="44,180 {path} 664,180" fill="#223d70"/><polyline points="{path}" stroke="#79c9ff" stroke-width="3" fill="none"/>')
if len(points)>1:
    route=' '.join(points+points[-2::-1])
    s.append(f'''<style>@keyframes crawl{{to{{stroke-dashoffset:-1000}}}}.snake{{animation:crawl 22s linear infinite}}@media(prefers-reduced-motion:reduce){{.snake{{display:none}}}}</style><polyline class="snake" points="{route}" fill="none" stroke="#fff" stroke-opacity=".86" stroke-linejoin="round" stroke-width="9" stroke-linecap="round" pathLength="1000" stroke-dasharray="9 2 4 2 3 2 2 976"/>''')
label(35,400,note,16)
label(715,400,'Updated  '+str(end),16)
s.append('</g></svg>')
Path('assets/activity.svg').write_text(''.join(s))
if not snapshot:
    summary={'contributions':contributions,'publicProjects':len(repos),'prsThisYear':col['totalPullRequestContributions']}
    stats_path=Path('assets/stats.json')
    try:
        qs=urllib.parse.urlencode({'q':'is:pr is:merged author:TotoLinDev','per_page':1})
        req=urllib.request.Request('https://api.github.com/search/issues?'+qs,headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Accept':'application/vnd.github+json'})
        summary['mergedPRs']=json.load(urllib.request.urlopen(req,timeout=40))['total_count']
    except Exception as e:
        print('Merged PR lookup failed:',e,file=sys.stderr)
        summary['mergedPRs']=json.loads(stats_path.read_text()).get('mergedPRs',0) if stats_path.exists() else 0
    stats_path.write_text(json.dumps(summary,indent=2)+'\n')
    if os.environ.get('GITHUB_ACTIONS')=='true':
        subprocess.run(['git','add','assets/stats.json'],check=True)
