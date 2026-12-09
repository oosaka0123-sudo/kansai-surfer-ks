# KS TEAM RIDER 2027

## Scope
New independent `rider/` directory only. No current production PHP, top page, guide, cron, analytics or deployment configuration changes. No additional paid APIs or third-party embeds. Publication is subject to PR-specific owner approval and scoped release.

- Recruitment: /rider/ (Apache DirectoryIndex must support index.php; /rider/index.php is a fallback to verify).
- Profile: /rider/profile.php?id=<slug>. Unpublished/unknown slug returns HTTP 404. No fabricated public profiles.
- Apply via existing /contact.html, purpose その他, message starts KSライダー応募. No new storage or untested submission handler. Verify receiving workflow before public recruitment. A dedicated application form and homepage/menu/footer links are a later scoped PR because the current Git baseline does not contain the production homepage. Do not overwrite the homepage from a prototype.
- Sticker distribution is an internal routine, not a public advertised perk.
- Proposed initial terms: three adults, 90 days, no registration fees or financial payments, non-exclusive in principle, individual promotion according to skill level. Confirm with owner before release; review existing about page for inconsistent profit-sharing language before public recruitment.

## Publishing a rider
Collect explicit consent from rider and check rights of photographer, video, music, third-party faces. Do not put emails, addresses, application material or private drafts in the public JSON or Git. Only publish approved public-facing information. Store private applications separately in existing contact workflow. No dangerous activity is required. Do not promise reach, earnings, sponsor or gear support.

Add optimized approved media beneath `rider/media/<id>/` (lowercase filenames, AVIF/WebP/JPEG/PNG or MP4/WebM). A cover and portrait are optional. Use image sizes roughly cover 1600x900, portrait 640x800, gallery 640x640. Video: compressed MP4, optional poster, no autoplay. For YouTube use an approved https://www.youtube.com/ URL; external videos are links until consent/embedding design is approved. Blog posts are plain text, escaped by PHP; new posts appear in the JSON order, newest first. Galleries link to full image. Only include published materials in public JSON; published=false is not a privacy mechanism. Instagram link is optional, no unapproved automatic feed or scraping.

Example public data shape (example only, not a real rider; replace with approved values):

```json
{"riders":[{"id":"approved-slug","published":true,"name":"承認済み活動名","home":"公開可能なポイント","experience":"公開可能なサーフィン歴","style":"ロングボード","bio":"本人確認済み自己紹介","portrait":"/rider/media/approved-slug/portrait.webp","cover":"/rider/media/approved-slug/cover.webp","instagram":"","youtube":"","blog":[{"published":true,"date":"2027-01-01","title":"記事タイトル","body":"記事本文","image":"","image_alt":""}],"photos":[{"src":"/rider/media/approved-slug/riding.webp","alt":"本人のライディング"}],"movies":[{"title":"ライディング","src":"/rider/media/approved-slug/riding.mp4","poster":"","youtube":""}]}]}
```

The initial hero uses CSS ocean-inspired artwork because approved recruitment photography/video is not yet available. Replace with owner-approved optimized media in a separate review; do not use stock portraits as actual riders. The site uses the existing verified KS logo path.

## Release checks
PHP lint; isolated local HTTP checks of recruitment, empty member list, valid/unknown/unpublished member, HTML escaping, media URL validation and profile navigation. Confirm the production directory route, mobile layout, real contact workflow and consent terms before starting recruitment. Deployment is not automatic and requires approval of the PR and existing scoped release procedure.
