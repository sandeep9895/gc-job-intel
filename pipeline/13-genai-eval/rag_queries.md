# Mini RAG: the 10 test queries and what counts as relevant (written before any search result was seen)

A retrieved posting is **relevant (1)** if a recruiter who typed this query would be glad to see that posting:
the role is the one asked for, and it does not clearly contradict a specific the query states (level, setting,
shift, tool). Otherwise **not relevant (0)**. Judge from the title and the description snippet only.

| # | Query | Relevant means |
|---|---|---|
| Q01 | entry-level data analyst who uses SQL and Tableau | a data, business-intelligence or reporting analyst role at entry or junior level, or one whose requirements are SQL and a dashboard tool |
| Q02 | registered nurse, hospital, night shift | a hospital RN role; a night shift is not required to appear, but a clearly day-only role is not relevant |
| Q03 | accountant with month-end close experience | an accountant or accounting role that involves closing the books or reconciliations |
| Q04 | software engineer building Python backends | a software or backend engineer role where Python or server-side services are central |
| Q05 | marketing manager for a consumer brand | a marketing management role, product or brand marketing; B2B-only marketing is not relevant |
| Q06 | customer service representative, phone support | a customer service role handling calls; chat-only or email-only is not relevant |
| Q07 | financial analyst, forecasting and budgeting | a financial analyst or FP&A role with forecasting or budgeting duties |
| Q08 | project manager with Agile or Scrum experience | a project, program or scrum-master role that names Agile, Scrum or similar |
| Q09 | retail sales associate, part-time | a retail floor or sales associate role; a clearly full-time-only role is not relevant |
| Q10 | administrative assistant, scheduling and office support | an administrative or executive assistant role with scheduling and office duties |

Metrics: **hit@5** = queries with at least one relevant posting in the top 5 (out of 10), and **precision@5** =
relevant results over 50 results. The sample was built so that every query has several real matches in it; the
README says how many, because a query with no matches could not score a hit.
