# DataForSEO Tool Map (MCP tool name -> DeepSpace call)

> Load this reference when you need a DataForSEO call that the main SKILL.md
> commands do not spell out. The upstream skill used the DataForSEO MCP
> server's tool names; this fork makes the same calls through DeepSpace.

Every call goes through the wrapper, which runs the cost gate and logs the
billed `data.costUsd`:

```
"${CLAUDE_PLUGIN_ROOT}/scripts/claude-seo" run dataforseo_call.py <endpoint or v3 path> - <<'JSON'
<json body>
JSON
```

- A name in the second column without slashes is a DeepSpace endpoint
  (`deepspace integrations invoke dataforseo/<name>`); its body is that
  endpoint's own input (`deepspace integrations info dataforseo/<name>`).
- A path is sent as `dataforseo/query` with `{"path":"<path>","task":{...}}`;
  its body is the DataForSEO v3 task object (one task, the same fields the MCP
  tool took).
- Both return DataForSEO's `tasks[0].result` as `data.result` and the billed
  cost as `data.costUsd`.

`dataforseo/query` accepts live paths under `serp`, `keywords_data`,
`dataforseo_labs`, `backlinks` and `ai_optimization` only. On-Page beyond
`page-audit` and the site audit (`site-audit-create`, `site-audit-status`,
`site-audit-pages`), Domain Analytics, Content Analysis, Business Data and
Merchant are not offered.

Not in the MCP tool list but useful: Google Maps SERP for seo-maps is the path
`serp/google/maps/live/advanced` (`{"keyword":"...","location_code":2840,"language_code":"en"}`, or a
`location_coordinate` per grid point).

