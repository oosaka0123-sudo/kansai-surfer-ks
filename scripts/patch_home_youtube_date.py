"""Exact scoped homepage video-metadata label; original playlist remains fallback."""
import re

FRAME=b'<iframe src="https://www.youtube.com/embed/videoseries?list=UUr3isu_iYJLLWLuZjKGLE7w"'
ANCHOR='''      </small>
      <a href="https://www.youtube.com/@kansaisurfes/videos"'''.encode("utf8")
LABEL='''      </small>
      <small id="ks-youtube-acquired" hidden style="color:var(--cream-soft);font-size:.72rem;margin-bottom:8px;"></small>
      <a href="https://www.youtube.com/@kansaisurfes/videos"'''.encode("utf8")
JS="""<script id="ks-youtube-acquired-script">
(()=>{"use strict";
const frame=document.getElementById("ks-youtube-frame"),label=document.getElementById("ks-youtube-acquired");
if(!frame||!label)return;
const fallback=frame.getAttribute("src");
fetch("/data/ks-youtube-latest.json",{cache:"no-cache"}).then(r=>{if(!r.ok)throw Error("metadata");return r.json();}).then(j=>{
 const acquired=Date.parse(j.acquired_at),published=Date.parse(j.published_at),now=Date.now();
 if(j.schema!=="ks-youtube-latest-v1"||j.channel_id!=="UCr3isu_iYJLLWLuZjKGLE7w"||!(/^[A-Za-z0-9_-]{11}$/).test(j.video_id)||!Number.isFinite(acquired)||!Number.isFinite(published)||published>acquired||acquired>now||now-acquired>48*3600000)return;
 const fmt=new Intl.DateTimeFormat("ja-JP",{timeZone:"Asia/Tokyo",year:"numeric",month:"numeric",day:"numeric"});
 frame.src="https://www.youtube.com/embed/"+j.video_id;
 label.textContent="動画情報取得日："+fmt.format(new Date(acquired))+"（JST）";
 label.hidden=false;label.style.display="block";
}).catch(()=>{frame.setAttribute("src",fallback);label.hidden=true;});
})();
</script>
""".encode("utf8")

def patch(original):
    if original.count(FRAME)!=1 or original.count(ANCHOR)!=1 or b"ks-youtube-acquired" in original:
        raise ValueError("Unexpected video card")
    start=original.index(FRAME)
    at=original.index(ANCHOR)
    end=original.index(b"</section>",at)
    if not start<at<end or end-start>3000:
        raise ValueError("Video anchors are not in one card")
    out=original.replace(FRAME,FRAME.replace(b"<iframe ",b'<iframe id="ks-youtube-frame" ',1),1).replace(ANCHOR,LABEL,1)
    end=out.index(b"</section>",out.index(LABEL))+len(b"</section>")
    return out[:end]+b"\n"+JS+out[end:]
