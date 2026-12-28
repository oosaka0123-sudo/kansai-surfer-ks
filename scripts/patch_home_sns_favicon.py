"""Exact, homepage-only repair of obsolete SNS listeners and favicon reference."""
OLD_ICON = b'<link rel="icon" href="favicon.ico" type="image/x-icon">'
NEW_ICON = b'<link rel="icon" href="/img/favicon.png" type="image/png">'
VALID_ICON = b'<link rel="icon" type="image/png" sizes="32x32" href="/img/favicon-32.png">'
OLD_LISTENERS = (
    b"document.getElementById('sns-ig').addEventListener('click',function(e){ e.preventDefault(); snsOpen('instagram://user?username=kansaisurfer.ks','https://www.instagram.com/kansaisurfer.ks/'); });",
    b"document.getElementById('sns-fb').addEventListener('click',function(e){ e.preventDefault(); snsOpen('fb://profile/kansaisurfer','https://facebook.com/kansaisurfer'); });",
    b"document.getElementById('sns-tt').addEventListener('click',function(e){ e.preventDefault(); snsOpen('snssdk1233://user/profile?uniqueId=ks295223','https://www.tiktok.com/@ks295223'); });",
    b"document.getElementById('sns-x').addEventListener('click',function(e){ e.preventDefault(); snsOpen('twitter://user?screen_name=kansaisurfer','https://x.com/kansaisurfer'); });",
    b"document.getElementById('sns-yt').addEventListener('click',function(e){ e.preventDefault(); snsOpen('vnd.youtube://www.youtube.com/@kansaisurfers','https://www.youtube.com/@kansaisurfers'); });",
)
NEW_LISTENERS = tuple(s.replace(b").addEventListener", b")?.addEventListener", 1) for s in OLD_LISTENERS)

def patch(original: bytes) -> bytes:
    if (original.count(OLD_ICON) != 1 or original.count(VALID_ICON) != 1
            or original.count(b"</head>") != 1
            or original.index(OLD_ICON) > original.index(b"</head>")
            or NEW_ICON in original
            or any(original.count(s) != 1 for s in OLD_LISTENERS)
            or any(s in original for s in NEW_LISTENERS)):
        raise ValueError("Expected exact original homepage favicon and SNS listener anchors")
    out = original.replace(OLD_ICON, NEW_ICON, 1)
    for old, new in zip(OLD_LISTENERS, NEW_LISTENERS):
        out = out.replace(old,new,1)
    return out
