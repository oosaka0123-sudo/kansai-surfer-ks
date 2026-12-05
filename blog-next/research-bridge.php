<?php
/**
 * Map one validated morning/evening research handoff into a private KS preview.
 * Network-free: caller supplies read-only research and a recorded Haiku result.
 * This adapter has no deploy, post, or cron path.
 */
declare(strict_types=1);
require_once __DIR__ . '/preview-template.php';

function ks_bridge_preview(array $bundle): array {
    $at=$bundle['scheduled_at'] ?? '';
    if (!is_string($at) || !preg_match('~\A\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})\z~D',$at)) {
        throw new InvalidArgumentException('Expected the exact scheduled timestamp, not an arrival-time guess.');
    }
    $slot=$bundle['slot'] ?? '';
    $when=(new DateTimeImmutable($at))->setTimezone(new DateTimeZone('Asia/Tokyo'));
    if (!in_array($slot,['morning','evening'],true) ||
        ($slot==='morning' && $when->format('H:i')!=='07:30') ||
        ($slot==='evening' && $when->format('H:i')!=='19:30')) {
        throw new InvalidArgumentException('Scheduled time and editorial slot disagree.');
    }
    $day=($slot==='evening'?$when->modify('+1 day'):$when)->format('Y-m-d');
    if (($bundle['target_date']??'')!==$day) {
        throw new InvalidArgumentException('Forecast date is not the date for the scheduled slot.');
    }
    $reply=$bundle['writing']??[];
    if (!is_array($reply) || ($reply['model']??'')!=='claude-haiku-5-5' ||
        ($reply['web_search']??null)!==0 || ($reply['stop_reason']??'')!=='end_turn' ||
        ($reply['target_date']??'')!==$day) {
        throw new InvalidArgumentException('A completed same-day Haiku 5.5 result without search is required.');
    }
    $opening=ks_next_prose($reply['text']??'');
    if ($opening==='' || mb_strlen($opening,'UTF-8')>220) {
        throw new InvalidArgumentException('Opening is absent or too long for a blog opening.');
    }

    $spots=[];
    $protected=[]; // Sources are retained only for internal auditing.
    foreach (($bundle['points']??[]) as $p) {
        if (!is_array($p)) {
            throw new InvalidArgumentException('Invalid point record.');
        }
        $kind=$p['kind']??'';
        if (($p['verified']??false)!==true || !in_array($kind,['point-forecast','point-observation'],true) ||
            ($slot==='evening' && $kind!=='point-forecast') || ($p['target_date']??'')!==$day) {
            continue; // Never place a regional value or the wrong time at a beach.
        }
        $url=(string)($p['evidence_uri']??'');
        $host=strtolower((string)parse_url($url,PHP_URL_HOST));
        if (($p['upstream_confirmed']??false)!==true ||
            !is_string($p['upstream']??null) || trim($p['upstream'])==='' ||
            stripos($url.' '.$p['upstream'],'open-meteo')!==false ||
            preg_match('/(^|\.)rss7\.net\z/D',$host)) {
            continue;
        }
        $spots[]=$p;
        $protected[]=['point'=>$p['name']??'', 'evidence_uri'=>$url,'upstream'=>$p['upstream']];
    }
    // Draft prose never receives the evidence URLs, model traces, or numeric region tables.
    $summary=ks_next_prose($bundle['editorial_takeaway']??'');
    if ($summary==='') {
        $summary=$spots ? '確認できた地点だけをお伝えします。' :
          '浜ごとの状況は確認できていないため、サイズや順位は載せていません。';
    }
    $caption=(new DateTimeImmutable($day.'T00:00:00+09:00'))->format('n月j日');
    $kind_title=$slot==='morning'?'朝の波情報':'翌朝の波予報';
    $draft=[
        'title'=>$caption.' '.$kind_title.'｜関西サーファーKS',
        'slug'=>'ks-preview-'.$day.'-'.$slot,
        'date'=>$day,
        'opening'=>$opening,
        'paragraphs'=>[$summary],
        'spots'=>$spots,
        'alert'=>$bundle['alert']??'',
    ];
    return ['draft'=>$draft,'audit_only'=>['target_date'=>$day,'point_count'=>count($spots),'point_sources'=>$protected,'state'=>'preview_only']];
}
