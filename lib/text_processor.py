"""
text_processor.py — 文本预处理模块
功能：文本清洗、分句、归一化
"""

import re
import unicodedata


def clean_text(text: str) -> str:
    """
    清洗文本：
    - 去除零宽字符 (\u200b, \u200c, \u200d, \ufeff 等)
    - 合并连续空白为单个空格
    - 去除首尾空白
    """
    if not text:
        return ''

    # 去除零宽字符和不可见字符
    zero_width = re.compile(r'[\u200b\u200c\u200d\u200e\u200f\u2028\u2029\ufeff\u00ad\u034f\u061c\u180e\ufff9\ufffa\ufffb]')
    text = zero_width.sub('', text)

    # 去除其他控制字符（保留换行和制表）
    text = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]').sub('', text)

    # 合并连续空白为单个空格（保留换行）
    text = re.sub(r'[^\S\n]+', ' ', text)

    # 合并连续换行为单个换行
    text = re.sub(r'\n{2,}', '\n', text)

    return text.strip()


def split_sentences(text: str) -> list[str]:
    """
    中文分句：
    - 按 。！？；…… 分句
    - 保留分隔符在前一句末尾
    - 处理引号内的情况
    - 处理省略号不分句
    """
    if not text:
        return []

    text = text.strip()
    if not text:
        return []

    sentences = []
    # 中文句子终结符
    # 使用正则分割，保留分隔符
    # 匹配：句号、问号、感叹号、分号（中英文），以及省略号后跟非省略号
    pattern = re.compile(
        r'([。！？；!?;]'  # 基本终结符
        r'(?:[""」』）\)]*)'  # 后面可能跟的引号/括号
        r')'
    )

    parts = pattern.split(text)

    # 重新组合：每个句子 = 内容 + 终结符
    current = ''
    for i, part in enumerate(parts):
        current += part
        # 奇数位置是分隔符（包含引号），说明一句结束
        if i % 2 == 1:
            if current.strip():
                sentences.append(current.strip())
            current = ''

    # 最后剩余的部分
    if current.strip():
        sentences.append(current.strip())

    return sentences


def normalize_for_comparison(text: str) -> str:
    """
    归一化文本（仅用于相似度计算，不影响显示）：
    - 去除所有空白字符
    - 去除所有标点符号（中英文）
    - 统一全角半角数字和字母
    """
    if not text:
        return ''

    # 去除所有空白
    text = re.sub(r'\s+', '', text)

    # 去除中英文标点
    # Unicode 标点类别：P（Punctuation）
    result = []
    for char in text:
        cat = unicodedata.category(char)
        if cat.startswith('P'):  # 标点符号类别
            continue
        if cat.startswith('Z'):  # 分隔符类别
            continue
        if cat.startswith('S'):  # 符号类别（如 ©, ™ 等）
            continue
        result.append(char)

    text = ''.join(result)

    # 全角字母数字转半角
    normalized = []
    for char in text:
        code = ord(char)
        # 全角字母和数字 (０-９, Ａ-Ｚ, ａ-ｚ)
        if 0xFF01 <= code <= 0xFF5E:
            normalized.append(chr(code - 0xFEE0))
        else:
            normalized.append(char)

    return ''.join(normalized).lower()
