"""
docx_parser.py — 文档解析模块
功能：解析 .doc / .docx 文件，提取段落文本
依赖：python-docx, subprocess (用于 .doc 转换)
"""

import os
import subprocess
import tempfile
from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT


def parse_docx(file_path: str) -> list[str]:
    """
    解析 .doc/.docx 文件，返回段落文本列表

    处理逻辑：
    1. 如果是 .doc 格式，先用 LibreOffice 转换为 .docx
    2. 使用 python-docx 打开文件
    3. 遍历所有段落和表格，按文档顺序提取文本
    4. 跳过空段落
    5. 图片段落替换为 [图片] 占位符
    6. 表格内容提取为文本
    """
    ext = os.path.splitext(file_path)[1].lower()

    if ext == '.doc':
        file_path = _convert_doc_to_docx(file_path)

    doc = Document(file_path)
    paragraphs = []

    # 按文档 XML 顺序遍历 body 中的所有元素（段落和表格交替出现）
    for element in doc.element.body:
        tag = element.tag.split('}')[-1] if '}' in element.tag else element.tag

        if tag == 'p':
            # 段落元素
            para_text = _extract_paragraph_text(element, doc)
            if para_text.strip():
                paragraphs.append(para_text.strip())

        elif tag == 'tbl':
            # 表格元素
            table_texts = _extract_table_text(element)
            paragraphs.extend(table_texts)

    return paragraphs


def _convert_doc_to_docx(doc_path: str) -> str:
    """使用 LibreOffice 将 .doc 转换为 .docx"""
    tmp_dir = tempfile.mkdtemp()
    try:
        result = subprocess.run(
            [
                'libreoffice', '--headless', '--convert-to', 'docx',
                '--outdir', tmp_dir, doc_path
            ],
            capture_output=True, text=True, timeout=60
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"LibreOffice 转换失败: {result.stderr}\n"
                "请确保已安装 LibreOffice（sudo apt install libreoffice）"
            )

        basename = os.path.splitext(os.path.basename(doc_path))[0]
        docx_path = os.path.join(tmp_dir, f"{basename}.docx")

        if not os.path.exists(docx_path):
            raise RuntimeError("LibreOffice 转换完成但未找到输出文件")

        return docx_path
    except subprocess.TimeoutExpired:
        raise RuntimeError("LibreOffice 转换超时（60秒）")


def _paragraph_has_image(element) -> bool:
    """检查段落元素中是否包含图片"""
    from lxml import etree
    nsmap = {
        'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
        'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
        'wp': 'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing',
        'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main',
    }
    # 检查 drawing 和 pict 元素
    drawings = element.findall('.//w:drawing', nsmap)
    picts = element.findall('.//w:pict', nsmap)
    return len(drawings) > 0 or len(picts) > 0


def _extract_paragraph_text(element, doc) -> str:
    """从段落 XML 元素中提取文本"""
    from lxml import etree
    nsmap = {
        'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main',
    }

    # 检查是否包含图片
    has_image = _paragraph_has_image(element)

    # 提取所有 run 中的文本
    texts = []
    for r in element.findall('.//w:r', nsmap):
        for t in r.findall('w:t', nsmap):
            if t.text:
                texts.append(t.text)

    text = ''.join(texts).strip()

    if has_image and not text:
        return '[图片]'
    elif has_image and text:
        return f'{text} [图片]'
    else:
        return text


def _extract_table_text(tbl_element) -> list[str]:
    """从表格 XML 元素中提取文本，每行作为一个段落"""
    from lxml import etree
    nsmap = {
        'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main',
    }

    rows_text = []
    for tr in tbl_element.findall('.//w:tr', nsmap):
        cells = []
        for tc in tr.findall('.//w:tc', nsmap):
            cell_texts = []
            for p in tc.findall('.//w:p', nsmap):
                for r in p.findall('.//w:r', nsmap):
                    for t in r.findall('w:t', nsmap):
                        if t.text:
                            cell_texts.append(t.text)
            cells.append(''.join(cell_texts).strip())

        row_text = ' | '.join(c for c in cells if c)
        if row_text.strip():
            rows_text.append(row_text.strip())

    return rows_text
