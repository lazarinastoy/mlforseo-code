# Text classification of page content with the OpenAI API

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/lazarinastoy/mlforseo-code/blob/main/text-classification-openai-api/text-classification-openai-api.ipynb)

The practice notebook from the [Introduction to Machine Learning for SEO](https://www.mlforseo.com/courses/introduction-to-machine-learning-for-seo/) lesson *Practical: Text Classification of page content*, by Lazarina Stoy ([MLforSEO](https://www.mlforseo.com/)). Refreshed December 2026.

It sends the text of each page to an OpenAI model and gets back **one category from a list you define**, plus a confidence level and a one-line reason. Use it next to the lesson's Google Cloud Natural Language API notebook to compare a fixed taxonomy with labels you choose yourself.

## Run it

1. Click **Open in Colab** above, then **Runtime → Run all**. It runs on built-in demo pages with no key (`USE_SAMPLE = True`), so you can see the output first.
2. For your own pages: upload a CSV with `URL` and `Content` columns, add your OpenAI key in Colab Secrets as `OPENAI_API_KEY`, and set `USE_SAMPLE = False`.
3. Edit the category list to fit your site. The model must pick from that list, so the results are easy to count, filter and pivot.

Your key is never saved in the notebook. Live runs are billed per request on your OpenAI account.

## What changed from the original

- A current model instead of `gpt-3.5-turbo`, which was switched off.
- The key comes from Colab Secrets instead of being pasted into the code.
- Fixed categories with confidence and a reason, instead of free-text labels.

For practice and comparison, not a replacement for a properly evaluated classifier.
