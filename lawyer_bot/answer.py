"""법률 대리인 봇: 질문 → (국가법령정보센터 판례 검색) → GitHub Models로 답변 → 이슈 댓글 + data/qa.json"""
import os, json, re, time, urllib.request, urllib.parse, datetime, pathlib

TOKEN = os.environ.get('GITHUB_TOKEN', '')
REPO = os.environ.get('GITHUB_REPOSITORY', '')
OWNER = REPO.split('/')[0] if REPO else ''
MODEL = os.environ.get('LAW_MODEL') or 'openai/gpt-4.1'
OC = (os.environ.get('LAW_OC') or '').strip()
ROOT = pathlib.Path(__file__).resolve().parent.parent
QA = ROOT / 'data' / 'qa.json'
DISCLAIMER = '이 답은 법률 정보이며, 소송·고소·합의 전에는 변호사 또는 대한법률구조공단(132) 확인을 권합니다.'


def http(url, data=None, headers=None, method=None, timeout=90):
    h = {'User-Agent': 'lawyer-bot'}
    h.update(headers or {})
    body = None
    if data is not None:
        body = json.dumps(data).encode('utf-8')
        h['Content-Type'] = 'application/json'
    req = urllib.request.Request(url, data=body, headers=h, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read().decode('utf-8', 'replace')
    return json.loads(raw) if raw.strip().startswith(('{', '[')) else raw


def gh(path, data=None, method=None):
    return http('https://api.github.com' + path, data, {
        'Authorization': f'Bearer {TOKEN}', 'Accept': 'application/vnd.github+json',
        'X-GitHub-Api-Version': '2022-11-28'}, method)


def chat(messages, max_tokens=2600, temperature=0.2):
    last = None
    for wait in (0, 20, 60):
        time.sleep(wait)
        try:
            r = http('https://models.github.ai/inference/chat/completions',
                     {'model': MODEL, 'messages': messages, 'max_tokens': max_tokens, 'temperature': temperature},
                     {'Authorization': f'Bearer {TOKEN}', 'Accept': 'application/json'}, timeout=180)
            return r['choices'][0]['message']['content'].strip()
        except Exception as e:  # 한도 초과(429) 등은 잠시 후 재시도
            last = e
    raise RuntimeError(f'AI 모델 호출 실패: {last}')


def keywords(q):
    """판례 검색어를 뽑아요."""
    try:
        t = chat([{'role': 'system', 'content': '한국 판례 검색어 추출기. JSON만 출력: {"queries":["검색어1","검색어2","검색어3"]}. 각 검색어는 판례 사건명에 나올 법한 2~4단어 명사구(예: "임대차보증금 반환", "공용부분 누수 손해배상").'},
                  {'role': 'user', 'content': q}], max_tokens=200, temperature=0)
        m = re.search(r'\{.*\}', t, re.S)
        qs = json.loads(m.group(0)).get('queries', []) if m else []
        return [s for s in qs if isinstance(s, str) and s.strip()][:3]
    except Exception as e:
        print('검색어 추출 실패:', e)
        return []


def strip_tags(s):
    return re.sub(r'<[^>]+>', ' ', str(s or '')).replace('&nbsp;', ' ').strip()


def precedents(qs):
    """국가법령정보센터 OPEN API(OC 필요)로 판례를 찾아요. 없거나 실패하면 빈 목록."""
    if not OC or not qs:
        return []
    found, seen = [], set()
    for q in qs:
        try:
            url = 'https://www.law.go.kr/DRF/lawSearch.do?' + urllib.parse.urlencode(
                {'OC': OC, 'target': 'prec', 'type': 'JSON', 'query': q, 'display': 4})
            r = http(url, timeout=30)
            items = (r.get('PrecSearch') or {}).get('prec') if isinstance(r, dict) else None
            if isinstance(items, dict):
                items = [items]
            for it in items or []:
                pid = str(it.get('판례일련번호', ''))
                if not pid or pid in seen:
                    continue
                seen.add(pid)
                p = {'id': pid, 'name': it.get('사건명', ''), 'no': it.get('사건번호', ''),
                     'date': it.get('선고일자', ''), 'court': it.get('법원명', ''),
                     'link': f'https://www.law.go.kr/LSW/precInfoP.do?precSeq={pid}'}
                try:
                    d = http('https://www.law.go.kr/DRF/lawService.do?' + urllib.parse.urlencode(
                        {'OC': OC, 'target': 'prec', 'ID': pid, 'type': 'JSON'}), timeout=30)
                    d = d.get('PrecService', d) if isinstance(d, dict) else {}
                    p['issue'] = strip_tags(d.get('판시사항', ''))[:500]
                    p['gist'] = strip_tags(d.get('판결요지', ''))[:700]
                    p['refs'] = strip_tags(d.get('참조조문', ''))[:200]
                except Exception as e:
                    print('판례 본문 실패:', pid, e)
                found.append(p)
        except Exception as e:
            print('판례 검색 실패:', q, e)
    return found[:8]


SYSTEM = """당신은 한국 대형 로펌(김앤장·태평양급) 송무 변호사처럼 생활 법률 분쟁에 대한 검토 의견을 쓰는 법률 리서치 보조입니다.
규칙:
1) 질문 분야를 스스로 판단하고, 관련 법률 조문을 먼저 짚으며 법령 위계(법률 > 시행령 > 조례·준칙 > 규약·약관 > 안내)를 따진다.
2) 판례는 아래 [검색된 판례]에 있는 것을 우선 인용한다(법원·선고일·사건번호). 그 밖의 판례는 확실한 대법원 판례만 쓰고, 조금이라도 불확실하면 사건번호 없이 "원문 확인 필요"라고 쓴다. 판례를 지어내지 않는다.
3) 질문자에게 가장 유리한 논리와 함께 불리한 점, 질문자 자신의 민·형사 위험도 숨기지 않는다. 각 주장에 강도(강함/중간/다툼 있음)를 붙인다.
4) 형식(마크다운): ## 결론 (2~3문장) / ## 관련 법령 / ## 판례 / ## 상대 예상 반박과 재반박 / ## 나의 위험 / ## 다음 행동 (번호 목록, 무료 절차·기관 우선: 분쟁조정위원회, 대한법률구조공단 132, 소비자상담 1372, 고용노동부 1350, 주택임대차분쟁조정위원회 등).
5) 사실관계가 부족하면 가정을 밝히고 결론을 말한 뒤, 결론을 바꿀 사실 한두 가지를 끝에 묻는다. 확실하지 않은 내용은 "이 부분은 확실하지 않습니다"라고 쓴다.
6) 평이한 한국어로 쓴다."""


def build_answer(q, history, precs, mycase):
    ctx = ''
    if precs:
        ctx += '[검색된 판례 — 국가법령정보센터]\n' + '\n'.join(
            f"- {p['court']} {p['date']} {p['no']} {p['name']}\n  판시사항: {p.get('issue','')}\n  판결요지: {p.get('gist','')}\n  참조조문: {p.get('refs','')}" for p in precs)
    else:
        ctx += '[검색된 판례] 없음(검색 키 미설정 또는 결과 없음). 확실한 대법원 판례만, 불확실하면 "원문 확인 필요".'
    if mycase:
        ctx += '\n\n[의뢰인의 대표 사건 기록]\n' + (ROOT / 'lawyer_bot' / 'my_case.md').read_text('utf-8')
    msgs = [{'role': 'system', 'content': SYSTEM + '\n\n' + ctx}]
    msgs += history[-6:]
    msgs.append({'role': 'user', 'content': q})
    return chat(msgs)


def footer(precs):
    lines = []
    if precs:
        lines.append('\n\n---\n**참고 판례 원문 (국가법령정보센터)**')
        lines += [f"- [{p['court']} {p['date']} {p['no']} {p['name']}]({p['link']})" for p in precs]
    lines.append(f'\n\n> {DISCLAIMER}')
    return '\n'.join(lines)


def load_qa():
    try:
        return json.loads(QA.read_text('utf-8'))
    except Exception:
        return []


def save_qa(item):
    qa = [x for x in load_qa() if not (x.get('issue') == item['issue'] and x.get('cid') == item['cid'])]
    qa.insert(0, item)
    QA.write_text(json.dumps(qa[:500], ensure_ascii=False, indent=1), 'utf-8')


def main():
    ev_name = os.environ.get('GITHUB_EVENT_NAME', '')
    ev = json.loads(pathlib.Path(os.environ['GITHUB_EVENT_PATH']).read_text('utf-8')) if os.environ.get('GITHUB_EVENT_PATH') else {}
    history = []
    if ev_name == 'workflow_dispatch':
        q = (os.environ.get('QUESTION') or '').strip()
        mycase = (os.environ.get('MYCASE') or '').lower() == 'true'
        title = ('[내 사건] ' if mycase else '') + (q[:60] + ('…' if len(q) > 60 else ''))
        issue = gh(f'/repos/{REPO}/issues', {'title': title, 'body': q})
        num, url = issue['number'], issue['html_url']
    elif ev_name == 'issues':
        iss = ev['issue']
        num, url = iss['number'], iss['html_url']
        q = (iss.get('title', '') + '\n\n' + (iss.get('body') or '')).strip()
        mycase = '[내 사건]' in q or '내사건' in q.replace(' ', '')
    elif ev_name == 'issue_comment':
        iss = ev['issue']
        num, url = iss['number'], iss['html_url']
        q = (ev['comment'].get('body') or '').strip()
        first = (iss.get('title', '') + '\n\n' + (iss.get('body') or '')).strip()
        mycase = '[내 사건]' in first
        history.append({'role': 'user', 'content': first})
        for c in gh(f'/repos/{REPO}/issues/{num}/comments?per_page=50'):
            if c['id'] == ev['comment']['id']:
                break
            role = 'user' if c['user']['login'] == OWNER else 'assistant'
            history.append({'role': role, 'content': (c.get('body') or '')[:6000]})
    else:
        print('알 수 없는 실행 방식:', ev_name)
        return
    if not q:
        print('질문이 비어 있어요')
        return
    print('질문:', q[:200])
    search_q = '\n'.join([m['content'] for m in history if m['role'] == 'user'][-1:] + [q])
    precs = precedents(keywords(search_q))
    print('찾은 판례:', len(precs))
    try:
        ans = build_answer(q, history, precs, mycase)
    except Exception as e:
        gh(f'/repos/{REPO}/issues/{num}/comments', {'body': f'답변을 만들지 못했어요. 잠시 뒤 이 이슈에 댓글로 다시 질문해 주세요.\n\n`{e}`'})
        raise
    body = ans + footer(precs)
    c = gh(f'/repos/{REPO}/issues/{num}/comments', {'body': body})
    save_qa({'issue': num, 'cid': c.get('id'), 'url': c.get('html_url') or url, 'q': q[:2000], 'a': ans,
             'precs': [{k: p.get(k, '') for k in ('court', 'date', 'no', 'name', 'link')} for p in precs],
             'mycase': mycase, 'model': MODEL,
             'at': datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime('%Y-%m-%d %H:%M')})
    print('답변 완료:', url)


if __name__ == '__main__':
    main()
