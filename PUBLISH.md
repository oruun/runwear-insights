# 部署到 GitHub Pages — v0.3 (单页整合版)

v0.3 把 v0.2 的"三个独立类别页面"折叠成**一个整合 dashboard**，头版直接给"跑者最需要什么 Top 6"。一个 URL 走天下。

---

## 一、先解决 v0.2 的 404

如果你之前部署过 v0.2，那些 `/singlet/`、`/tee/`、`/tights/` 子目录在 v0.3 里**作废**——所有内容都在根 `/index.html`。404 是因为浏览器还在请求老的子路径。

最干净的办法：

1. 进你的 GitHub 仓库 → **Settings → 拉到底 Danger Zone → Delete this repository**（输入仓库名确认）
2. 重新建同名仓库
3. 解压本次的 `runwear-insights-v0.3.zip` → **进入 `runwear-insights/` 文件夹** → 全选里面的内容 Ctrl+A → 拖到 GitHub upload 页面 → Commit
4. Settings → Pages → main / (root) → Save → 等 1–2 分钟

⚠️ **不要把外层 `runwear-insights/` 文件夹整个拖进去**——那样又会嵌套 404。

---

## 二、增量更新（如果不想删仓库）

如果想保留 commit 历史：

1. 进仓库主页 → Add file → Upload files
2. 解压 zip → 进 `runwear-insights/` → 全选所有文件拖进去 → Commit
3. 老的 `singlet/`、`tee/`、`tights/` 子目录会留着但**不会再被链接**——dashboard 现在只有根 `index.html`。如果想删，每个子目录里逐文件点铅笔图标 → 删除。
4. 等 1 分钟刷新 Pages

---

## 三、最终 URL

只有一个：

```
https://<你的用户名>.github.io/runwear-insights/
```

打开就直接看到 Top Needs 头版。要分享给同事，就发这一个链接。

URL 参数（可选）：
- `?cat=singlet` / `?cat=tee` / `?cat=tights` — 待支持，目前用页面顶部下拉切换
- 用户在页面内做的过滤（品牌/类别/平台）不影响 URL，纯本地状态

---

## 四、用真实数据替换 mock

dashboard 默认显示 `build_pages.py` 生成的合成数据。要换真数据：

1. 本地：
   ```bash
   pip install -r requirements.txt
   cp .env.example .env       # 填 REDDIT_CLIENT_ID / YOUTUBE_API_KEY
   python -m src.main         # 跑全流程
   ```
   会生成 **一个文件**：根目录的 `data.json`。

2. 上传：在 GitHub 仓库 → Add file → Upload files → 拖 `data.json` → Commit

3. 几秒后刷新 dashboard，Top Needs 头版会变成真实数据排序的"跑者最需要什么"。

---

## 五、自动化每日刷新（进阶）

`.github/workflows/refresh.yml`：

```yaml
name: Refresh dashboard data
on:
  schedule:
    - cron: '0 7 * * *'   # 每天 UTC 7am
  workflow_dispatch:
jobs:
  refresh:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: '3.11' }
      - run: pip install -r requirements.txt
      - run: python -m src.main
        env:
          REDDIT_CLIENT_ID: ${{ secrets.REDDIT_CLIENT_ID }}
          REDDIT_CLIENT_SECRET: ${{ secrets.REDDIT_CLIENT_SECRET }}
          YOUTUBE_API_KEY: ${{ secrets.YOUTUBE_API_KEY }}
      - run: |
          git config user.name github-actions
          git config user.email actions@github.com
          git add data.json
          git commit -m "Refresh dashboard data" || echo "no changes"
          git push
```

把 `REDDIT_CLIENT_ID` 等加到 Settings → Secrets → Actions。

---

## 六、常见坑

**Q: 头版 Top Needs 看不到，只显示 "Loading…"**
A: 浏览器 Console 看错误。常见原因：
- `data.json` 没上传 → fallback 数据嵌在 HTML 里应该照样显示，如果没有可能是 HTML 上传不完整，重传 `index.html`。
- `assets/dashboard.js` 没上传 → 上传 `assets/` 文件夹。

**Q: 图表区域空白**
A: Chart.js 从 CDN 加载失败。检查能不能访问 cdnjs.cloudflare.com。中国大陆有时候慢，可以等几秒。

**Q: 新版 score 怎么解读？**
A: 0–100 的"机会强度"。
- 90+ = 大量人抱怨 + 抱怨很激烈 + 品牌之间有人做得好有人做得烂（明确机会）
- 60–80 = 值得关注的痛点
- <50 = 要么提及量少，要么大家其实没那么不满，要么所有品牌都半斤八两（差异化空间小）

**Q: 想加更多产品类别（如夹克、运动 bra、袜子）**
A: 修改 `src/categorizer.py` 里的 `CATEGORY_LEXICON` 加新 key 和关键词；前端会自动picks up（但 `categories_meta` 颜色映射也要在 `assets/dashboard.css` 加 `.cat-chip.<新key>` 样式）。
