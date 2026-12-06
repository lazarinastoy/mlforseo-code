# MLforSEO code

Notebooks, scripts and templates from [MLforSEO](https://www.mlforseo.com/) tutorials: practical machine learning and AI-search workflows for SEOs and marketers, by [Lazarina Stoy](https://lazarinastoy.com/).

Each folder belongs to one tutorial and has its own README (what it does, how to run it, what to install). Most notebooks run in Google Colab with no local setup.

| Folder | Tutorial | What's inside |
|---|---|---|
| [`the-ai-powered-entity-audit/`](the-ai-powered-entity-audit/) | The AI-powered Entity Audit (course) | Scripts from the course practicals: AI-citation queries + Claude skill, competitor boilerplate stripper, meta descriptions, extraction audit, entity link map, JSON-LD from a registry — with a beginner's run guide and a Colab launcher |
| [`fuzzy-matching-for-seo/`](fuzzy-matching-for-seo/) | What fuzzy matching is, and where it fits in SEO | RapidFuzz / TheFuzz / PolyFuzz comparison, redirect & duplicate matching, phonetic matching |
| [`pytrends-google-trends-api/`](pytrends-google-trends-api/) | The ultimate guide to PyTrends: the Google Trends API (with Python code examples) | Tested 2026 PyTrends methods, 429 handling, TrendSpy fallbacks, share of search |
| [`meta-descriptions-python/`](meta-descriptions-python/) | How to automatically generate meta descriptions with Python: from BERT to LLMs | BERT extractive (refreshed), embeddings + small open model, LLM with guardrails |
| [`sentiment-analysis-methods/`](sentiment-analysis-methods/) | Sentiment analysis: theory, methods and 7 practical applications | VADER/AFINN vs TF-IDF+LogReg vs RoBERTa benchmark, Google NL API v1/v2, SERP title sentiment chart |
| [`topic-modeling-lda/`](topic-modeling-lda/) | Topic modeling for SEO with LDA | gensim LDA + coherence/perplexity, pyLDAvis, short-text tests, internal-link candidates |
| [`topic-modeling-bertopic/`](topic-modeling-bertopic/) | Topic modeling for SEO with BERTopic | BERTopic 0.17 pipeline, short-text limitations and fixes, LDA/NMF/BERTopic comparison |
| [`search-intent-regex-classifier/`](search-intent-regex-classifier/) | Search intent classification with machine learning approaches | Rule-based multi-label intent classifier; exports Data Studio calculated field + Sheets formula |
| [`search-intent-classification/`](search-intent-classification/) | Search intent classification with machine learning approaches | Five free Colabs: rule-based (query), SERP features, semantic (Google NL + spaCy), BART zero-shot, content format/platform from SERP |
| [`intent-mismatch-audit/`](intent-mismatch-audit/) | How to build a search intent-first website architecture | Search Console page/query export → intent match/mismatch audit, KPIs per page type, link suggestions |
| [`multilingual-intent-classification/`](multilingual-intent-classification/) | How to do intent-driven international keyword research | EN/ES/DE/FR intent filters, false-friend checks, per-market comparison, regex export |
| [`serp-analysis-machine-learning/`](serp-analysis-machine-learning/) | 4 ways to boost your SERP competitor analysis with machine learning | SERP categorisation, spaCy entities, n-grams (+ Sheets custom function), LLM structured outputs |
| [`indexnow-api-python/`](indexnow-api-python/) | The ultimate guide to the IndexNow API (with Python) | Working IndexNow submitter (batches, retries, logs) + URL Inspection API indexation checker |
| [`structured-data-automation/`](structured-data-automation/) | Structured data automation with Python | Audit existing markup, generate connected JSON-LD from CSV/SQL, validate vs schema.org + Google |
| [`screaming-frog-web-scraping/`](screaming-frog-web-scraping/) | Web scraping of page content with Screaming Frog | Test CSS/XPath selectors before crawling; clean custom-extraction exports into CSV/JSONL |
| [`internal-link-audit-topic-clustering/`](internal-link-audit-topic-clustering/) | SEO internal link audit and topic clustering with ML | Link metrics, anchor classification, embeddings + clustering, missing-link suggestions |
| [`internal-linking-course/`](internal-linking-course/) | AI-powered Internal Linking Audit and Automation (course), Module 5 | Link blocks for WordPress (shortcodes, mentions index, link-zone crawler, Claude skill), link menu to linking rules, REST API apply and rollback |
| [`rich-text-internal-links/`](rich-text-internal-links/) | Internal linking in a headless CMS | Cheat sheet (PDF) and resolvers that turn Contentful, Sanity and Storyblok rich text links into real `<a href>`, a link audit CSV, write-back dry run with backups and an undo log |
| [`build-time-internal-linking/`](build-time-internal-linking/) | Build-time internal linking for Next.js and Astro | Related links, "where this is mentioned" lists and approved pinned links picked at build time and shipped as plain HTML links, with tests and two example sites |
| [`static-site-link-checks/`](static-site-link-checks/) | Stop broken internal links at build time | Native settings, lychee and linkinator configs and GitHub Actions workflows for Hugo, Astro, Eleventy, Next.js, Gatsby, Docusaurus and MkDocs |
| [`shopify-internal-links/`](shopify-internal-links/) | Shopify internal linking; Shopify related products with metafields | 10-location crawlability checklist (PDF), Liquid snippets for related products, collections and brand links (no app), bulk internal link editor for the GraphQL Admin API with dry run, backups and rollback (Colab) |
| [`webflow-internal-links/`](webflow-internal-links/) | Webflow internal linking without apps | Approved links into CMS rich text and a related-posts field with the Data API: dry run, staged updates, separate publish, backups, log and rollback (Colab) |
| [`internal-linking-measurement/`](internal-linking-measurement/) | Three ways to add internal links at scale | Google Sheets / Excel template: did the links ship (inlinks before/after), and test vs control clicks and impressions with a simple difference-in-differences |
| [`youtube-seo-audit-benchmark/`](youtube-seo-audit-benchmark/) | How to do a YouTube SEO audit | YouTube Data API competitor benchmark table for channel audits |
| [`google-sheets-formulas-for-seo/`](google-sheets-formulas-for-seo/) | 12 Google Sheets formulas for SEO keyword research & content analysis | Copyable modern formulas (LET/LAMBDA/BYROW), rules tabs, sample data, 107-check test script |
| [`image-seo-multimodal/`](image-seo-multimodal/) | Image SEO in 2026: advanced tactics and multimodal search | Page image audit (format, size, alt), vision-model alt-text drafts, CLIP classification + near-duplicate detection |
| [`blog-architecture-audit/`](blog-architecture-audit/) | Blog and site architecture for SEO and conversions in the AI search era | Click depth vs URL depth, orphans, category balance, hub coverage from a sitemap crawl or Screaming Frog export |
| [`seo-metadata-fuzzy-matching-openai/`](seo-metadata-fuzzy-matching-openai/) | How to automatically optimize your SEO metadata with FuzzyWuzzy and OpenAI in Google Colab | "Fuzzy Booster": Search Console top query per page vs title/meta/h1 (RapidFuzz), OpenAI title rewrites, sample data |
| [`whisper-audio-transcription/`](whisper-audio-transcription/) | How to transcribe audio with OpenAI's Whisper API in Google Colab (Python) | Current OpenAI SDK, single + bulk transcription, 25 MB chunking with pydub, SRT captions |
| [`dataforseo-serp-collection/`](dataforseo-serp-collection/) | DataForSEO SERP collection starter | Live or Standard-queue SERP pulls with a spend cap, flattened to organic / features / PAA / AI Overview / related-search tables |
| [`serpapi-export-merge/`](serpapi-export-merge/) | Semantic ML-enabled Keyword Research (course), SERP collection lab | Merges the no-code SerpApi app's per-query Excel files into three tables: organic results, People Also Ask, related searches |
| [`text-classification-openai-api/`](text-classification-openai-api/) | Introduction to Machine Learning for SEO (course), text classification practical | Classify page content into your own categories with the OpenAI API, with confidence and a reason; demo mode needs no key |
| [`ai-overview-tracker/`](ai-overview-tracker/) | AI search measurement: tracking AI Overviews | AI Overview presence per keyword, cited domains and URLs, your citation share, gaps and a run-over-run history |
| [`backlink-quality-audit/`](backlink-quality-audit/) | Backlink quality audit | DataForSEO Backlinks API pull with a spend cap, rule flags, embedding relevance and a Claude review of the ambiguous middle, sorted into Valuable / Neutral / Likely spam / Investigate, plus link reclamation |
| [`keyword-clustering-serp-embeddings/`](keyword-clustering-serp-embeddings/) | Keyword clustering: SERP overlap vs embeddings | Embedding clusters, SERP-overlap clusters and a hybrid, with disagreement tables, cluster labels and volume totals |
| [`query-fan-out-coverage/`](query-fan-out-coverage/) | How entities power query fan-out | Simulated fan-out (rules or any LLM) and passage-level coverage scoring with embeddings + a reranker: covered / partial / gap |
| [`ai-crawler-access-checker/`](ai-crawler-access-checker/) | Your robots.txt might be the silent killer of your AI traffic | robots.txt rules for 27 AI crawlers and control tokens (RFC 9309 matching), llms.txt checks, common-mistake flags |
| [`youtube-keyword-research/`](youtube-keyword-research/) | YouTube SEO keyword research | YouTube autocomplete expansions, competitor tags and titles via the Data API v3, tag co-occurrence and gaps |
| [`keyword-cannibalization-checker/`](keyword-cannibalization-checker/) | Search intent-first website architecture | Search Console query/page splits, severity score, legitimate-case detection, suggested action and an xlsx report |
| [`entity-salience-checker/`](entity-salience-checker/) | The AI-powered Entity Audit (Clarity) | Google NL API v1 salience for your target entity vs competitor pages, MIDs, clarity tips and a 0-3 clarity score |
| [`geo-checklist/`](geo-checklist/) | Generative engine optimisation (AI search) | 44-check GEO checklist with evidence levels, AI crawler tab, prompt tracker and progress summary (Google Sheets-ready xlsx) |
| [`knowledge-panel-audit-checklist/`](knowledge-panel-audit-checklist/) | Knowledge panels and brand SERPs | 36-check audit, cross-platform fact sheet with mismatch flags, brand SERP and KG lookup logs, action plan |
| [`site-migration-checklist/`](site-migration-checklist/) | SEO site migrations and redirect mapping | 43-check migration checklist + 2,000-row redirect map that takes the fuzzy-matching notebooks' output and flags chains, loops and weak matches |
| [`keyword-mapping-template/`](keyword-mapping-template/) | Keyword mapping | Keyword → URL map with intent rules, priority score and five automatic flags (cannibalisation, overloaded URLs, intent/page-type mismatch…) |
| [`topical-map-eav-template/`](topical-map-eav-template/) | The EAV model for topical maps | Entity–attribute–value inputs → formula-generated pillar / cluster / supporting map with links, intent, format and coverage gaps |
| [`content-audit-template/`](content-audit-template/) | Content audits | Crawl + Search Console + GA4 merged by URL → Keep / Update / Merge / Prune / Redirect with editable rules, plus an export-prep script |
| [`semantic-keyword-universe-template/`](semantic-keyword-universe-template/) | Semantic ML-enabled Keyword Research | Blank Semantic Keyword Universe workbook (11 tabs + auto-categorisation formulas) that feeds the free Content Briefs Generator |

More folders arrive as tutorials are refreshed. The full list of MLforSEO templates, Colabs and workbooks, free and Academy, is in [CATALOGUE.md](CATALOGUE.md).

## Academy tools
[`academy-tools/`](academy-tools/) holds the 13 free browser tools at [academy.mlforseo.com/tools](https://academy.mlforseo.com/tools/) (entity extraction, knowledge graph reconciliation, content briefs, query classification and more). Each one is a single HTML file you can open locally; the academy pages load the same code from this repo.

## Learn the method
These notebooks pair with the courses on the [MLforSEO Academy](https://academy.mlforseo.com/), starting with *Introduction to Machine Learning for SEO*.

## Licence
Code is MIT-licensed (see [LICENSE](LICENSE)). Tutorial text and templates © Lazarina Stoy / MLforSEO.
