<?php
declare(strict_types=1);
require dirname(__DIR__).'/rider/common.php';
function check(bool $ok,string $msg):void{if(!$ok){fwrite(STDERR,"FAIL: ".$msg.PHP_EOL);exit(1);}}
check(ks_slug('rider-01'),'valid slug');
check(!ks_slug('../test')&&!ks_slug('RIDER')&&!ks_slug(''),'invalid slug');
check(ks_e('<script>')==='&lt;script&gt;','escape html');
check(ks_media('/rider/media/one/photo.webp')!=='','local image');
check(ks_media('/rider/media/../secret.jpg')===''&&ks_media('https://unknown.example/a.jpg')===''&&ks_media('/rider/media/a.svg')==='','reject unsafe media');
check(ks_media('/rider/media/one/movie.mp4','video')!==''&&ks_media('/rider/media/a.jpg','video')==='','video validation');
check(ks_social('https://www.instagram.com/example/','instagram.com')!=='','instagram');
check(ks_social('https://instagram.com.evil.example/x','instagram.com')===''&&ks_social('javascript:alert(1)','instagram.com')==='','reject unsafe links');
check(ks_find([['id'=>'one','name'=>'A']],'one')['name']==='A','find');
check(ks_find([],'missing')===null,'missing');
check(is_array(ks_riders()),'published data read');
echo "PASS: rider team helpers".PHP_EOL;
