/**
 * ArticleDiff — 前端交互逻辑
 */
(function () {
    'use strict';

    // ===== DOM Elements =====
    const $ = (sel) => document.querySelector(sel);
    const $$ = (sel) => document.querySelectorAll(sel);

    const docxFileInput = $('#docxFile');
    const fileDropZone = $('#fileDropZone');
    const filePlaceholder = $('#filePlaceholder');
    const fileSelected = $('#fileSelected');
    const fileName = $('#fileName');
    const fileRemove = $('#fileRemove');

    // ===== Input mode: URL only =====
    let activeTab = 'url';

    const btnCompare = $('#btnCompare');

    const errorBanner = $('#errorBanner');
    const errorText = $('#errorText');
    const errorClose = $('#errorClose');

    const summarySection = $('#summarySection');
    const diffSection = $('#diffSection');
    const diffLeft = $('#diffLeft');
    const diffRight = $('#diffRight');

    // ===== State =====
    let currentFile = null;
    let diffData = null;          // API 返回的完整数据
    let diffPositions = [];        // 所有差异位置（行索引）
    let currentDiffIndex = -1;     // 当前导航位置
    let ignoredSet = new Set();    // 已忽略的差异行号

    // ===== File Upload =====
    fileDropZone.addEventListener('click', () => docxFileInput.click());

    fileDropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        fileDropZone.classList.add('dragover');
    });
    fileDropZone.addEventListener('dragleave', () => {
        fileDropZone.classList.remove('dragover');
    });
    fileDropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        fileDropZone.classList.remove('dragover');
        const files = e.dataTransfer.files;
        if (files.length > 0) handleFileSelect(files[0]);
    });

    docxFileInput.addEventListener('change', () => {
        if (docxFileInput.files.length > 0) {
            handleFileSelect(docxFileInput.files[0]);
        }
    });

    fileRemove.addEventListener('click', (e) => {
        e.stopPropagation();
        currentFile = null;
        docxFileInput.value = '';
        filePlaceholder.style.display = '';
        fileSelected.style.display = 'none';
    });

    function handleFileSelect(file) {
        const ext = file.name.split('.').pop().toLowerCase();
        if (!['doc', 'docx'].includes(ext)) {
            showError('请选择 .doc 或 .docx 文件');
            return;
        }
        currentFile = file;
        fileName.textContent = file.name;
        filePlaceholder.style.display = 'none';
        fileSelected.style.display = 'flex';
    }

    // ===== Threshold (fixed at 0.6) =====

    // ===== Error =====
    function showError(msg) {
        errorText.textContent = msg;
        errorBanner.style.display = 'flex';
    }
    function hideError() { errorBanner.style.display = 'none'; }
    errorClose.addEventListener('click', hideError);

    // ===== Compare =====
    btnCompare.addEventListener('click', doCompare);

    async function doCompare() {
        hideError();

        // Validate
        if (!currentFile) {
            showError('请先上传原稿文件');
            return;
        }

        // Build FormData
        const fd = new FormData();
        fd.append('docx_file', currentFile);
        fd.append('threshold', '0.6');
        fd.append('right_input_type', 'url');

        const url = $('#wechatUrl').value.trim();
        if (!url) { showError('请输入微信文章 URL'); return; }
        fd.append('wechat_url', url);

        // UI: loading state
        btnCompare.disabled = true;
        btnCompare.querySelector('.btn-text').style.display = 'none';
        btnCompare.querySelector('.btn-loading').style.display = '';

        try {
            const resp = await fetch('/api/compare', {
                method: 'POST',
                body: fd
            });
            const data = await resp.json();

            if (!data.success) {
                showError(data.error || '对比失败');
                return;
            }

            diffData = data;
            renderResults(data);

        } catch (err) {
            showError('请求失败：' + err.message);
        } finally {
            btnCompare.disabled = false;
            btnCompare.querySelector('.btn-text').style.display = '';
            btnCompare.querySelector('.btn-loading').style.display = 'none';
        }
    }

    // ===== Render Results =====
    function renderResults(data) {
        // Summary
        const s = data.summary;
        $('#statMatched').textContent = s.matched_paragraphs;
        $('#statLeftOnly').textContent = s.left_only_paragraphs;
        $('#statRightOnly').textContent = s.right_only_paragraphs;
        $('#statDiffs').textContent = s.paragraphs_with_differences;

        // Titles
        $('#leftTitle').textContent = data.left_title || '原稿';
        $('#rightTitle').textContent = data.right_title || '公众号版本';

        // Reset state
        diffPositions = [];
        currentDiffIndex = -1;
        ignoredSet.clear();

        // Render diff rows
        diffLeft.innerHTML = '';
        diffRight.innerHTML = '';

        let rowIndex = 0;

        data.alignment.forEach((item, alignIdx) => {
            const idx = rowIndex;

            if (item.type === 'match') {
                const leftRow = createMatchRow(item, 'left', idx);
                const rightRow = createMatchRow(item, 'right', idx);
                diffLeft.appendChild(leftRow);
                diffRight.appendChild(rightRow);

                if (item.has_diff) {
                    diffPositions.push(idx);
                }
            } else if (item.type === 'left_only') {
                const leftRow = createOnlyRow(item.left_text, 'only-left', idx);
                const rightRow = createPlaceholderRow(item.left_text, idx);
                diffLeft.appendChild(leftRow);
                diffRight.appendChild(rightRow);

                diffPositions.push(idx);
            } else if (item.type === 'right_only') {
                const leftRow = createPlaceholderRow(item.right_text, idx);
                const rightRow = createOnlyRow(item.right_text, 'only-right', idx);
                diffLeft.appendChild(leftRow);
                diffRight.appendChild(rightRow);

                diffPositions.push(idx);
            }

            rowIndex++;
        });

        // Sync heights for visual alignment
        syncRowHeights();

        // Update nav
        updateNav();

        // Show sections
        summarySection.style.display = '';
        diffSection.style.display = '';

        // Setup sync scroll
        setupSyncScroll();

        // Scroll to view
        summarySection.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }

    function createMatchRow(item, side, idx) {
        const row = document.createElement('div');
        row.className = 'diff-row match';
        row.dataset.rowIdx = idx;

        if (item.has_diff) {
            row.classList.add('has-diff');
            // Ignore button
            const ignBtn = document.createElement('button');
            ignBtn.className = 'ignore-btn';
            ignBtn.textContent = '忽略';
            ignBtn.addEventListener('click', () => toggleIgnore(idx));
            row.appendChild(ignBtn);
        }

        // Render diff fragments
        item.diffs.forEach(d => {
            if (d.type === 'equal') {
                const text = side === 'left' ? d.left_text : d.right_text;
                row.appendChild(document.createTextNode(text));
            } else if (d.type === 'change') {
                const span = document.createElement('span');
                span.className = 'diff-change';
                span.textContent = side === 'left' ? d.left_text : d.right_text;
                row.appendChild(span);
            } else if (d.type === 'delete') {
                if (side === 'left') {
                    const span = document.createElement('span');
                    span.className = 'diff-delete';
                    span.textContent = d.left_text;
                    row.appendChild(span);
                }
                // right side: nothing to show for delete
            } else if (d.type === 'insert') {
                if (side === 'right') {
                    const span = document.createElement('span');
                    span.className = 'diff-insert';
                    span.textContent = d.right_text;
                    row.appendChild(span);
                }
                // left side: nothing to show for insert
            }
        });

        return row;
    }

    function createOnlyRow(text, className, idx) {
        const row = document.createElement('div');
        row.className = `diff-row ${className}`;
        row.dataset.rowIdx = idx;
        row.textContent = text;

        const ignBtn = document.createElement('button');
        ignBtn.className = 'ignore-btn';
        ignBtn.textContent = '忽略';
        ignBtn.addEventListener('click', () => toggleIgnore(idx));
        row.insertBefore(ignBtn, row.firstChild);

        return row;
    }

    function createPlaceholderRow(referenceText, idx) {
        const row = document.createElement('div');
        row.className = 'diff-row placeholder';
        row.dataset.rowIdx = idx;
        // Use non-breaking space to maintain height
        row.innerHTML = '&nbsp;';
        return row;
    }

    // ===== Sync Row Heights =====
    function syncRowHeights() {
        const leftRows = diffLeft.querySelectorAll('.diff-row');
        const rightRows = diffRight.querySelectorAll('.diff-row');

        for (let i = 0; i < Math.min(leftRows.length, rightRows.length); i++) {
            // Reset heights first
            leftRows[i].style.minHeight = '';
            rightRows[i].style.minHeight = '';

            // Get natural heights
            const lh = leftRows[i].offsetHeight;
            const rh = rightRows[i].offsetHeight;
            const maxH = Math.max(lh, rh);

            leftRows[i].style.minHeight = maxH + 'px';
            rightRows[i].style.minHeight = maxH + 'px';
        }
    }

    // ===== Sync Scroll =====
    let scrolling = false;
    function setupSyncScroll() {
        diffLeft.removeEventListener('scroll', onLeftScroll);
        diffRight.removeEventListener('scroll', onRightScroll);
        diffLeft.addEventListener('scroll', onLeftScroll);
        diffRight.addEventListener('scroll', onRightScroll);
    }
    function onLeftScroll() {
        if (scrolling) return;
        scrolling = true;
        diffRight.scrollTop = diffLeft.scrollTop;
        requestAnimationFrame(() => { scrolling = false; });
    }
    function onRightScroll() {
        if (scrolling) return;
        scrolling = true;
        diffLeft.scrollTop = diffRight.scrollTop;
        requestAnimationFrame(() => { scrolling = false; });
    }

    // ===== Diff Navigation (disabled) =====

    function navigateDiff(direction) {
        if (diffPositions.length === 0) return;

        // Find next non-ignored diff
        let attempts = 0;
        let nextIdx = currentDiffIndex;
        do {
            nextIdx += direction;
            if (nextIdx < 0) nextIdx = diffPositions.length - 1;
            if (nextIdx >= diffPositions.length) nextIdx = 0;
            attempts++;
        } while (ignoredSet.has(diffPositions[nextIdx]) && attempts < diffPositions.length);

        if (attempts >= diffPositions.length) return; // all ignored

        currentDiffIndex = nextIdx;
        highlightAndScrollToDiff(diffPositions[currentDiffIndex]);
        updateNav();
    }

    function highlightAndScrollToDiff(rowIdx) {
        // Remove previous highlight
        $$('.diff-row.nav-active').forEach(el => el.classList.remove('nav-active'));

        // Highlight current
        const rows = $$(`[data-row-idx="${rowIdx}"]`);
        rows.forEach(el => el.classList.add('nav-active'));

        // Scroll into view (scroll the page)
        if (rows.length > 0) {
            rows[0].scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
    }

    function updateNav() {
        // Navigation removed - no-op
    }

    // ===== Diff Tags =====
    function addDiffTag(container, rowIdx, type, label) {
        const tag = document.createElement('span');
        tag.className = `diff-tag type-${type}`;
        tag.textContent = label;
        tag.dataset.rowIdx = rowIdx;
        tag.addEventListener('click', () => {
            const posIdx = diffPositions.indexOf(rowIdx);
            if (posIdx >= 0) {
                currentDiffIndex = posIdx;
                highlightAndScrollToDiff(rowIdx);
                updateNav();
            }
        });
        container.appendChild(tag);
    }

    // ===== Ignore Toggle =====
    function toggleIgnore(rowIdx) {
        const rows = $$(`[data-row-idx="${rowIdx}"]`);
        const tags = $$(`.diff-tag[data-row-idx="${rowIdx}"]`);

        if (ignoredSet.has(rowIdx)) {
            ignoredSet.delete(rowIdx);
            rows.forEach(el => el.classList.remove('ignored'));
            tags.forEach(el => el.classList.remove('ignored'));
        } else {
            ignoredSet.add(rowIdx);
            rows.forEach(el => el.classList.add('ignored'));
            tags.forEach(el => el.classList.add('ignored'));
        }

        // Update ignore button text
        rows.forEach(el => {
            const btn = el.querySelector('.ignore-btn');
            if (btn) btn.textContent = ignoredSet.has(rowIdx) ? '恢复' : '忽略';
        });

        updateNav();
    }

    // ===== Helpers =====
    function truncateText(text, maxLen) {
        if (!text) return '';
        return text.length > maxLen ? text.substring(0, maxLen) + '...' : text;
    }

    function getFirstDiffText(item) {
        for (const d of item.diffs) {
            if (d.type !== 'equal') {
                return d.left_text || d.right_text || '';
            }
        }
        return '';
    }

    // Resize observer to re-sync heights
    if (window.ResizeObserver) {
        const ro = new ResizeObserver(() => {
            if (diffData) syncRowHeights();
        });
        ro.observe(document.body);
    }

})();
