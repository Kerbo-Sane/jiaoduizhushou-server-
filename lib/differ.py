"""
differ.py — 细粒度差异检测模块
功能：对匹配的段落对进行句子级/字符级差异检测
依赖：difflib
"""

import difflib
from .text_processor import split_sentences, normalize_for_comparison


def compute_paragraph_diff(left_text: str, right_text: str) -> list[dict]:
    """
    计算两段匹配文本之间的细粒度差异

    算法流程：
    1. 直接对两段文本做字符级 diff
    2. 合并相邻的相同片段，减少碎片
    3. 返回差异列表

    返回值：
    [
        {"type": "equal", "left_text": "...", "right_text": "..."},
        {"type": "change", "left_text": "...", "right_text": "..."},
        {"type": "delete", "left_text": "...", "right_text": ""},
        {"type": "insert", "left_text": "", "right_text": "..."},
    ]
    """
    if not left_text and not right_text:
        return []

    if not left_text:
        return [{"type": "insert", "left_text": "", "right_text": right_text}]

    if not right_text:
        return [{"type": "delete", "left_text": left_text, "right_text": ""}]

    # 检查是否完全相同（归一化比较）
    if normalize_for_comparison(left_text) == normalize_for_comparison(right_text):
        # 文本内容一致（可能只有标点/空白差异）
        return [{"type": "equal", "left_text": left_text, "right_text": right_text}]

    # 使用 SequenceMatcher 做字符级 diff
    diffs = _char_level_diff(left_text, right_text)

    # 合并碎片
    diffs = _merge_fragments(diffs)

    return diffs


def _char_level_diff(left_text: str, right_text: str) -> list[dict]:
    """
    字符级 diff，使用 difflib.SequenceMatcher
    """
    matcher = difflib.SequenceMatcher(None, left_text, right_text, autojunk=False)
    diffs = []

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        left_fragment = left_text[i1:i2]
        right_fragment = right_text[j1:j2]

        if tag == 'equal':
            diffs.append({
                "type": "equal",
                "left_text": left_fragment,
                "right_text": right_fragment
            })
        elif tag == 'replace':
            diffs.append({
                "type": "change",
                "left_text": left_fragment,
                "right_text": right_fragment
            })
        elif tag == 'delete':
            diffs.append({
                "type": "delete",
                "left_text": left_fragment,
                "right_text": ""
            })
        elif tag == 'insert':
            diffs.append({
                "type": "insert",
                "left_text": "",
                "right_text": right_fragment
            })

    return diffs


def _merge_fragments(diffs: list[dict]) -> list[dict]:
    """
    合并碎片化的 diff 结果：
    - 合并相邻的同类型片段
    - 将极短的 equal 片段（<= 2字符）合并到相邻的 change 中
    """
    if not diffs:
        return diffs

    # 第一遍：合并相邻同类型
    merged = [diffs[0].copy()]
    for d in diffs[1:]:
        if d['type'] == merged[-1]['type']:
            merged[-1]['left_text'] += d['left_text']
            merged[-1]['right_text'] += d['right_text']
        else:
            merged.append(d.copy())

    # 第二遍：将极短的 equal 片段合并到相邻的非 equal 片段中
    if len(merged) <= 1:
        return merged

    result = []
    i = 0
    while i < len(merged):
        current = merged[i]

        # 如果是很短的 equal 片段，且前后都是非 equal，合并
        if (current['type'] == 'equal'
                and len(current['left_text'].strip()) <= 1
                and i > 0 and i < len(merged) - 1
                and result
                and result[-1]['type'] != 'equal'):
            # 将短 equal 合并到前一个片段
            result[-1]['left_text'] += current['left_text']
            result[-1]['right_text'] += current['right_text']
            # 并把后一个也合并进来
            if i + 1 < len(merged) and merged[i + 1]['type'] != 'equal':
                next_d = merged[i + 1]
                result[-1]['left_text'] += next_d['left_text']
                result[-1]['right_text'] += next_d['right_text']
                # 统一类型为 change
                result[-1]['type'] = 'change'
                i += 2
                continue
        else:
            result.append(current.copy())

        i += 1

    return result
