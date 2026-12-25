from pathlib import Path
from html import escape, unescape
from base64 import b64encode
import csv, re
from markdown_it import MarkdownIt

root = Path(__file__).resolve().parent.parent/'silent48'
out=Path(__file__).resolve().parent
md = (root/'SOURCES.md').read_text(encoding='utf8')
markdown = MarkdownIt("commonmark", {"html": False}).enable("table")
html = markdown.render(md)
header, intro, *sections = html.split("<h2>")
header=header.split("</h1>",1)[1].strip()
header=header.replace("核查日期为 2026 年 12 月 25 日。","").replace("<strong>本次确认了两项符合录制方式的研究。已整理 59 条公开文本标签，取得可用于训练的原视频 0 段。</strong> ", "")
toc=['#get','#other','#evaluate','#files']
assert len(sections)==3
def section(string,idx):
    string = '<section id="'+toc[idx][1:]+'"><h2>'+string+'</section>'
    return string.replace('<table>', '<div class="table"><table>').replace('</table>','</table></div>')
def button(name, path, kind='text/plain'):
 b=b64encode(path.read_bytes()).decode('ascii')
 return f'<a class="download" download="{escape(path.name)}" href="data:{kind};base64,{b}">{name} ↓</a>'
def request(slug, title, lang):
 path=root/'sources'/('request-'+slug+'.txt')
 s=escape(path.read_text(encoding='utf8'))
 return '<details><summary>'+title+'</summary><div class="body"><p class="draft" lang="'+lang+'">'+s+'</p>'+button('保存邮件草稿',path)+'</div></details>'
requests = '<section id="contact"><h2>给作者的申请邮件</h2><p>以下为草稿，没有发送。请按真实身份补上署名和联系方式，并根据实际用途调整内容。</p>'+request('Lip-Interact','给清华喻纯老师的中文申请','zh-CN')+request('Beyond-Voice','给 Yuanchao Li 的英文申请','en')+'</section>'
data=root/'sources/public-prompts-59.csv'
with data.open(encoding='utf-8-sig') as f: rows=list(csv.DictReader(f))
labels='<section id="labels"><h2>59 个原始标签</h2><p>下列内容仅为文字。每条的出处、任务类别和原图行号或标签编号都在 CSV 里。</p>'
groups={'S':'系统','H':'主屏幕','W':'微信','N':'记事本','P':'弹窗','emotion':'情感表达','command':'指令'}
for src in ['Lip-Interact','Beyond Voice']:
 labels+='<h3>'+src+'</h3>'
 for g,zh in groups.items():
    texts=[x['text'] for x in rows if x['source']==src and x['group']==g]
    if not texts:continue
    labels+='<div class="row"><b>'+zh+'</b><div>'+'、'.join(texts)+'</div></div>'
