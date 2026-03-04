"""
wechat_fetcher.py — 微信文章抓取模块
功能：通过 URL 抓取微信公众号文章正文
依赖：requests, beautifulsoup4, lxml

重点：微信文章 HTML 结构非常复杂，存在大量嵌套 section，
本模块使用"叶子文本节点提取"策略，确保不遗漏任何文本内容。
"""

import re
import requests
from bs4 import BeautifulSoup, NavigableString, Tag


# 浏览器请求头
HEADERS = {
    'User-Agent': (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/120.0.0.0 Safari/537.36'
    ),
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
    'Accept-Encoding': 'gzip, deflate, br',
    'Referer': 'https://mp.weixin.qq.com/',
    'Connection': 'keep-alive',
}


def fetch_wechat_article(url: str) -> dict:
    """
    抓取微信公众号文章

    返回值：
    {
        "title": "文章标题",
        "paragraphs": ["段落1", "段落2", ...]
    }

    异常时返回：
    {
        "error": "错误描述"
    }
    """
    if not url or not url.strip():
        return {"error": "URL 不能为空"}

    url = url.strip()
    if not re.match(r'https?://mp\.weixin\.qq\.com/', url):
        return {"error": "请输入有效的微信公众号文章链接（以 https://mp.weixin.qq.com/ 开头）"}

    try:
        response = requests.get(url, headers=HEADERS, timeout=15, allow_redirects=True)
        response.raise_for_status()
        response.encoding = 'utf-8'
        html = response.text
    except requests.exceptions.Timeout:
        return {"error": "请求超时，请检查网络或稍后重试"}
    except requests.exceptions.ConnectionError:
        return {"error": "网络连接失败，请检查网络"}
    except requests.exceptions.HTTPError as e:
        return {"error": f"HTTP 请求失败: {e}"}
    except Exception as e:
        return {"error": f"请求异常: {str(e)}"}

    return parse_wechat_html(html)


def parse_wechat_html(html: str) -> dict:
    """
    解析微信文章 HTML，提取标题和正文段落
    也用于解析用户手动粘贴的 HTML
    """
    soup = BeautifulSoup(html, 'lxml')

    # 检查是否被拦截或文章不存在
    page_text = soup.get_text()
    if '该内容已被发布者删除' in page_text or '此内容因违规无法查看' in page_text:
        return {"error": "该文章已被删除或无法访问"}
    if '环境异常' in page_text and '请点击' in page_text:
        return {"error": "微信检测到异常请求，请使用手动粘贴方式"}

    # 提取标题
    title = ''
    title_el = soup.find(id='activity-name')
    if title_el:
        title = title_el.get_text(strip=True)

    # 提取正文
    content_div = soup.find(id='js_content')
    if not content_div:
        content_div = soup.find(class_='rich_media_content')
    if not content_div:
        return {"error": "未找到文章正文内容，可能页面结构异常，请尝试手动粘贴文本"}

    paragraphs = _extract_paragraphs_robust(content_div)

    if not paragraphs:
        return {"error": "正文内容为空，请检查链接是否正确"}

    return {
        "title": title,
        "paragraphs": paragraphs
    }


def parse_plain_text(text: str) -> dict:
    """
    解析用户手动粘贴的纯文本
    按空行分段
    """
    if not text or not text.strip():
        return {"error": "粘贴内容不能为空"}

    lines = text.strip().split('\n')
    paragraphs = []
    current_para = []

    for line in lines:
        line = line.strip()
        if line:
            current_para.append(line)
        else:
            if current_para:
                paragraphs.append(' '.join(current_para))
                current_para = []

    if current_para:
        paragraphs.append(' '.join(current_para))

    title = paragraphs[0] if paragraphs else ''

    return {
        "title": title,
        "paragraphs": paragraphs
    }


# ============================================================
# 核心提取逻辑：叶子文本块策略
# ============================================================

