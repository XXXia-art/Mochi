from pathlib import Path
from html import escape
import re
s=Path(__file__).with_name('Mochi-competitors.md')
ss=s.read_text(encoding="utf-8").strip().split('\n')
def inline(line):
 line=escape(line)
 line=re.sub(r'\[(.+?)\]\((https://[^)]+)\)',r'<a href="\2" target="_blank" rel="noopener noreferrer">\1</a>',line)
 return re.sub(r'\*\*([^*]+)\*\*',r'<strong>\1</strong>',line)
html="""<!doctype html>
<html lang="zh-Hans"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>中文唇语输入的竞品地图 · 默词</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f8faf8;color:#203337;font:16px/1.76 -apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei','Noto Sans CJK SC',sans-serif}
header{background:#133a39;color:#f6fff8;border-bottom:5px solid #8cd7be}main,.intro{max-width:1090px;margin:auto;padding:0 clamp(18px,4vw,45px)}
.intro{padding-top:43px;padding-bottom:38px}.eyebrow{color:#a6ddcb;font-size:14px;letter-spacing:.05em}h1,h2{line-height:1.35;letter-spacing:-.02em}h1{margin:12px 0 19px;font-size:clamp(29px,4.5vw,48px)}
header p{font-size:17px;color:#edf7f2;max-width:915px;margin:0}header strong{color:#b1f0d6}main{padding-bottom:68px}
nav{display:flex;flex-wrap:wrap;gap:7px 19px;margin:20px 0 15px;padding:0 0 14px;border-bottom:1px solid #d6e3dd}
nav a{color:#27564a;text-decoration:none;font-weight:600;font-size:15px}
a{color:#096654;text-underline-offset:3px;text-decoration-color:#68a99b}a:hover,a:focus-visible{color:#944207;text-decoration:underline}a:focus-visible{outline:2px solid #197c6d;outline-offset:3px}
h2{margin:36px 0 11px;font-size:24px;color:#163d36;scroll-margin-top:16px}h2 span{font-variant-numeric:tabular-nums;font-weight:500;margin-right:13px;color:#418276}
p{margin:10px 0}.note{font-size:14px;color:#486560}table{width:100%;border-spacing:0;margin-top:18px;border:1px solid #d4dfd9;border-radius:12px;overflow:hidden;background:white;table-layout:fixed}
th,td{padding:15px 18px;text-align:left;vertical-align:top;font-size:15px;line-height:1.67;overflow-wrap:anywhere}
th{background:#e4efea;color:#355b53;font-size:14px}th:first-child{width:24%}th:nth-child(2){width:37%}
td{border-top:1px solid #e3ebe8}td:first-child{color:#576c68;font-size:14px}td:first-child a{font-weight:650;font-size:16px}tr:hover td{background:#f5faf7}
ul{padding-left:22px}li{margin:10px 0}li::marker{color:#469887}footer{color:#45655e;font-size:14px;border-top:1px solid #c9d9d2;padding-top:16px;margin-top:36px}
@media(max-width:730px){
body{font-size:15px}.intro{padding-top:29px;padding-bottom:25px}header p{font-size:16px}nav{gap:7px 14px}nav a{font-size:14px}h2{font-size:21px}
table,tbody,tr,td{display:block}table{background:transparent;overflow:visible;border:0}thead{display:none}tr{border-radius:10px;overflow:hidden;border:1px solid #d4dfd9;margin-bottom:12px;background:white}
td:first-child{background:#e4efea;padding:12px 15px}td{border:0;padding:10px 15px 1px}td:last-child{padding:10px 15px 14px}td:last-child:before{content:attr(data-heading)'　';color:#386c5f;font-weight:bold;font-size:13px}}
@media print{body{background:white;font-size:11pt}header{border-bottom:1px solid #42786c;background:white}.intro{padding-top:0;padding-bottom:9px}header,header p,header strong,.eyebrow{color:#162b22}nav,footer{display:none}main,.intro{padding-left:1mm;padding-right:1mm}h1{font-size:24pt;margin:8px 0}h2{font-size:15pt;margin:18px 0 6px}p,header p,li{font-size:10.5pt}td,td:first-child,td:first-child a,th{font-size:9.5pt;padding:7px}tr,li{break-inside:avoid}h2,h2+p{break-after:avoid}}
</style>"""
html+=f'<header id="top"><div class="intro"><div class="eyebrow">{ss[2]}</div><h1>{ss[0][2:]}</h1><p>{inline(ss[4])}</p></div></header><main>'
html+='<nav aria-label="目录">'+''.join(f'<a href="#n{i:02}">{i:02} {l}</a>' for i,l in enumerate(['桌面应用','系统输入法','替代方案','实测数据','产品建议'],1))+'</nav>'
html+=f'<p class="note">{inline(ss[6])}</p>'
in_table=False
in_list=False
for l in ss[7:]+['']:
 if in_table and not l.startswith('|'):
    html+='</tbody></table>';in_table=False
 if in_list and not l.startswith('- '):
    html+='</ul>';in_list=False
 if l.startswith('## '):
    n,title=l[3:].split('　')
    html+=f'<h2 id="n{n}"><span>{n}</span>{title}</h2>'
 elif l.startswith('|'):
    cols=[p.strip() for p in l[1:-1].split('|')]
    assert len(cols)==3
    if not in_table:
        labels=cols;in_table=True
        html+='<table><thead><tr>'+''.join(f'<th scope="col">{c}</th>' for c in cols)+'</tr></thead><tbody>'
    elif not l.startswith('| ---'):
        html+='<tr>'+''.join(f'<td data-heading="{labels[i]}">{inline(c)}</td>' for i,c in enumerate(cols))+'</tr>'
 elif l.startswith('- '):
    if not in_list:html+='<ul>';in_list=True
    html+='<li>'+inline(l[2:])+'</li>'
 elif l:html+='<p>'+inline(l)+'</p>'
html+='<footer><a href="#top">返回顶部 ↑</a>　·　默词 Mochi　2026.12.25</footer></main></html>'
s.with_suffix('.html').write_text(html,encoding="utf-8")