labels+=button('保存 59 条标签',data,'text/csv')+'</section>'
style="""
:root{--ink:#172023;--muted:#58696d;--accent:#006357;--paper:#fff;--faint:#e0e8e6;--wash:#f3f7f6}
*{box-sizing:border-box}body{margin:0;background:var(--wash);color:var(--ink);font:16px/1.8 -apple-system,system-ui,'PingFang SC','Microsoft YaHei',sans-serif;overflow-wrap:anywhere}
main,header,nav,footer{width:min(960px,94%);margin:auto}
header{padding:44px 22px 8px}
h1,h2,h3{font-weight:680;line-height:1.4;letter-spacing:-.01em;text-wrap:balance}
h1{font-size:clamp(27px,5vw,44px);margin:10px 0 19px}h2{margin:0 0 15px;font-size:24px}
h3{font-size:19px;margin:30px 0 8px}p{margin:10px 0 14px}li{padding:4px 0}ul,ol{padding:0 0 0 1.5em}
a{color:var(--accent);text-decoration:underline;text-underline-offset:4px;text-decoration-thickness:1px}
header p{font-size:16px;color:var(--muted);max-width:55em}header strong{color:var(--ink)}
.kicker{font-size:13px;letter-spacing:.1em;font-weight:680;color:var(--accent)}
.stats{display:grid;grid-template-columns:1fr 1fr 1fr;background:#073f39;border-radius:16px;color:white;margin:21px 0 16px;padding:22px 0;gap:0}
.stats>div{padding:0 1.3em}.stats>div+div{border-left:1px solid #ffffff40}
.stats b{display:block;font:580 34px/1.1 system-ui;color:#bcf5db;margin-bottom:9px}
.stats span{font-size:14px;line-height:1.5;display:block}
nav{display:flex;padding:8px 22px 22px;gap:6px 24px;flex-wrap:wrap;align-items:center}
nav a{font-size:14px;font-weight:600}section{background:#fff;padding:32px 36px;border:1px solid var(--faint);border-radius:16px;margin:0 0 18px}
section p:last-child{margin-bottom:0}.table{border:1px solid var(--faint);border-radius:12px;overflow:hidden}
table{width:100%;border-collapse:collapse;font-size:15px;line-height:1.65}th,td{vertical-align:top;text-align:left;padding:14px 16px}
th{background:#e9f3f0;color:#19463f;font-weight:650}th:first-child{width:21%}td{border-top:1px solid var(--faint)}
tr:nth-child(even) td{background:#fafbfb}.row{display:grid;grid-template-columns:5em 1fr;gap:.5em;padding:10px 0;border-bottom:1px solid var(--faint)}
.row b{color:var(--muted);font-weight:530}
.download{display:inline-block;background:#006357;color:#fff;font-size:14px;padding:8px 16px;border-radius:9px;text-decoration:none;font-weight:620;margin-top:18px}
a:hover{color:#1646a3}.download:hover{background:#064d41;color:white}summary{cursor:pointer;font-weight:610;line-height:1.7;padding:12px 17px;color:var(--accent)}
details{border:1px solid var(--faint);border-radius:10px;margin-top:10px}details .body{padding:0 18px 18px}.draft{white-space:pre-wrap;font-size:15px;line-height:1.7}
footer{padding:12px 20px 50px;color:var(--muted);font-size:14px}
@media(max-width:695px){body{font-size:15px}header{padding:26px 7px 6px}section{padding:20px 16px}h2{font-size:21px}
nav{padding:5px 8px 18px;gap:7px 16px}.stats{padding:15px 0}.stats>div{padding:0 11px}.stats b{font-size:28px}.stats span{font-size:12px}
table,tbody,tr,td{display:block}thead{display:none}td{padding:5px 13px 8px;border:0}td:first-child{padding-top:13px;font-weight:640}
tr+tr{border-top:1px solid var(--faint)}td:last-child{padding-bottom:13px}
#get td:nth-child(2):before{content:"采集范围　";color:var(--muted)}#get td:nth-child(3):before{content:"获取状态　";color:var(--muted)}#get td:nth-child(4):before{content:"优先用途　";color:var(--muted)}}
@media print{body{background:white;font-size:10pt}nav,.download,footer{display:none}section{padding:12px 0;border:0}tr,h2,h3{break-inside:avoid}h2,h3{break-after:avoid}header{padding:0}main,header{width:100%}.stats{background:none;color:#123}.stats b{color:#075045}table{font-size:9pt}th,td{padding:6px}.table{overflow:visible}a{text-decoration:none}details:not([open]){display:none}}
"""
page=f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"><title>普通话无声口型数据核查 · 默词</title><style>{style}</style></head>
<body><header id="top"><div class="kicker">默词 MOCHI　/　数据核查　·　2026.12.25</div><h1>普通话无声口型数据核查</h1>
<div class="stats"><div><b>2</b><span>项研究符合拍摄条件</span></div><div><b>59</b><span>条公开文本标签</span></div><div><b>0</b><span>段已获训练许可的原片</span></div></div>{header}</header>
<nav><a href="#get">优先申请</a><a href="#contact">邮件草稿</a><a href="#labels">原始标签</a><a href="#other">其他语料</a><a href="#evaluate">验证方法</a><a href="#files">核查范围</a></nav>
<main>{section(intro,0)}{requests}{labels}{section(sections[0],1)}{section(sections[1],2)}{section(sections[2],3)}</main><footer><a href="#top">回到开头 ↑</a>　·　离线可读，访问论文与项目链接时需要联网。</footer></body></html>"""
(root/'SOURCES.html').write_text(page,encoding="utf8")
(out/'Mochi-Silent-ZH-Sources.html').write_text(page,encoding="utf8")
(out/'Mochi-Silent-ZH-Sources.md').write_text(md,encoding='utf8')
