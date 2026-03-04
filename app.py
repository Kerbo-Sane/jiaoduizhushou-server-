"""
ArticleDiff — 稿件排版校对对照工具
Flask 主应用
"""

import os
import tempfile
import traceback
from flask import Flask, render_template, request, jsonify

from lib.docx_parser import parse_docx
from lib.wechat_fetcher import fetch_wechat_article, parse_wechat_html, parse_plain_text
from lib.text_processor import clean_text
from lib.aligner import align_paragraphs
from lib.differ import compute_paragraph_diff

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 200 * 1024 * 1024  # 200MB 上传限制

# 上传目录
UPLOAD_DIR = os.path.join(BASE_DIR, 'uploads')
os.makedirs(UPLOAD_DIR, exist_ok=True)


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/compare', methods=['POST'])
def compare():
    """
    核心对比 API

    接收：
    - docx_file: 上传的 .doc/.docx 文件
    - right_input_type: 'url' | 'html' | 'text'  公众号输入方式
    - wechat_url: 微信文章 URL（当 right_input_type == 'url'）
    - wechat_html: 手动粘贴的 HTML（当 right_input_type == 'html'）
    - wechat_text: 手动粘贴的纯文本（当 right_input_type == 'text'）
    - threshold: 相似度阈值（可选，默认 0.6）

    返回：完整的对比结果 JSON
    """
    try:
        # ========== 1. 解析左侧（原稿） ==========
        if 'docx_file' not in request.files:
            return jsonify({"success": False, "error": "请上传原稿文件（.doc/.docx）"}), 400

        file = request.files['docx_file']
        if not file.filename:
            return jsonify({"success": False, "error": "请选择文件"}), 400

        # 检查文件扩展名
        ext = os.path.splitext(file.filename)[1].lower()
        if ext not in ('.doc', '.docx'):
            return jsonify({"success": False, "error": "仅支持 .doc 和 .docx 格式"}), 400

        # 保存临时文件
        tmp_file = tempfile.NamedTemporaryFile(
            delete=False, suffix=ext, dir=UPLOAD_DIR
        )
        file.save(tmp_file.name)
        tmp_file.close()

        try:
            left_paragraphs = parse_docx(tmp_file.name)
        finally:
            # 清理临时文件
            try:
                os.unlink(tmp_file.name)
            except OSError:
                pass

        if not left_paragraphs:
            return jsonify({"success": False, "error": "原稿文件内容为空"}), 400

        left_title = file.filename

        # ========== 2. 解析右侧（公众号版本） ==========
        right_input_type = request.form.get('right_input_type', 'url')
        right_result = None

        if right_input_type == 'url':
            wechat_url = request.form.get('wechat_url', '').strip()
            if not wechat_url:
                return jsonify({"success": False, "error": "请输入微信文章 URL"}), 400
            right_result = fetch_wechat_article(wechat_url)

        elif right_input_type == 'html':
            wechat_html = request.form.get('wechat_html', '').strip()
            if not wechat_html:
                return jsonify({"success": False, "error": "请粘贴 HTML 内容"}), 400
            right_result = parse_wechat_html(wechat_html)

        elif right_input_type == 'text':
            wechat_text = request.form.get('wechat_text', '').strip()
            if not wechat_text:
                return jsonify({"success": False, "error": "请粘贴文章文本"}), 400
            right_result = parse_plain_text(wechat_text)

        else:
            return jsonify({"success": False, "error": "不支持的输入方式"}), 400

        if 'error' in right_result:
            return jsonify({"success": False, "error": right_result['error']}), 400

        right_paragraphs = right_result.get('paragraphs', [])
        right_title = right_result.get('title', '公众号文章')

        if not right_paragraphs:
            return jsonify({"success": False, "error": "公众号文章内容为空"}), 400

        # ========== 3. 文本清洗 ==========
        left_paragraphs = [clean_text(p) for p in left_paragraphs if clean_text(p)]
        right_paragraphs = [clean_text(p) for p in right_paragraphs if clean_text(p)]

        # ========== 4. 段落对齐 ==========
        threshold = float(request.form.get('threshold', 0.6))
        threshold = max(0.1, min(1.0, threshold))  # 限制范围

        alignment_raw = align_paragraphs(left_paragraphs, right_paragraphs, threshold)

        # ========== 5. 细粒度 diff ==========
        alignment = []
        paragraphs_with_diffs = 0

        for item in alignment_raw:
            if item['type'] == 'match':
                left_idx = item['left']
                right_idx = item['right']
                left_text = left_paragraphs[left_idx]
                right_text = right_paragraphs[right_idx]

                diffs = compute_paragraph_diff(left_text, right_text)

                # 判断是否有实质性差异
                has_diff = any(d['type'] != 'equal' for d in diffs)
                if has_diff:
                    paragraphs_with_diffs += 1

                alignment.append({
                    'type': 'match',
                    'left_index': left_idx,
                    'right_index': right_idx,
                    'similarity': round(item['similarity'], 4),
                    'has_diff': has_diff,
                    'diffs': diffs
                })

            elif item['type'] == 'left_only':
                left_idx = item['left']
                alignment.append({
                    'type': 'left_only',
                    'left_index': left_idx,
                    'left_text': left_paragraphs[left_idx]
                })

            elif item['type'] == 'right_only':
                right_idx = item['right']
                alignment.append({
                    'type': 'right_only',
                    'right_index': right_idx,
                    'right_text': right_paragraphs[right_idx]
                })

        # ========== 6. 统计摘要 ==========
        matched = sum(1 for a in alignment if a['type'] == 'match')
        left_only = sum(1 for a in alignment if a['type'] == 'left_only')
        right_only = sum(1 for a in alignment if a['type'] == 'right_only')

        summary = {
            'total_left_paragraphs': len(left_paragraphs),
            'total_right_paragraphs': len(right_paragraphs),
            'matched_paragraphs': matched,
            'left_only_paragraphs': left_only,
            'right_only_paragraphs': right_only,
            'paragraphs_with_differences': paragraphs_with_diffs
        }

        return jsonify({
            'success': True,
            'left_title': left_title,
            'right_title': right_title,
            'left_paragraphs': left_paragraphs,
            'right_paragraphs': right_paragraphs,
            'alignment': alignment,
            'summary': summary
        })

    except Exception as e:
        traceback.print_exc()
        return jsonify({
            "success": False,
            "error": f"处理出错: {str(e)}"
        }), 500


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
