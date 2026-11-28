import re
BOT_ID=199175422
BOT='chatgpt-codex-connector[bot]'
def verify(comment, request, repo, pr, head):
    prefix=f'https://github.com/{repo}/pull/{pr}#issuecomment-'
    if comment.get('user',{}).get('id') != BOT_ID or comment.get('user',{}).get('login') != BOT:
        raise ValueError('identity')
    if not re.fullmatch('[0-9a-f]{40}',head): raise ValueError('head')
    for c in (comment,request):
        if type(c.get('id')) is not int or c.get('url') != prefix+str(c['id']): raise ValueError('scope')
    if comment.get('in_reply_to_id') != request['id'] or comment['id'] <= request['id']: raise ValueError('unlinked')
    body=comment.get('body','')
    if head not in body: raise ValueError('head mismatch')
    tasks=set(re.findall(r'https://chatgpt\.com/s/(cd_[a-f0-9]+)',body))
    if len(tasks)!=1: raise ValueError('ambiguous task')
    return {'task_id':tasks.pop(),'comment_id':comment['id'],'request_id':request['id']}
