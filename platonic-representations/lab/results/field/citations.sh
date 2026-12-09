#!/bin/sh
# Citation / author queries for the `field` dossier (run 2026-12-09, outputs in lab/results/field/)
cd ~/prh-ref/lab/results/field
date -u +%FT%TZ > openalex_query_date.txt
curl -s "https://api.openalex.org/works?filter=doi:10.48550/arxiv.2405.07987&select=id,display_name,cited_by_count,counts_by_year,publication_date,ids" > openalex_prh_record.json
curl -s "https://api.openalex.org/works?filter=cites:W4396914181&group_by=publication_year" > openalex_citing_by_pubyear.json
curl -s "https://api.openalex.org/works?filter=cites:W4396914181&group_by=type" > openalex_citing_by_type.json
curl -s "https://api.openalex.org/works?filter=title.search:platonic%20representation%20hypothesis&select=id,display_name,cited_by_count,publication_date,doi,primary_location&per-page=50" > openalex_title_search.json
curl -s "https://export.arxiv.org/api/query?search_query=au:Huh_Minyoung&sortBy=submittedDate&max_results=15" > arxiv_au_huh.xml
curl -s "https://export.arxiv.org/api/query?search_query=au:Isola_Phillip+AND+abs:platonic&sortBy=submittedDate&max_results=30" > arxiv_isola_platonic.xml
curl -s "https://export.arxiv.org/api/query?search_query=au:Isola_Phillip&sortBy=submittedDate&max_results=40" > arxiv_au_isola.xml