| MCP tool | DeepSpace call |
|----------|----------------|
| `serp_locations` | not offered (lookup; use `location_name` / `location_code` 2840) |
| `serp_organic_live_advanced` | `serp-google-organic` |
| `serp_youtube_locations` | not offered (lookup; use `location_name` / `location_code` 2840) |
| `serp_youtube_organic_live_advanced` | `serp/youtube/organic/live/advanced` |
| `serp_youtube_video_info_live_advanced` | `serp/youtube/video_info/live/advanced` |
| `serp_youtube_video_comments_live_advanced` | `serp/youtube/video_comments/live/advanced` |
| `serp_youtube_video_subtitles_live_advanced` | `serp/youtube/video_subtitles/live/advanced` |
| `kw_data_google_ads_locations` | not offered (lookup; use `location_name` / `location_code` 2840) |
| `kw_data_google_ads_search_volume` | `search-volume` |
| `kw_data_google_trends_categories` | `keywords_data/google_trends/categories/live` |
| `kw_data_google_trends_explore` | `keywords_data/google_trends/explore/live` |
| `kw_data_dfs_trends_demography` | `keywords_data/dataforseo_trends/demography/live` |
| `kw_data_dfs_trends_explore` | `keywords_data/dataforseo_trends/explore/live` |
| `kw_data_dfs_trends_subregion_interests` | `keywords_data/dataforseo_trends/subregion_interests/live` |
| `dataforseo_labs_available_filters` | not offered (filter-field lookup; see DataForSEO's API docs) |
| `dataforseo_labs_bulk_keyword_difficulty` | `bulk-keyword-difficulty` |
| `dataforseo_labs_bulk_traffic_estimation` | `dataforseo_labs/google/bulk_traffic_estimation/live` |
| `dataforseo_labs_google_competitors_domain` | `competitors-domain` |
| `dataforseo_labs_google_domain_intersection` | `dataforseo_labs/google/domain_intersection/live` |
| `dataforseo_labs_google_domain_rank_overview` | `domain-rank-overview` |
| `dataforseo_labs_google_historical_keyword_data` | `dataforseo_labs/google/historical_keyword_data/live` |
| `dataforseo_labs_google_historical_rank_overview` | `dataforseo_labs/google/historical_rank_overview/live` |
| `dataforseo_labs_google_historical_serp` | `dataforseo_labs/google/historical_serps/live` |
| `dataforseo_labs_google_keyword_ideas` | `dataforseo_labs/google/keyword_ideas/live` |
| `dataforseo_labs_google_keyword_overview` | `keyword-overview` |
| `dataforseo_labs_google_keywords_for_site` | `dataforseo_labs/google/keywords_for_site/live` |
| `dataforseo_labs_google_keyword_suggestions` | `keyword-suggestions` |
| `dataforseo_labs_google_page_intersection` | `dataforseo_labs/google/page_intersection/live` |
| `dataforseo_labs_google_ranked_keywords` | `ranked-keywords` |
| `dataforseo_labs_google_related_keywords` | `related-keywords` |
| `dataforseo_labs_google_relevant_pages` | `dataforseo_labs/google/relevant_pages/live` |
| `dataforseo_labs_google_serp_competitors` | `dataforseo_labs/google/serp_competitors/live` |
| `dataforseo_labs_google_subdomains` | `dataforseo_labs/google/subdomains/live` |
| `dataforseo_labs_google_top_searches` | `dataforseo_labs/google/top_searches/live` |
| `dataforseo_labs_search_intent` | `dataforseo_labs/google/search_intent/live` |
| `on_page_instant_pages` | `page-audit` |
| `on_page_content_parsing` | not offered through DeepSpace |
| `on_page_lighthouse` | not offered through DeepSpace |
| `backlinks_available_filters` | not offered (filter-field lookup; see DataForSEO's API docs) |
| `backlinks_summary` | `backlinks-summary` |
| `backlinks_backlinks` | `backlinks-list` |
| `backlinks_anchors` | `backlinks/anchors/live` |
| `backlinks_referring_domains` | `referring-domains` |
| `backlinks_referring_networks` | `backlinks/referring_networks/live` |
| `backlinks_bulk_backlinks` | `backlinks/bulk_backlinks/live` |
| `backlinks_bulk_new_lost_backlinks` | `backlinks/bulk_new_lost_backlinks/live` |
| `backlinks_bulk_new_lost_referring_domains` | `backlinks/bulk_new_lost_referring_domains/live` |
| `backlinks_bulk_pages_summary` | `backlinks/bulk_pages_summary/live` |
| `backlinks_bulk_ranks` | `backlinks/bulk_ranks/live` |
| `backlinks_bulk_referring_domains` | `backlinks/bulk_referring_domains/live` |
| `backlinks_bulk_spam_score` | `backlinks/bulk_spam_score/live` |
| `backlinks_competitors` | `backlinks/competitors/live` |
| `backlinks_domain_intersection` | `backlinks/domain_intersection/live` |
| `backlinks_domain_pages` | `backlinks/domain_pages/live` |
| `backlinks_domain_pages_summary` | `backlinks/domain_pages_summary/live` |
| `backlinks_page_intersection` | `backlinks/page_intersection/live` |
| `backlinks_timeseries_new_lost_summary` | `backlinks/timeseries_new_lost_summary/live` |
| `backlinks_timeseries_summary` | `backlinks/timeseries_summary/live` |
| `domain_analytics_technologies_available_filters` | not offered through DeepSpace |
| `domain_analytics_technologies_domain_technologies` | not offered through DeepSpace |
| `domain_analytics_whois_available_filters` | not offered through DeepSpace |
| `domain_analytics_whois_overview` | not offered through DeepSpace |
| `content_analysis_search` | not offered through DeepSpace |
| `content_analysis_summary` | not offered through DeepSpace |
| `content_analysis_phrase_trends` | not offered through DeepSpace |
| `business_data_business_listings_filters` | not offered through DeepSpace |
| `business_data_business_listings_search` | not offered through DeepSpace |
| `ai_optimization_chat_gpt_scraper` | `ai_optimization/chat_gpt/llm_scraper/live/advanced` |
| `ai_optimization_chat_gpt_scraper_locations` | not offered (lookup; use `location_name` / `location_code` 2840) |
| `ai_optimization_keyword_data_search_volume` | `ai_optimization/ai_keyword_data/keywords_search_volume/live` |
| `ai_opt_kw_data_loc_and_lang` | not offered (lookup; use `location_name` / `location_code` 2840) |
| `ai_optimization_llm_mentions_filters` | not offered (filter-field lookup; see DataForSEO's API docs) |
| `ai_opt_llm_ment_loc_and_lang` | not offered (lookup; use `location_name` / `location_code` 2840) |
| `ai_opt_llm_ment_search` | `llm-mentions` |
| `ai_opt_llm_ment_top_domains` | `ai_optimization/llm_mentions/top_domains/live` |
| `ai_opt_llm_ment_top_pages` | `ai_optimization/llm_mentions/top_pages/live` |
| `ai_opt_llm_ment_agg_metrics` | `ai_optimization/llm_mentions/aggregated_metrics/live` |
| `ai_opt_llm_ment_cross_agg_metrics` | `ai_optimization/llm_mentions/cross_aggregated_metrics/live` |
| `ai_optimization_llm_models` | `llm-models` |
| `ai_optimization_llm_response` | `llm-responses` |
| `merchant_google_products_search` | not offered through DeepSpace |
| `merchant_google_sellers_search` | not offered through DeepSpace |
| `merchant_amazon_products_search` | not offered through DeepSpace |
