# Kansai searched-morning blog handoff

This adapter is local only; no scheduler, model or deployment integration is enabled.
Use it after checking the search receipt and the Haiku provider response, not on raw
chat text. Labels in the input are assertions by the reviewer, not authentication.

Material JSON: date, slot (morning), checked_at (ISO with offset), search_model
(GPT-6.2 Astra), ranking_status (held), osaka_weather (verified opening paragraph),
sources (array of HTTPS URLs). Article JSON: model (claude-haiku-5-5), response_id
(from provider), material_sha256 (SHA-256 of Python json.dumps(material, sort_keys=True,
ensure_ascii=False).encode()), updated_at (ISO with offset), title, and body (starts
with osaka_weather followed by a blank line). Review the article for unsupported
claims before staging. This first adapter deliberately does not support ranked posts.

Run: python scripts/stage_gpt_daily.py --material material.json --article reviewed.json --out LOCAL_DIR

Then use LOCAL_DIR as --gpt-dir for scripts/daily_blog.py build on a local output.
Do not push to ks-blog-research: it may publish. Evening research is preview only.
The existing Haiku draft workflow uses ks-research-inbox and does not connect
the Dot task or this publisher. Wiring and authorization must be verified separately.