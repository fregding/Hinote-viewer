# Hinote 笔记工具（网页预览 + 矢量 PDF）

一个工程，两种用法，全程离线：

- **直接预览** `.hinote`：纯前端网页查看器，笔迹、底页、图片、打字文本按平板上的效果渲染，不需要转 PDF；带缩略图、文字查找和笔记大纲跳转。
- **导出矢量 PDF**：可选，把笔迹写成真正的矢量路径，可无限缩放；内置的 Python 转换器（原 hinote2pdf）。

## 快速开始

**预览笔记**

1. 双击 `preview.bat`（需要 Python 3），浏览器会打开查看器；
2. 把 `.hinote` 拖进页面，或直接把 `.hinote` 拖到 `preview.bat` 上。

也可以直接打开 `index.html` 再拖入文件，但 `file://` 下浏览器禁止读取本地路径，所以「双击文件即打开」这条要走 `preview.bat`。

**导出 PDF**（可选）

1. 首次使用执行一次：`pip install -r pdf/requirements.txt`；
2. 把 `.hinote` 或整个文件夹拖到 `export-pdf.bat` 上，生成 PDF 就在原文件旁边；
3. 双击 `export-pdf.bat`（不带文件）则弹出文件选择和选项窗口。

> 批处理文件名保持纯英文，是因为 cmd 在中文文件名 + 代码页切换时容易解析失败。

命令行等价：

```bash
set PYTHONPATH=pdf
python -m hinote2pdf "我的笔记.hinote" --quality hq
```

`pdf/README.md` 有完整参数说明。

## 目录结构

```
index.html / hinoter.js / vendor/   网页查看器（离线，无外部依赖）
serve.py / preview.bat               本地预览入口（解决 file:// 读取限制）
export-pdf.bat                       拖放式 PDF 转换入口
pdf/                                 Python 矢量 PDF 转换器
  hinote2pdf/                         .hinote 解析 + PDF 生成
  overlay.py                          可选：把打字文本/插入图片叠加回 PDF
  examples/sample.hinote              示例笔记
```

## 说明

- 预览器的文本排版（字号、左内缩、垂直居中、按框宽折行）已按平板端预览图逐像素校准，
  与设备上的显示基本重合。
- 大纲读自笔记文件里的 `outLineAttachment`（标题 + 层级 + 所在页），按工具栏的「大纲」按钮展开，
  父级条目前面的箭头可折叠/展开下级，点条目跳到对应页；没有大纲的笔记不显示该按钮。
- 笔迹透明度取文件里记录的每印章 alpha：荧光笔是淡黄色透明带，不再是实心色块；
  马克笔/荧光笔按固定笔宽绘制，不受压感噪声影响。
- PDF 转换器不处理打字文本和插入图片，需要时用 `pdf/overlay.py` 叠加。
- 两个部分都是 MIT 许可，许可文件见根目录 `LICENSE` 与 `pdf/LICENSE`。
