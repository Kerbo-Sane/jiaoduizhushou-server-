# ArticleDiff 部署指南（Windows）

---

## 第一步：下载项目文件

1. 在 Claude 对话中下载 `article-diff-tool.tar.gz` 文件
2. 将文件保存到一个你方便找到的位置，比如 **桌面**

---

## 第二步：解压文件

这个 `.tar.gz` 是一种压缩格式，Windows 自带的解压可能不认识，推荐用 **7-Zip**：

- 如果你电脑已经装了 **7-Zip** 或 **Bandizip** 或 **WinRAR**：
  - 右键点击 `article-diff-tool.tar.gz` → 解压到当前文件夹
  - 你会得到一个 `article-diff-tool` 文件夹

- 如果没有解压工具：
  - 去 https://www.7-zip.org/ 下载安装 7-Zip（免费的）
  - 然后右键解压

解压完成后，你应该能看到这样的文件夹结构：

```
article-diff-tool/
├── app.py                ← 主程序
├── requirements.txt      ← 依赖清单
├── lib/                  ← 后端代码
├── static/               ← 前端样式和脚本
├── templates/            ← 页面模板
└── README.md
```

---

## 第三步：打开命令行，进入项目目录

1. 打开 `article-diff-tool` 文件夹
2. 在文件夹空白处，**按住 Shift 键 + 鼠标右键**，选择 **"在此处打开 PowerShell 窗口"**（或 "在终端中打开"）

> 如果上面的方法不行，也可以这样操作：
> 1. 按键盘 `Win + R`，输入 `cmd`，回车，打开命令提示符
> 2. 输入 `cd 桌面\article-diff-tool` 回车（如果解压在桌面的话）
>    - 如果提示路径不对，输入 `cd %USERPROFILE%\Desktop\article-diff-tool`

---

## 第四步：确认 Python 可用

在命令行窗口中输入：

```
python --version
```

按回车。如果看到类似 `Python 3.10.x` 或 `Python 3.11.x` 的输出，说明 Python 正常。

> ⚠️ 如果提示"不是内部或外部命令"，试试输入 `python3 --version`。
> 如果还是不行，说明 Python 没有加到系统 PATH，需要重新安装 Python 并勾选 "Add to PATH"。

---

## 第五步：安装依赖

在命令行中输入：

```
pip install -r requirements.txt
```

按回车，等待安装完成。你会看到一些下载和安装的信息，最后出现 `Successfully installed ...` 就说明成功了。

> ⚠️ 如果 `pip` 不认识，试试 `python -m pip install -r requirements.txt`

---

## 第六步：启动程序

在命令行中输入：

```
python app.py
```

按回车。你会看到类似这样的输出：

```
 * Serving Flask app 'app'
 * Debug mode: on
 * Running on all addresses (0.0.0.0)
 * Running on http://127.0.0.1:5000
```

**看到这个就说明启动成功了！这个命令行窗口不要关！**

---

## 第七步：打开浏览器使用

打开你的浏览器（Chrome、Edge 都行），在地址栏输入：

```
http://localhost:5000
```

回车，你就能看到 ArticleDiff 的界面了。

---

## 使用方法

1. **左边**：点击上传区域，选择你的原稿 `.docx` 文件
2. **右边**：选择输入方式：
   - **URL 抓取**：直接粘贴微信公众号文章链接
   - **粘贴文本**：手动把公众号文章文字复制进来
   - **粘贴 HTML**：在公众号文章页面按 `Ctrl+U` 查看源代码，全选复制粘贴进来
3. 点击 **"开始对比"**
4. 等几秒，就能看到左右对照的差异结果

---

## 常见问题

### Q: 命令行窗口关了怎么办？
重新打开命令行，`cd` 进入项目目录，再次运行 `python app.py`。

### Q: 端口被占用（报错 Address already in use）？
打开 `app.py`，把最后一行的 `port=5000` 改成 `port=5001`，然后浏览器访问 `http://localhost:5001`。

### Q: 微信 URL 抓取失败？
微信有反爬机制，这种情况下请使用"粘贴文本"或"粘贴 HTML"方式。

### Q: 想支持 .doc 格式（旧版 Word）？
需要额外安装 LibreOffice：去 https://www.libreoffice.org/ 下载安装。安装后 .doc 文件会自动转换。如果只用 .docx 就不需要装。

### Q: 如何停止程序？
在命令行窗口按 `Ctrl + C`。

---

## 每次使用只需要两步

以后每次用，不需要重新安装依赖，只需要：

1. 打开命令行，进入项目目录，运行 `python app.py`
2. 浏览器打开 `http://localhost:5000`
