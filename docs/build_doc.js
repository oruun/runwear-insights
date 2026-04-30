/**
 * Runwear Insights — v0.2 Product Design Document.
 *
 * Run with: node build_doc.js   (after `npm install docx`)
 */
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun,
  Table, TableRow, TableCell, Header, Footer,
  AlignmentType, LevelFormat, HeadingLevel,
  BorderStyle, WidthType, ShadingType, PageNumber,
} = require("docx");

const A = AlignmentType;
const HL = HeadingLevel;
const border = { style: BorderStyle.SINGLE, size: 1, color: "CCCCCC" };
const borders = { top: border, bottom: border, left: border, right: border };

function p(text) {
  return new Paragraph({ spacing: { after: 120 }, children: [new TextRun(text)] });
}
function h1(t) { return new Paragraph({ heading: HL.HEADING_1, children: [new TextRun(t)], spacing: { before: 320, after: 160 } }); }
function h2(t) { return new Paragraph({ heading: HL.HEADING_2, children: [new TextRun(t)], spacing: { before: 240, after: 120 } }); }
function h3(t) { return new Paragraph({ heading: HL.HEADING_3, children: [new TextRun(t)], spacing: { before: 180, after: 100 } }); }
function bullet(t) { return new Paragraph({ numbering: { reference: "bullets", level: 0 }, children: [new TextRun(t)], spacing: { after: 80 } }); }
function code(text) {
  return new Paragraph({
    spacing: { before: 80, after: 80 },
    shading: { type: ShadingType.CLEAR, color: "auto", fill: "F2F2F2" },
    children: [new TextRun({ text, font: "Consolas", size: 20 })],
  });
}
function makeCell(text, opts = {}) {
  const { bold = false, fill, width } = opts;
  return new TableCell({
    borders,
    width: { size: width, type: WidthType.DXA },
    shading: fill ? { fill, type: ShadingType.CLEAR } : undefined,
    margins: { top: 80, bottom: 80, left: 120, right: 120 },
    children: [new Paragraph({ children: [new TextRun({ text, bold })] })],
  });
}
function makeTable({ header, rows, columnWidths }) {
  const totalWidth = columnWidths.reduce((a, b) => a + b, 0);
  return new Table({
    width: { size: totalWidth, type: WidthType.DXA },
    columnWidths,
    rows: [
      new TableRow({
        tableHeader: true,
        children: header.map((t, i) =>
          makeCell(t, { bold: true, fill: "1F2A37", width: columnWidths[i] })),
      }),
      ...rows.map(row => new TableRow({
        children: row.map((t, i) => makeCell(String(t), { width: columnWidths[i] })),
      })),
    ],
  });
}

// ----------------------------- content -------------------------------------

