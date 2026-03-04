"""
aligner.py — 段落对齐模块
功能：智能段落对齐
算法：基于相似度矩阵的动态规划对齐
"""

import difflib
from .text_processor import normalize_for_comparison, clean_text


def paragraph_similarity(para1: str, para2: str) -> float:
    """
    计算两段文字的相似度，返回 0.0 ~ 1.0
    使用归一化文本进行比较
    """
    norm1 = normalize_for_comparison(para1)
    norm2 = normalize_for_comparison(para2)

    if not norm1 and not norm2:
        return 1.0
    if not norm1 or not norm2:
        return 0.0

    return difflib.SequenceMatcher(None, norm1, norm2).ratio()


def align_paragraphs(
    left_paras: list[str],
    right_paras: list[str],
    threshold: float = 0.6
) -> list[dict]:
    """
    使用动态规划对齐两组段落

    优化策略：
    1. 先用长度差异快速过滤明显不匹配的段落对
    2. 使用滑动窗口限制搜索范围
    3. DP 对齐，最大化匹配段落的总相似度

    参数：
    - left_paras: 原稿段落列表
    - right_paras: 公众号段落列表
    - threshold: 相似度阈值，低于此值不认为是同一段落

    返回值：对齐结果列表
    """
    m, n = len(left_paras), len(right_paras)

    if m == 0 and n == 0:
        return []
    if m == 0:
        return [{'type': 'right_only', 'right': j} for j in range(n)]
    if n == 0:
        return [{'type': 'left_only', 'left': i} for i in range(m)]

    # 预计算相似度矩阵（带优化）
    WINDOW = 30  # 滑动窗口大小
    sim_matrix = [[0.0] * n for _ in range(m)]

    for i in range(m):
        # 限制搜索范围
        # 按比例估算对应位置，然后在前后 WINDOW 范围内搜索
        center_j = int(i * n / m) if m > 0 else 0
        j_start = max(0, center_j - WINDOW)
        j_end = min(n, center_j + WINDOW)

        left_norm = normalize_for_comparison(left_paras[i])
        left_len = len(left_norm)

        for j in range(j_start, j_end):
            right_norm = normalize_for_comparison(right_paras[j])
            right_len = len(right_norm)

            # 长度差异快速过滤：如果长度差异超过 80%，跳过
            if left_len > 0 and right_len > 0:
                len_ratio = min(left_len, right_len) / max(left_len, right_len)
                if len_ratio < 0.2:
                    sim_matrix[i][j] = 0.0
                    continue

            sim_matrix[i][j] = difflib.SequenceMatcher(
                None, left_norm, right_norm
            ).ratio()

    # DP 对齐
    dp = [[0.0] * (n + 1) for _ in range(m + 1)]
    trace = [[''] * (n + 1) for _ in range(m + 1)]

    # 初始化边界
    for i in range(1, m + 1):
        trace[i][0] = 'skip_left'
    for j in range(1, n + 1):
        trace[0][j] = 'skip_right'

    for i in range(1, m + 1):
        for j in range(1, n + 1):
            sim = sim_matrix[i - 1][j - 1]

            # 选项1：匹配 left[i-1] 和 right[j-1]
            if sim >= threshold:
                match_score = dp[i - 1][j - 1] + sim
            else:
                match_score = dp[i - 1][j - 1] - 1  # 惩罚低相似度匹配

            # 选项2：跳过 left[i-1]（仅左侧）
            skip_left = dp[i - 1][j]

            # 选项3：跳过 right[j-1]（仅右侧）
            skip_right = dp[i][j - 1]

            best = max(match_score, skip_left, skip_right)
            dp[i][j] = best

            if best == match_score and sim >= threshold:
                trace[i][j] = 'match'
            elif best == skip_left:
                trace[i][j] = 'skip_left'
            else:
                trace[i][j] = 'skip_right'

    # 回溯生成对齐结果
    result = []
    i, j = m, n
    while i > 0 or j > 0:
        if i > 0 and j > 0 and trace[i][j] == 'match':
            result.append({
                'type': 'match',
                'left': i - 1,
                'right': j - 1,
                'similarity': sim_matrix[i - 1][j - 1]
            })
            i -= 1
            j -= 1
        elif i > 0 and (j == 0 or trace[i][j] == 'skip_left'):
            result.append({'type': 'left_only', 'left': i - 1})
            i -= 1
        else:
            result.append({'type': 'right_only', 'right': j - 1})
            j -= 1

    result.reverse()
    return result
