import urllib.parse as u, urllib.request as r, json
for s in ['"silent articulation" "lipreading" "Mandarin" video dataset','"silent speech" "Mandarin" lip reading dataset','"mouthed" silent mandarin lipreading','"silent" "lip-reading" "Chinese" optical silent speech video','silent vs voiced lip reading Mandarin visual speech']:
 try:
    url='https://api.openalex.org/works?'+u.urlencode({'search':s,'per_page':9,'select':'title,doi,publication_year'})
    ans=json.load(r.urlopen(url,timeout=12))
    print(s,ans['meta']['count'])
    for d in ans['results']:print(d['title'],d['publication_year'],d['doi'])
 except Exception as exc:print(str(exc))
