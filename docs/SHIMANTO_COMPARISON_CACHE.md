# Shimanto five-point wave comparison (disabled foundation)

No provider is approved, no cache file exists, no periodic job is enabled and no new API is called.
The live noncommercial-use assumption cannot be made: the Kansai homepage publicly shows an Amazon gear ad/PR and its About page describes sponsorship/affiliate revenue. Open-Meteo free terms exclude ad-supported and subscription sites even if donations are allowed:
- https://open-meteo.com/en/terms
- https://open-meteo.com/en/pricing

The current public spot-candidates.json explicitly has beachReference.verified=false and marineProbe.approved=false for all five entries. Candidate 2026-11-28 marine cells are four identical (32.958336,133.12502) and Oki (32.791664,132.95836); these are not approved. Validate sea/land and actual provider returned grid, distance, units and timezone before activation; no coordinates inferred or changed. Existing spot/hourly scripts continue unchanged. /data/spot_<id>.json returns 500 for all five; daily snapshot reads only the principal nine and is not a producer.

Future contract: /shimanto/forecast-cache.json, schema ks-shimanto-comparison-v1,
source_id (explicitly approved), timezone Asia/Tokyo, basis offshore_model,
units wave_height:m, wave_period:s, wind_speed:m/s, wind_direction:deg,
generated_at and valid_at ISO JST with seconds/+09:00. Five unique rows, exactly
ukibuchi,irino,futami,hirano,oki. Each row valid_at identical, grid_verified
boolean, nullable numeric wave_height/wave_period/wind_speed/wind_direction.
Missing, invalid, unverified or stale (>3h generated or valid time >1h from now)
must never become zero. Zero is allowed only for genuine measured/model values.
Actual provider attribution/rights and provenance must be approved independently;
the Boolean flag alone is not a proof.

Activation is a separately reviewed implementation: licensed source, coordinate and
grid validation, fixtures/real sample check, new main-only production-environment
workflow with fixed one-file path, approved cache contents, staging/read-back,
allowlisted credentials already present, no raw artifacts, source/source-grid
metadata, failure retains last valid cache but UI suppresses stale values. The UI
fetches only same-site cache once; no external data fetch. Enable via explicit
data-cache-ready=true and exact source approval only after first successful cache
publication. No forecast score/rank/tide modifications or existing point-page changes.
