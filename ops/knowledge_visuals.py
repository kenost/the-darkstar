#!/usr/bin/env python3
"""Optional, bounded source-grounded visual plans for knowledge entries."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import publish


def approved_plan(entry):
    sections = entry['sections']
    prompt = ('Choose at most two sections where an accurate text-free schematic genuinely clarifies the source-audited text. '
              'Avoid decoration. Physical-direction arrows are allowed; no labels. Return JSON {"visuals":'
              '[{"section":0,"prompt":"detailed geometrically accurate picture","alt":"short description",'
              '"caption":"explain conventions, idealization and limits","quote":"exact text from that section supporting the diagram"}]}. '
              'Never add facts or arrangements not present in the text. Return an empty list if no suitable schematic. '
              'Article: ' + json.dumps(entry, ensure_ascii=False))
    result=publish.parse_ai_json(publish.gateway_text(prompt,publish.RESEARCH_MODEL,'knowledge-diagram-plan',timeout=75,thinking='low'))
    proposals=result.get('visuals')
    if not isinstance(proposals,list): raise ValueError('Invalid figure plan')
    valid=[]; seen=set()
    for item in proposals[:2]:
        if not isinstance(item,dict) or type(item.get('section')) is not int: continue
        index=item['section']
        if index < 0 or index >= len(sections) or index in seen or sections[index].get('figure'): continue
        if any(not isinstance(item.get(k),str) or not 12 <= len(publish.clean(item[k])) <= 700 for k in ('prompt','caption','alt','quote')): continue
        if publish.clean(item['quote']) not in publish.clean(' '.join(sections[index]['paragraphs'])): continue
        valid.append(item);seen.add(index)
    if not valid: return []
    review=publish.parse_ai_json(publish.gateway_text('Independently audit these proposed diagrams against the corresponding source-reviewed article sections. Reject unsupported geometry or misleading captions; accept only if each picture would help explain the text. Return JSON {"approved_sections":[section indices]}. Article: '+json.dumps(entry,ensure_ascii=False)+' Proposals: '+json.dumps(valid,ensure_ascii=False),publish.REVIEW_MODEL,'knowledge-diagram-audit',timeout=75,thinking='low'))
    approved=review.get('approved_sections',[])
    if not isinstance(approved,list) or any(type(index) is not int for index in approved): return []
    return [v for v in valid if v['section'] in approved]


def visible_match(svg, section, proposal):
    """Render the actual sanitized SVG and ask a vision model; uncertain means omit."""
    with tempfile.TemporaryDirectory(prefix='darkstar-knowledge-visual-') as tmp:
        image=Path(tmp)/'figure.png'
        chrome=subprocess.run(['google-chrome','--headless','--no-sandbox','--disable-gpu','--hide-scrollbars','--screenshot='+str(image),'--window-size=1200,700',svg.resolve().as_uri()],capture_output=True,timeout=20)
        if chrome.returncode or not image.is_file(): return False
        instruction=('Independently review this ACTUAL schematic against the section and caption. '
                     'Check that visible geometry and any arrows correctly and clearly depict the text, not just artistic resemblance. '
                     'Reject misleading or missing essential elements, unreadable image, or uncertainty. '
                     'Do not infer unseen elements. Return ONLY JSON {"approved":true or false,"reason":"brief"}. '
                     'Section: '+json.dumps(section,ensure_ascii=False)+' Caption: '+proposal['caption'])
        cmd=[publish.OPENCLAW_BIN,'infer','image','describe','--agent',publish.OPENCLAW_AGENT,'--model',publish.REVIEW_MODEL,'--file',str(image),'--prompt',instruction,'--timeout-ms','60000','--json']
        result=subprocess.run(cmd,capture_output=True,text=True,timeout=70)
        if result.returncode: return False
        response=json.loads(result.stdout)
        text=response['outputs'][0]['text']
        return publish.parse_ai_json(text).get('approved') is True


def build(entry, slug):
    if not re.fullmatch(r'[a-z0-9-]+',slug): raise ValueError('Invalid slug')
    built=[]
    with tempfile.TemporaryDirectory(prefix='darkstar-knowledge-stage-') as tmp:
        for proposal in approved_plan(entry):
            name='knowledge-'+slug+'-'+uuid.uuid4().hex[:12]+'.svg'
            path=Path(tmp)/name
            try:
                publish.create_svg_cover(proposal['prompt'],path,diagram=True)
                if not visible_match(path,entry['sections'][proposal['section']],proposal):
                    continue
                built.append({'section':proposal['section'],'figure':{'name':name,'alt':proposal['alt'],'caption':proposal['caption']},'svg':path.read_text(encoding='utf-8')})
            except (ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
                print('Knowledge schematic omitted:',type(exc).__name__,file=sys.stderr)
    return built


def main():
    payload=json.load(sys.stdin)
    print(json.dumps({'figures':build(payload['entry'],payload['slug'])},ensure_ascii=False))

if __name__=='__main__': main()