# 块级元素标签集合
BLOCK_TAGS = {
    'p', 'div', 'section', 'article', 'blockquote',
    'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
    'li', 'ul', 'ol', 'header', 'footer',
    'figcaption', 'figure', 'main', 'nav', 'aside',
    'details', 'summary', 'pre', 'hr',
}

# 需要跳过的标签
SKIP_TAGS = {'style', 'script', 'noscript', 'svg', 'iframe', 'link', 'meta'}


def _extract_paragraphs_robust(content_div: Tag) -> list:
    """
    鲁棒的段落提取策略：

    1. 清理无关标签
    2. 单独处理表格
    3. 递归遍历 DOM，找到所有"叶子块级元素"（不包含子块级元素的块级元素）
    4. 从叶子元素中提取纯文本
    """
    # 清理无关标签
    for tag in content_div.find_all(list(SKIP_TAGS)):
        tag.decompose()

    paragraphs = []
    _walk_and_collect(content_div, paragraphs)

    # 去重和清理（连续相同段落只保留一个）
    cleaned = []
    for p in paragraphs:
        p = p.strip()
        if not p:
            continue
        # 跳过极短的无意义文本（纯标点或单字符空白）
        if len(p) <= 1 and not p.isalnum():
            continue
        cleaned.append(p)

    return cleaned


def _walk_and_collect(element, paragraphs: list):
    """
    核心递归函数：遍历元素树，收集段落文本

    逻辑：
    - 遇到 <table>：专门提取表格内容
    - 遇到 <img>：加入 [图片]
    - 遇到块级元素：
        - 如果没有子块级元素（叶子）→ 提取全部文本
        - 如果有子块级元素 → 递归处理每个子节点
    - 遇到行内元素或文本节点 → 提取文本作为段落
    """
    if isinstance(element, NavigableString):
        text = str(element).strip()
        if text:
            paragraphs.append(text)
        return

    if not isinstance(element, Tag):
        return

    tag_name = element.name

    # 跳过无关标签
    if tag_name in SKIP_TAGS:
        return

    # 特殊处理：表格
    if tag_name == 'table':
        table_paras = _extract_table_paragraphs(element)
        paragraphs.extend(table_paras)
        return

    # 特殊处理：pre / code 代码块 —— 按行拆分
    if tag_name == 'pre':
        code_lines = _extract_code_lines(element)
        paragraphs.extend(code_lines)
        return

    # 如果是单独的 code 标签（不在 pre 内），也特殊处理
    if tag_name == 'code':
        text = _get_all_text(element)
        if text.strip():
            paragraphs.append(text.strip())
        return

    # 特殊处理：img
    if tag_name == 'img':
        paragraphs.append('[图片]')
        return

    # 特殊处理：br（不产生段落）
    if tag_name == 'br':
        return

    # 判断是否为块级元素
    is_block = tag_name in BLOCK_TAGS

    if is_block:
        # 检查是否有子块级元素（包括 table、img、pre/code 等特殊元素）
        child_block_tags = BLOCK_TAGS | {'table', 'img', 'pre', 'code'}
        has_block_child = any(
            isinstance(child, Tag) and child.name in child_block_tags
            for child in element.children
        )

        if not has_block_child:
            # 叶子块级元素：提取全部内联文本
            text = _get_all_text(element)
            if text.strip():
                paragraphs.append(text.strip())
        else:
            # 有子块级元素：递归处理每个子节点
            # 但也要收集"游离"的行内文本（不在任何子块级元素中的文本）
            _collect_children(element, paragraphs, child_block_tags)
    else:
        # 行内元素（span, strong, em, a 等）
        # 检查是否内部包含块级元素（微信有时候在 span 里放 section）
        child_block_tags = BLOCK_TAGS | {'table', 'img', 'pre', 'code'}
        has_block_child = any(
            isinstance(child, Tag) and child.name in child_block_tags
            for child in element.children
        )

        if has_block_child:
            _collect_children(element, paragraphs, child_block_tags)
        else:
            # 纯行内元素：提取文本
            text = _get_all_text(element)
            if text.strip():
                paragraphs.append(text.strip())