const children = [
  new Paragraph({ spacing: { after: 80 },
    children: [new TextRun({ text: "Runwear Insights", bold: true, size: 56, color: "FF5722" })] }),
  new Paragraph({ spacing: { after: 60 },
    children: [new TextRun({ text: "Multi-platform pain-point intelligence for running apparel", size: 28, color: "555555" })] }),
  new Paragraph({ spacing: { after: 360 },
    children: [new TextRun({ text: "Product Design Document · v0.2 · April 2026", size: 20, color: "888888", italics: true })] }),

  // 1
  h1("1. Overview"),
  p("Runwear Insights v0.2 mines public discussions of running apparel from multiple platforms, classifies each post into one of three product categories (singlets / tees / shorts-and-tights), and renders three independent dashboards plus a shared landing page."),
  p("v0.1 covered Reddit only and produced a single combined dashboard. v0.2 introduces (a) a pluggable scraper architecture, (b) two new platforms (YouTube + a Trustpilot stub), (c) per-product-category aggregation and routing, and (d) a source filter so the user can compare what runners say on Reddit vs. what they say on YouTube."),

  h2("1.1 Goals"),
  bullet("Surface high-signal pain points specific to each product category — running tops vs. bottoms have very different complaint profiles."),
  bullet("Triangulate across at least two platforms so findings aren't biased by Reddit's user demographics alone."),
  bullet("Keep each platform's scraper isolated so a platform-policy change can be patched in one file."),
  bullet("Stay GitHub-Pages-deployable — every dashboard is static HTML + JSON."),

  h2("1.2 Non-goals"),
  bullet("Real-time / streaming ingest. Daily-batch is sufficient for product-research use cases."),
  bullet("Cross-language sentiment in v0.2. The local-NLP backend is English-tuned; Chinese-platform support is on the v0.3 roadmap."),
  bullet("Per-SKU breakdown (e.g. Pegasus 41 vs. 40). The category granularity is the Goldilocks middle ground."),

  // 2
  h1("2. What changed from v0.1"),
  makeTable({
    columnWidths: [3000, 3500, 2860],
    header: ["Concern", "v0.1", "v0.2"],
    rows: [
      ["Sources", "Reddit only", "Reddit + YouTube + Trustpilot (stub)"],
      ["Scraper coupling", "scraper.py monolith", "scrapers/<platform>.py + BaseScraper"],
      ["Output", "1 dashboard JSON", "3 dashboards + 1 overview JSON"],
      ["URLs", "/demo/index.html", "/, /singlet/, /tee/, /tights/"],
      ["Categorization", "implicit (keyword)", "explicit categorizer.py"],
      ["Quote provenance", "subreddit only", "platform tag + URL"],
    ],
  }),

  // 3
  h1("3. User stories (refined for v0.2)"),
  bullet("As a singlet product manager, I want to know if 'transparency when sweaty' is a recurring complaint specific to my product line, isolating that signal from shorts/tights chatter."),
  bullet("As a brand strategist, I want to see whether YouTube reviewers and Reddit users disagree about a product — disagreements are early warning signals."),
  bullet("As a researcher, I want to filter quotes by platform, brand, and pain-point simultaneously."),

  // 4
  h1("4. Architecture (v0.2)"),
  p("Four stages, fully pluggable on the scraping side:"),
  code(
"        ┌─────────────┐\n" +
"        │   config    │\n" +
"        └──────┬──────┘\n" +
"               │\n" +
"   ┌──Reddit ──┤\n" +
"   ├──YouTube ─┼─► RawDoc[] ─► Analyzer ─► AnalyzedDoc[] ─► Categorizer\n" +
"   └──Trustpilot                (local /                              │\n" +
"   (BaseScraper)                 Claude /                             │\n" +
"                                 OpenAI)                              ▼\n" +
"                                                            Aggregator (3 cats)\n" +
"                                                                      │\n" +
"                                ┌─────────────────────────────────────┴────┐\n" +
"                                ▼            ▼               ▼              ▼\n" +
"                          singlet/data  tee/data      tights/data       overview\n" +
"                                │            │               │              │\n" +
"                                ▼            ▼               ▼              ▼\n" +
"                          singlet/index tee/index    tights/index     index.html\n" +
"                                  (all share /assets/dashboard.{js,css})"
  ),

  // 5
  h1("5. The pluggable scraper layer"),
  p("Every scraper implements two things: a class attribute name and a method collect() that yields RawDoc instances. RawDoc is the platform-agnostic record everything downstream consumes."),

  code(
"class BaseScraper(abc.ABC):\n" +
"    name: str\n" +
"    def __init__(self, cfg): self.cfg = cfg\n" +
"    @abc.abstractmethod\n" +
"    def collect(self) -> Iterable[RawDoc]: ...\n" +
"\n" +
"@dataclass\n" +
"class RawDoc:\n" +
"    id: str            # e.g. 'reddit:1abc' or 'youtube:vid123'\n" +
"    platform: str\n" +
"    title: str\n" +
"    body: str\n" +
"    comments: List[str]\n" +
"    score: int\n" +
"    created_utc: float\n" +
"    permalink: str\n" +
"    author: Optional[str]\n" +
"    matched_brands: List[str]\n" +
"    matched_products: List[str]\n" +
"    extra: dict        # platform-specific metadata"
  ),

  h2("5.1 Reddit scraper"),
  bullet("Same logic as v0.1, refactored into RedditScraper(BaseScraper)."),
  bullet("PRAW search across 8 running-related subreddits with brand × product co-occurrence filter."),

  h2("5.2 YouTube scraper (NEW)"),
  bullet("Uses the official YouTube Data API v3. Free tier = 10 000 quota units per day."),
  bullet("For each (brand, product-term) pair, search up to N videos with `{brand} {product} review`."),
  bullet("For each video, fetch top-level comments (commentThreads.list — 1 unit per call, returns up to 100 comments)."),
  bullet("Each video + its comments becomes one RawDoc — same unit-of-analysis as a Reddit thread."),

  h2("5.3 Trustpilot scraper (STUB)"),
  p("The official Trustpilot Reviews API is paid and requires brand approval; consumer-page scraping violates ToS in some jurisdictions and triggers Cloudflare. The stub class lays out the structure plus inline implementation guidance for both paths so a downstream user can fill it in based on what they're authorized to do."),

  h2("5.4 Adding a fourth platform"),
  p("Three steps — see scrapers/template.py:"),
  bullet("Subclass BaseScraper, set self.name, implement collect()."),
  bullet("Apply has_brand_and_product() filter to keep precision high."),
  bullet("Register the class in scrapers/__init__.py:SCRAPERS."),

  // 6
  h1("6. Product categorization"),
  p("Each AnalyzedDoc carries a categories: List[str] field plus a primary_category. The lexicon-based categorizer in src/categorizer.py defines three keys (singlet / tee / tights) with English + Chinese keyword variants. A doc with multiple matches appears in every relevant dashboard — gives each one the richest signal possible."),
  p("When the LLM backend is in use, the LLM is asked to suggest a category as well; we trust the LLM's pick over the lexicon's when present, falling back to lexicon for unsure cases."),

  // 7
  h1("7. Visualization (per-category dashboards)"),
  p("Each of /singlet/, /tee/, /tights/ is a self-contained HTML page that fetches its own data.json. All three share /assets/dashboard.js and /assets/dashboard.css to keep maintenance painless."),

  h2("7.1 Three views (carried over from v0.1, with tweaks)"),
  bullet("Pain-point bar chart: now shows category-specific complaints (e.g. 'Transparency / See-through' will appear large for singlets and shorts but small for tees)."),
  bullet("Brand × pain-point matrix: same UI, but data is filtered to the active product category."),
  bullet("Sentiment trend line: 12-month moving average per top-5 brand."),
  bullet("Quote cards: NEW — every card now carries a platform tag (reddit/youtube/trustpilot) and a Source filter dropdown lets the user isolate one platform."),

  h2("7.2 Landing page"),
  p("/index.html is a small static page with three big cards (one per category) and a row of platform pills. On load it fetches each category's data.json to show 'X discussions analyzed' on each card; falls back to 'Demo data' if no data file is present."),

  // 8
  h1("8. Routing & deployment"),
  makeTable({
    columnWidths: [3500, 5860],
    header: ["URL", "What it serves"],
    rows: [
      ["https://<user>.github.io/runwear-insights/",         "Landing page (index.html)"],
      ["https://<user>.github.io/runwear-insights/singlet/", "Singlets & Tanks dashboard"],
      ["https://<user>.github.io/runwear-insights/tee/",     "Short-sleeve Tees dashboard"],
      ["https://<user>.github.io/runwear-insights/tights/",  "Shorts & Tights dashboard"],
    ],
  }),
  p("All four URLs are independently shareable. Each dashboard has fallback mock data embedded inline so it works on file:// without a server."),

  // 9
  h1("9. Tech stack"),
  makeTable({
    columnWidths: [2400, 2200, 4760],
    header: ["Layer", "Library", "Why"],
    rows: [
      ["Reddit",        "praw",                    "Official API wrapper, OAuth, rate limits."],
      ["YouTube",       "google-api-python-client","Official Data API v3 client."],
      ["Sentiment",     "vaderSentiment",          "Lexicon tuned for social-media tone."],
      ["LLM (Claude)",  "anthropic",               "Default richer-summary backend."],
      ["LLM (OpenAI)",  "openai",                  "Alternate LLM backend."],
      ["Charts",        "Chart.js 4 (CDN)",        "Bar + line charts, zero build step."],
      ["Heatmap",       "Hand-rolled HTML/CSS",    "More flexible labeling than Chart.js plugins."],
      ["Static build",  "Python build_pages.py",   "Generates 4 HTML files from one template."],
      ["Config",        "python-dotenv",           ".env-based secret loading."],
    ],
  }),

  // 10
  h1("10. Project layout"),
  code(
"runwear-insights/\n" +
"├── index.html              # landing\n" +
"├── singlet/\n" +
"│   ├── index.html          # category dashboard\n" +
"│   └── data.json           # generated by Python pipeline\n" +
"├── tee/  …                 # same structure\n" +
"├── tights/  …\n" +
"├── assets/\n" +
"│   ├── dashboard.css\n" +
"│   └── dashboard.js\n" +
"├── src/\n" +
"│   ├── scrapers/\n" +
"│   │   ├── base.py         # BaseScraper + RawDoc\n" +
"│   │   ├── reddit.py\n" +
"│   │   ├── youtube.py\n" +
"│   │   ├── trustpilot.py   # stub\n" +
"│   │   └── template.py     # copy this for new platforms\n" +
"│   ├── categorizer.py\n" +
"│   ├── analyzer.py\n" +
"│   ├── aggregator.py\n" +
"│   ├── config.py\n" +
"│   └── main.py\n" +
"├── docs/\n" +
"│   ├── Runwear_Insights_Design.docx   # this document\n" +
"│   └── build_doc.js                   # regenerator\n" +
"├── data/                              # generated; gitignored\n" +
"│   └── raw_docs.jsonl\n" +
"├── build_pages.py                     # rebuilds the 4 HTML files\n" +
"├── README.md\n" +
"├── PUBLISH.md\n" +
"├── requirements.txt\n" +
"├── .env.example\n" +
"├── .gitignore\n" +
"└── .nojekyll"
  ),

  // 11
  h1("11. Roadmap"),

  h2("11.1 v0.3 candidates"),
  bullet("Chinese-language platform support: Xiaohongshu (小红书) — primary ask deferred from v0.2 because it requires either a paid third-party data provider (Newrank, ZhiKu) or a Playwright + login session approach. Adding it would require a Chinese-tuned sentiment model (e.g. snownlp) since VADER is English-only."),
  bullet("Cross-platform agreement score per product — flag where Reddit and YouTube disagree."),
  bullet("Trustpilot real implementation, either via API approval or Playwright."),
  bullet("Auto-refresh via GitHub Actions (template provided in PUBLISH.md §五)."),
  bullet("Per-SKU drill-down (e.g. 'Pegasus 41' vs. 'Pegasus 40')."),

  h2("11.2 Risks"),
  bullet("YouTube quota: 10 000 units/day caps daily reach. A full brand × product sweep is ~30 search calls (3 000 units) + ~600 comment calls (600 units) = 3 600 units. Plenty for daily refresh, tight for hourly."),
  bullet("Sample bias: YouTube comments skew younger and more enthusiastic; Reddit skews male. Findings are directional, triangulate with first-party data before product decisions."),
  bullet("Brand-name collisions, especially 'On' as a brand vs. preposition. Current mitigation: require co-occurrence with a product term + platform-aware tokenization."),
  bullet("Trustpilot ToS — kept as a stub for legal cleanliness. Document any path you choose for it."),

  // 12
  h1("12. Compliance & ethics"),
  bullet("All sources accessed via official APIs where they exist (PRAW, YouTube Data API)."),
  bullet("Stores only public post bodies + permalinks. No private DMs, no scraping behind auth walls."),
  bullet("Quotes always link back to the original source; YouTube comment quotes link to the parent video."),
  bullet("Raw corpus (data/raw_docs.jsonl) is not redistributed — it is user-generated content owned by posters."),
  bullet("Findings should be triangulated with first-party data (surveys, customer support tickets) before driving product decisions."),
];

