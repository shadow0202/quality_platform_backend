"""str在转json前预处理"""


def format_str_to_json(s: str):
    if not s.strip().endswith('\\\\",'):
        s = s.replace('\\\\"', '\\"')
    if s.strip().endswith('\\\\"\\\\",'):
        s = s.replace('\\\\"\\\\",', '\\"\\\\",')
    s = s.replace('\\\\""', '\\""')
    return s