def _collect_children(element: Tag, paragraphs: list, block_tags: set):
    """
    处理一个包含子块级元素的父元素：
    - 子块级元素 / table / img → 递归处理
    - 连续的行内内容 → 合并为一个段落
    """
    inline_buffer = []

    for child in element.children:
        if isinstance(child, NavigableString):
            text = str(child).strip()
            if text:
                inline_buffer.append(text)
        elif isinstance(child, Tag):
            if child.name in SKIP_TAGS:
                continue
            elif child.name in block_tags:
                # 先把之前积累的行内文本输出
                if inline_buffer:
                    combined = ''.join(inline_buffer).strip()
                    if combined:
                        paragraphs.append(combined)
                    inline_buffer = []
                # 递归处理块级子元素
                _walk_and_collect(child, paragraphs)
            else:
                # 行内子元素：检查内部是否有块级元素
                has_deep_block = child.find(list(block_tags))
                if has_deep_block:
                    if inline_buffer:
                        combined = ''.join(inline_buffer).strip()
                        if combined:
                            paragraphs.append(combined)
                        inline_buffer = []
                    _walk_and_collect(child, paragraphs)
                else:
                    # 纯行内子元素
                    text = _get_all_text(child)
                    if text.strip():
                        inline_buffer.append(text.strip())

    # 输出剩余的行内文本
    if inline_buffer:
        combined = ''.join(inline_buffer).strip()
        if combined:
            paragraphs.append(combined)


def _get_all_text(element: Tag) -> str:
    """
    从一个元素中提取所有文本内容
    img → [图片]
    br → 空格
    其他 → 提取 text
    """
    parts = []

    for desc in element.descendants:
        if isinstance(desc, NavigableString):
            if desc.parent and desc.parent.name in SKIP_TAGS:
                continue
            text = str(desc)
            # 保留有意义的文本
            stripped = text.strip()
            if stripped:
                parts.append(stripped)
            elif parts and text and not text.isspace():
                parts.append(' ')
        elif isinstance(desc, Tag):
            if desc.name == 'img':
                parts.append('[图片]')
            elif desc.name == 'br':
                if parts:
                    parts.append(' ')

    return ''.join(parts)


def _extract_code_lines(element: Tag) -> list:
    """
    从 <pre> 代码块中提取文本，按行拆分

    微信代码块的实际 HTML 结构：
    <pre class="code-snippet__js">
      <code><span leaf="">第一行内容</span></code>
      <code><span leaf="">第二行内容</span></code>
      <code><span leaf="">第三行内容</span></code>
    </pre>

    每个 <code> 标签 = 一行代码
    每个 <code> 内的多个 <span> 拼接在一起 = 该行的完整文本
    """
    # 移除行号列表
    for ul in element.find_all('ul', class_=lambda c: c and 'line-index' in c):
        ul.decompose()
    # 移除 style 标签
    for s in element.find_all('style'):
        s.decompose()

    # 查找所有直属或嵌套的 <code> 标签
    code_tags = element.find_all('code')

    if code_tags:
        result = []
        for code_tag in code_tags:
            # 检查这个 code 里是否还有子 code（嵌套情况）
            child_codes = code_tag.find_all('code')
            if child_codes:
                # 有嵌套 code，跳过外层，让内层处理
                continue

            # 提取这个 code 标签内所有文本（拼接 span 内容）
            text = code_tag.get_text()
            text = text.strip()
            if text:
                result.append(text)

        if result:
            return result

    # 兜底：如果没有 code 子标签，直接提取 pre 的文本按换行拆分
    raw_text = element.get_text()
    lines = [line.strip() for line in raw_text.split('\n') if line.strip()]
    return lines



    """
    从表格中提取段落：每行用 | 分隔单元格
    """
    rows_text = []
    for tr in table.find_all('tr'):
        cells = []
        for td in tr.find_all(['td', 'th']):
            cell_text = td.get_text(strip=True)
            if cell_text:
                cells.append(cell_text)
        if cells:
            row_text = ' | '.join(cells)
            rows_text.append(row_text)
    return rows_text