// ---------- assemble document ---------------------------------------------

const doc = new Document({
  creator: "Claude",
  title: "Runwear Insights — Product Design Document v0.2",
  styles: {
    default: { document: { run: { font: "Calibri", size: 22 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 32, bold: true, font: "Calibri", color: "1F2A37" },
        paragraph: { spacing: { before: 320, after: 160 }, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 26, bold: true, font: "Calibri", color: "1F2A37" },
        paragraph: { spacing: { before: 240, after: 120 }, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 22, bold: true, font: "Calibri", color: "555555" },
        paragraph: { spacing: { before: 180, after: 100 }, outlineLevel: 2 } },
    ],
  },
  numbering: {
    config: [{
      reference: "bullets",
      levels: [{
        level: 0, format: LevelFormat.BULLET, text: "•", alignment: A.LEFT,
        style: { paragraph: { indent: { left: 720, hanging: 360 } } },
      }],
    }],
  },
  sections: [{
    properties: {
      page: { size: { width: 12240, height: 15840 }, margin: { top: 1440, right: 1440, bottom: 1440, left: 1440 } },
    },
    headers: {
      default: new Header({ children: [new Paragraph({
        alignment: A.RIGHT,
        children: [new TextRun({ text: "Runwear Insights v0.2 · Design Doc", size: 18, color: "888888" })],
      })] }),
    },
    footers: {
      default: new Footer({ children: [new Paragraph({
        alignment: A.CENTER,
        children: [
          new TextRun({ text: "Page ", size: 18, color: "888888" }),
          new TextRun({ children: [PageNumber.CURRENT], size: 18, color: "888888" }),
        ],
      })] }),
    },
    children,
  }],
});

const outPath = path.join(__dirname, "Runwear_Insights_Design.docx");
Packer.toBuffer(doc).then(buf => {
  fs.writeFileSync(outPath, buf);
  console.log("Wrote " + outPath + " (" + buf.length + " bytes)");
});
