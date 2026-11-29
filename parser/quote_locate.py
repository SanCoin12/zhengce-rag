# parser/quote_locate.py
def strip_ws(s):
    return "".join(s.split())

def locate(quote, hits):
    q = strip_ws(quote)
    if len(q) < 8:
        return None
    for h in hits:
        if q in strip_ws(h["text"]):
            return h
    return None

if __name__ == "__main__":
    hits = [
        {"clause": "第三条", "text": "第三条 主管部门负责本办法的组织实施与监督检查。"},
        {"clause": "第四条", "text": "第四条 申请单位应当是在本省注册的独立法人机构。"},
    ]
    print("命中:", locate("申请单位应当是在本省注册的独立法人机构", hits)["clause"])
    print("找不到:", locate("这句话不在任何块里", hits))
    print("太短:", locate("很短的话", hits))