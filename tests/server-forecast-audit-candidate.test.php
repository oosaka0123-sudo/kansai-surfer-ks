<?php
declare(strict_types=1);
require __DIR__.'/../scripts/server-forecast-audit-candidate-lib.php';
function check(bool $x,string $why): void { if (!$x) throw new RuntimeException($why); }
function rejects(callable $f,string $why): void { try {$f();} catch (Throwable $e) {return;} throw new RuntimeException('should reject '.$why); }
function fixture(string $spot): array {
    $times=['2026-12-03T07:00','2026-12-03T08:00','2026-12-03T09:00','2026-12-03T10:00'];
    return ['spot'=>$spot,'_status'=>'fresh','updated_at'=>'2026-12-02 19:05:00',
        'marine'=>['latitude'=>34.2,'longitude'=>135.0,'timezone'=>'Asia/Tokyo','utc_offset_seconds'=>32400,'hourly_units'=>['wave_height'=>'m','wave_period'=>'s','wave_direction'=>'°'],
            'hourly'=>['time'=>$times,'wave_height'=>[0.2,0.3,0.4,0.5],'wave_period'=>[6,7,8,9],'wave_direction'=>[90,91,92,93]]],
        'weather'=>['latitude'=>34.1,'longitude'=>135.1,'timezone'=>'Asia/Tokyo','utc_offset_seconds'=>32400,'hourly_units'=>['wind_speed_10m'=>'m/s','wind_direction_10m'=>'°'],
            'hourly'=>['time'=>$times,'wind_speed_10m'=>[1,2,3,4],'wind_direction_10m'=>[180,181,182,183]]]];
}
$now=new DateTimeImmutable('2026-12-02 19:30:00',ksJst());
foreach (['19:29','22:01','00:00'] as $t) rejects(fn()=>ksWindow(new DateTimeImmutable('2026-12-02 '.$t,ksJst())),$t);
foreach (['19:30','22:00'] as $t) check(ksWindow(new DateTimeImmutable('2026-12-02 '.$t,ksJst()))==='2026-12-03',$t);
$j=fixture('isonoura');
check(ksFreeze('isonoura',$j,$now,'2026-12-03')['values'][0]===[7,0.2,6,90,1,180],'numeric row');
foreach (['stale','future','unit','null','duplicate','wrong','date','range','status','timezone'] as $case) {
    $bad=$j; $date='2026-12-03';
    switch ($case) {
        case 'stale':$bad['updated_at']='2026-12-02 17:29:59';break;
        case 'future':$bad['updated_at']='2026-12-02 19:30:01';break;
        case 'unit':$bad['marine']['hourly_units']['wave_height']='ft';break;
        case 'null':$bad['marine']['hourly']['wave_height'][0]=null;break;
        case 'duplicate':$bad['marine']['hourly']['time'][1]=$bad['marine']['hourly']['time'][0];break;
        case 'wrong':$bad['spot']='other';break;
        case 'date':$date='2026-12-04';break;
        case 'range':$bad['weather']['hourly']['wind_speed_10m'][0]=-1;break;
        case 'status':$bad['_status']='stale';break;
        case 'timezone':$bad['marine']['timezone']='GMT';break;
    }
    rejects(fn()=>ksFreeze('isonoura',$bad,$now,$date),$case);
}
$root=sys_get_temp_dir().DIRECTORY_SEPARATOR.'ks-audit-test-'.bin2hex(random_bytes(8));
mkdir($root,0700); $public=$root.'/public'; $data=$public.'/data'; $archive=$root.'/archive'; $inside=$public.'/archive';
mkdir($public,0700); mkdir($data,0700); mkdir($archive,0700); mkdir($inside,0700);
try {
    foreach (KS_AUDIT_SPOTS as $s) file_put_contents($data.'/spot_'.$s.'.json',ksEncode(fixture($s)));
    $snap=ksReadSnapshot($data,$now);
    check(count($snap['source_sha256'])===9,'nine source digests');
    check($snap['source_sha256']['isonoura']===hash_file('sha256',$data.'/spot_isonoura.json'),'source hash');
    $mixed=fixture('hakuto'); $mixed['updated_at']='2026-12-02 18:05:00';
    file_put_contents($data.'/spot_hakuto.json',ksEncode($mixed));
    rejects(fn()=>ksReadSnapshot($data,$now),'mixed cohort');
    file_put_contents($data.'/spot_hakuto.json',ksEncode(fixture('hakuto')));
    check(count($snap['rows'])===9 && count($snap['missing'])===0,'nine complete spots');
    check($snap['captured_at']==='2026-12-02T10:30:00.000Z','UTC stamp');
    rejects(fn()=>ksStore($inside,$public,$snap),'public output');
    $f=ksStore($archive,$public,$snap); $before=file_get_contents($f); $record=json_decode($before,true,512,JSON_THROW_ON_ERROR);
    check($record['provenance']==='server_cli_candidate','separate provenance');
    check(hash('sha256',ksEncode($record['snapshot']))===$record['snapshot_sha256'],'integrity');
    rejects(fn()=>ksStore($archive,$public,$snap),'overwrite');
    check(file_get_contents($f)===$before,'unchanged bytes');
    check(count(glob($archive.'/*'))===1 && count(glob($archive.'/.tmp-*'))===0,'no residual file');
    unlink($data.'/spot_hakuto.json');
    rejects(fn()=>ksReadSnapshot($data,$now),'missing spot');
    $process=proc_open([PHP_BINARY,__DIR__.'/../scripts/server-forecast-audit-candidate.php'],[1=>['pipe','w'],2=>['pipe','w']],$pipes);
    check(is_resource($process),'CLI launched');
    $stdout=stream_get_contents($pipes[1]);$stderr=stream_get_contents($pipes[2]);fclose($pipes[1]);fclose($pipes[2]);
    check(proc_close($process)===1 && str_contains($stderr,'usage:'),'CLI missing args rejects');
    echo "PASS: window boundaries, data gates, 9 spots, UTC, separate provenance, digest, private path, no-overwrite publish, missing spot\n";
} finally {
    foreach (glob($data.'/*') as $f) unlink($f);
    foreach (glob($archive.'/*') as $f) unlink($f);
    rmdir($inside);rmdir($data);rmdir($archive);rmdir($public);rmdir($root);
}
