# Shimanto area map

New public static entry page: `/shimanto/index.html` (canonical `/shimanto/`). It does not change the existing five root spot pages, ranking, hourly files, forecast providers, or configuration.

## Geometry and labels

- Land polygons: GSI Global Map Japan 2.1 boundary layer, downloaded from https://www1.gsi.go.jp/geowww/globalmap-gsi/download/data/gm-japan/gm-jpn-bnd_u_2_1.zip ; source page https://www.gsi.go.jp/kankyochiri/gm_jpn.html . The original archive is not committed. Polygon file `polbnda_jpn.shp` clipped to lon 132.88–133.13, lat 32.77–33.11. The bounding box is projected to x=10..224, y=14..394 in a 360×410 SVG, rounded to 0.1px.
- Point positions: public existing forecast reference configuration https://kansai.rss7.net/shimanto/spot-candidates.json as checked 2026-12-29, not independently verified physical entry coordinates. All source flags `verified:false`. The page labels this explicitly.

| ID | lat | lon | live forecast |
|---|---:|---:|---|
| ukibuchi | 33.03001 | 133.02776 | /ukibuchi.html |
| irino | 33.01991 | 133.01685 | /irino.html |
| futami | 32.97011 | 133.00056 | /futami.html |
| hirano | 32.95983 | 132.99572 | /hirano.html |
| oki | 32.82454 | 132.95235 | /oki.html |

The card is a link selector, not a second forecast engine. It loads no model API. Native links are usable without JavaScript.

## Release boundary

The existing `/shimanto/` path returned HTTP 403 (no public index); its hourly and data subdirectories must be left intact. The root Kansai homepage is server-owned and its existing nav has no area landing link. A separate approved scoped release should upload only `shimanto/index.html` and verify it over HTTPS; do not use the 9-point release allowlist or mirror/sync directories. A subsequent independent reviewed homepage-only patch can add the area landing link to existing mobile navigation. No release workflow, nav, or production file changed by this source PR.
