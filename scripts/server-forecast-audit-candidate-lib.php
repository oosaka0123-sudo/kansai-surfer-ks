<?php
declare(strict_types=1);
// Experimental server-side audit capture. CLI-only; not installed or scheduled.
if (PHP_SAPI !== 'cli') { http_response_code(404); exit; }
const KS_AUDIT_SPOTS = ['isonoura','kounohama','ikumi','komatsu','irago','shizunami','hamadutu','takahama','hakuto'];
const KS_AUDIT_FIELDS = ['hour_jst','offshore_model_hs_m','period_s','wave_dir_deg','wind_ms','wind_dir_deg'];
function ksRequire(bool $ok, string $message): void { if (!$ok) throw new RuntimeException($message); }
function ksJst(): DateTimeZone { return new DateTimeZone('Asia/Tokyo'); }
function ksNumber(mixed $v, float $min, float $max): bool {
    return (is_int($v) || is_float($v)) && is_finite((float)$v) && $v >= $min && $v <= $max;
}
function ksGrid(array $d): array {
    ksRequire(ksNumber($d['latitude'] ?? null,-90,90) && ksNumber($d['longitude'] ?? null,-180,180),'invalid grid');
    return [$d['latitude'],$d['longitude']];
}
function ksValue(array $d,string $key,string $unit,string $time,float $min,float $max): int|float {
    ksRequire(($d['hourly_units'][$key] ?? null)===$unit,'invalid unit: '.$key);
    $times=$d['hourly']['time'] ?? null;
    ksRequire(is_array($times) && array_is_list($times),'invalid hourly times');
    $indexes=array_keys($times,$time,true);
    ksRequire(count($indexes)===1,'missing or duplicate target hour');
    $values=$d['hourly'][$key] ?? null;
    ksRequire(is_array($values) && array_is_list($values),'invalid field array');
    $v=$values[$indexes[0]] ?? null;
    ksRequire(ksNumber($v,$min,$max),'invalid value: '.$key);
    return $v;
}
function ksWindow(DateTimeImmutable $now): string {
    $jst=$now->setTimezone(ksJst()); $hm=(int)$jst->format('Hi');
    ksRequire($hm>=1930 && $hm<=2200,'outside evening issue window');
    return $jst->modify('+1 day')->format('Y-m-d');
}
function ksFreeze(string $spot,array $j,DateTimeImmutable $now,string $date): array {
    ksRequire(in_array($spot,KS_AUDIT_SPOTS,true) && ($j['spot'] ?? null)===$spot,'wrong spot');
    ksRequire(($j['_status'] ?? null)==='fresh','nonfresh source');
    $stamp=$j['updated_at'] ?? null;
    ksRequire(is_string($stamp),'missing issue time');
    $issued=DateTimeImmutable::createFromFormat('!Y-m-d H:i:s',$stamp,ksJst());
    ksRequire($issued!==false && $issued->format('Y-m-d H:i:s')===$stamp,'invalid issue time');
    $age=$now->getTimestamp()-$issued->getTimestamp();
    ksRequire($age>=0 && $age<=7200,'invalid issue age');
    ksRequire($date===ksWindow($now),'wrong target date');
    $m=$j['marine'] ?? null; $w=$j['weather'] ?? null;
    ksRequire(is_array($m) && is_array($w),'missing sources');
    foreach ([$m,$w] as $source) {
        ksRequire(($source['timezone'] ?? null)==='Asia/Tokyo' && ($source['utc_offset_seconds'] ?? null)===32400,'invalid source timezone');
    }
    $mg=ksGrid($m); $wg=ksGrid($w); $values=[];
    foreach ([7,8,9,10] as $hour) {
        $t=sprintf('%sT%02d:00',$date,$hour);
        $values[]=[$hour,ksValue($m,'wave_height','m',$t,0,40),
            ksValue($m,'wave_period','s',$t,0.001,40),ksValue($m,'wave_direction','°',$t,0,360),
            ksValue($w,'wind_speed_10m','m/s',$t,0,100),ksValue($w,'wind_direction_10m','°',$t,0,360)];
    }
    return ['s'=>$spot,'issued'=>$stamp,'marine'=>$mg,'weather'=>$wg,'values'=>$values];
}
function ksPath(string $p): string {
    $r=realpath($p); ksRequire($r!==false && is_dir($r),'directory must already exist');
    return $r;
}
function ksInside(string $p,string $root): bool {
    $p=str_replace('\\','/',$p); $root=rtrim(str_replace('\\','/',$root),'/');
    if (DIRECTORY_SEPARATOR==='\\') { $p=strtolower($p); $root=strtolower($root); }
    return $p===$root || str_starts_with($p,$root.'/');
}
function ksReadSnapshot(string $data,DateTimeImmutable $now): array {
    $data=ksPath($data); $date=ksWindow($now); $rows=[]; $hashes=[]; $stamps=[];
    foreach (KS_AUDIT_SPOTS as $spot) {
        $file=$data.DIRECTORY_SEPARATOR.'spot_'.$spot.'.json';
        ksRequire(is_file($file) && !is_link($file) && ksInside(realpath($file) ?: '',$data),'missing or linked source: '.$spot);
        $raw=file_get_contents($file,false,null,0,4194305);
        ksRequire(is_string($raw) && strlen($raw)<=4194304,'unreadable or oversized source: '.$spot);
        $j=json_decode($raw,true,512,JSON_THROW_ON_ERROR);
        ksRequire(is_array($j),'invalid JSON source');
        $rows[]=ksFreeze($spot,$j,$now,$date);
        $hashes[$spot]=hash('sha256',$raw);
        $stamps[]=(new DateTimeImmutable($j['updated_at'],ksJst()))->getTimestamp();
    }
    ksRequire(max($stamps)-min($stamps)<=120,'mixed source update times');
    foreach ($hashes as $spot=>$digest) {
        $file=$data.DIRECTORY_SEPARATOR.'spot_'.$spot.'.json';
        clearstatcache(true,$file);
        ksRequire(is_file($file) && !is_link($file) && ksInside(realpath($file) ?: '',$data),'source replaced: '.$spot);
        $raw=file_get_contents($file,false,null,0,4194305);
        ksRequire(is_string($raw) && strlen($raw)<=4194304 && hash('sha256',$raw)===$digest,'source changed during capture: '.$spot);
    }
    return ['schema'=>1,'captured_at'=>$now->setTimezone(new DateTimeZone('UTC'))->format('Y-m-d\TH:i:s.v\Z'),
        'valid_jst'=>$date,'fields'=>KS_AUDIT_FIELDS,'rows'=>$rows,'missing'=>[],'source_sha256'=>$hashes];
}
function ksEncode(array $x): string {
    $previous=ini_get('serialize_precision'); ini_set('serialize_precision','-1');
    try { return json_encode($x,JSON_THROW_ON_ERROR|JSON_UNESCAPED_UNICODE|JSON_UNESCAPED_SLASHES|JSON_PRESERVE_ZERO_FRACTION); }
    finally { if ($previous!==false) ini_set('serialize_precision',$previous); }
}
function ksStore(string $archive,string $publicRoot,array $snapshot): string {
    $archive=ksPath($archive); $publicRoot=ksPath($publicRoot);
    ksRequire(!ksInside($archive,$publicRoot) && !ksInside($publicRoot,$archive),'archive must be separate from public tree');
    if (DIRECTORY_SEPARATOR==='/') ksRequire((fileperms($archive)&0077)===0,'archive must be private (0700)');
    $date=$snapshot['valid_jst'];
    ksRequire(is_string($date) && preg_match('/^\d{4}-\d{2}-\d{2}$/D',$date)===1,'invalid target date');
    $final=$archive.DIRECTORY_SEPARATOR.'candidate-'.$date.'.json';
    $record=['schema'=>1,'provenance'=>'server_cli_candidate','snapshot_sha256'=>hash('sha256',ksEncode($snapshot)),'snapshot'=>$snapshot];
    $bytes=ksEncode($record)."\n";
    // Same filesystem, exclusive temp name and atomic no-overwrite hard link.
    // No rename fallback: if link() is unavailable, fail closed.
    $tmp=$archive.DIRECTORY_SEPARATOR.'.tmp-'.bin2hex(random_bytes(16));
    $fh=fopen($tmp,'xb'); ksRequire($fh!==false,'cannot create temp record');
    try {
        if (DIRECTORY_SEPARATOR==='/') ksRequire(chmod($tmp,0600),'cannot make record private');
        ksRequire(fwrite($fh,$bytes)===strlen($bytes) && fflush($fh),'incomplete write');
        ksRequire(function_exists('fsync') && fsync($fh),'fsync unavailable or failed');
        fclose($fh); $fh=null;
        ksRequire(@link($tmp,$final),'record exists or atomic publish unavailable');
    } finally {
        if (is_resource($fh)) fclose($fh);
        @unlink($tmp);
    }
    return $final;
}
function ksMain(array $args): int {
    try {
        ksRequire(PHP_VERSION_ID>=80100,'PHP 8.1+ required');
        ksRequire(count($args)===4,'usage: php server-forecast-audit-candidate.php DATA_DIR PRIVATE_ARCHIVE_DIR PUBLIC_ROOT');
        $data=ksPath($args[1]); $archive=ksPath($args[2]); $public=ksPath($args[3]);
        $expected=ksPath($public.DIRECTORY_SEPARATOR.'data');
        ksRequire(ksInside($data,$expected) && ksInside($expected,$data),'input must be confirmed public/data directory');
        ksRequire(!ksInside(__FILE__,$public),'candidate library must be outside public root');
        ksRequire(!ksInside(realpath($args[0]) ?: $args[0],$public),'candidate executable must be outside public root');
        $now=new DateTimeImmutable('now',ksJst());
        $snapshot=ksReadSnapshot($data,$now);
        // Refuse if capture crosses the permitted window or target date.
        $end=new DateTimeImmutable('now',ksJst());
        ksRequire(ksWindow($end)===$snapshot['valid_jst'] && $end->getTimestamp()>=$now->getTimestamp() && $end->getTimestamp()-$now->getTimestamp()<=120,'capture clock or duration invalid');
        $name=ksStore($archive,$public,$snapshot);
        fwrite(STDOUT,basename($name)." candidate captured; not scheduled GitHub evidence\n");
        return 0;
    } catch (Throwable $e) { fwrite(STDERR,"candidate rejected: ".$e->getMessage()."\n"); return 1; }
}

