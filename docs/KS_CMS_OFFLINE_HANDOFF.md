# Kansai CMS offline handoff

This is a local review tool, not a publisher. It does not fetch waves, generate prose, call APIs, edit the live CMS, or enable a schedule.

1. Save the public articles index as an immutable local snapshot. Stage the verified JST morning/evening draft using the validator from PR #248.
2. Use the approved existing CMS formatter, in isolation, to produce the matching index row and standalone PHP post. Check the article body, existing headers and footer, related posts, and absence of secrets. The exact existing production formatter is not checked into this repository. Do not substitute an imitation PHP page or call the legacy paid generator. The production owner can inspect only the relevant formatter/include blocks using the existing site-specific read-only FTPS audit pattern; do not upload or log raw PHP/config files.
3. Independently verify the renderer output and record its PHP SHA-256. Run:

```sh
python scripts/prepare_cms_bundle.py --index /private/input/articles.json \
  --draft /private/input/dated.draft.json --renderer-row /private/input/row.json \
  --post /private/input/reviewed.php --reviewed-post-sha256 REVIEWED_SHA256
```

The default dry run writes nothing. To create a local bundle, append `--stage-dir /private/separate-staging` (an existing directory outside the checkout and all input directories). The zip is atomically staged, with no overwrite. A conflicting published slug, drift in draft fields, a mismatched post digest, or an unexpected CMS shape is refused. Do not upload the zip or its backup to the live site.

A separate production deployment must verify the live index hash and post absence against the manifest, back up, serialize concurrent CMS writes, safely install the two allowlisted files, verify that the article and home/blog views render, and have rollback ready. The bundle contains exact predecessor index bytes; rollback must not remove or overwrite unrelated concurrent additions. If the production CMS does not support that transaction, stop rather than using two unguarded uploads. The independently sourced GPT-research output-to-draft handoff and the production PHP formatter are not implemented by this tool.
