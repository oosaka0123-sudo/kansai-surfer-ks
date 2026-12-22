<?php
declare(strict_types=1);

require __DIR__ . '/../ikumi-hourly/rain.php';

$failures = 0;
function ks_assert(bool $cond, string $msg): void {
    global $failures;
    if (!$cond) {
        fwrite(STDERR, "FAIL: {$msg}\n");
        $failures++;
    }
}

function make_valid_payload(string $startDate = '2026-12-22', int $days = 4): array {
    $jst = new DateTimeZone('Asia/Tokyo');
    $base = new DateTimeImmutable($startDate . ' 00:00:00', $jst);
    $times = [];
    $precip = [];
    $prob = [];
    for ($h = 0; $h < $days * 24; $h++) {
        $times[] = $base->modify("+{$h} hours")->format('Y-m-d\TH:i');
        // Tomorrow evening rain (hours 40..43), plus explicit zero and explicit null slots.
        if ($h === 5) {
            $precip[] = null;
            $prob[] = null;
        } elseif ($h >= 40 && $h <= 43) {
            $precip[] = 1.8;
            $prob[] = 80;
        } else {
            $precip[] = 0.0;
            $prob[] = 10;
        }
    }
    return [
        'latitude' => 33.5,
        'longitude' => 134.3125,
        'utc_offset_seconds' => 32400,
        'timezone' => 'Asia/Tokyo',
        'hourly_units' => [
            'time' => 'iso8601',
            'precipitation' => 'mm',
            'precipitation_probability' => '%',
        ],
        'hourly' => [
            'time' => $times,
            'precipitation' => $precip,
            'precipitation_probability' => $prob,
        ],
    ];
}

$now = new DateTimeImmutable('2026-12-22T16:10:00+09:00');
$tmpDir = sys_get_temp_dir() . '/ks-ikumi-rain-test-' . bin2hex(random_bytes(6));
mkdir($tmpDir, 0700, true);

try {
    // 1. Static security checks on rain.php
    $source = file_get_contents(__DIR__ . '/../ikumi-hourly/rain.php');
    ks_assert(is_string($source), 'rain.php readable');
    ks_assert(
        str_contains($source, "const KS_IKUMI_RAIN_UPSTREAM_URL = 'https://api.open-meteo.com/v1/forecast?latitude=33.5&longitude=134.3&hourly=precipitation,precipitation_probability&timezone=Asia%2FTokyo&forecast_days=4';"),
        'fixed HTTPS Open-Meteo URL and Ikumi coordinates'
    );
    ks_assert(!preg_match('/\$_(?:GET|POST|REQUEST|COOKIE)\b/', $source), 'no user input superglobals used');
    ks_assert(!str_contains($source, 'CURLOPT_FOLLOWLOCATION => true'), 'redirects disabled');

    // 2. Valid payload normalization and null preservation
    $valid = make_valid_payload();
    $validated = ks_ikumi_rain_validate($valid, $now);
    ks_assert($validated !== null, 'valid 4-day payload passes');
    ks_assert($validated['spot'] === 'ikumi', 'spot fixed to ikumi');
    ks_assert($validated['hourly']['precipitation'][5] === null, 'missing precipitation stays null, never 0');
    ks_assert($validated['hourly']['precipitation_probability'][5] === null, 'missing probability stays null, never 0');
    ks_assert($validated['hourly']['precipitation'][0] === 0.0, 'explicit 0.0 precipitation preserved');
    ks_assert($validated['hourly']['precipitation'][41] === 1.8, 'tomorrow evening rain preserved');
    ks_assert($validated['hourly']['precipitation_probability'][41] === 80, 'tomorrow evening prob preserved');

    // 3. Coordinate validation
    $badLat = $valid;
    $badLat['latitude'] = 34.2;
    ks_assert(ks_ikumi_rain_validate($badLat, $now) === null, 'rejects out-of-range latitude');
    $badLon = $valid;
    $badLon['longitude'] = 135.1;
    ks_assert(ks_ikumi_rain_validate($badLon, $now) === null, 'rejects out-of-range longitude');

    // 4. Timezone and unit validation
    $badTz = $valid;
    $badTz['timezone'] = 'UTC';
    ks_assert(ks_ikumi_rain_validate($badTz, $now) === null, 'rejects non-JST timezone');
    $badOffset = $valid;
    $badOffset['utc_offset_seconds'] = 0;
    ks_assert(ks_ikumi_rain_validate($badOffset, $now) === null, 'rejects non-32400 offset');
    $badUnits = $valid;
    $badUnits['hourly_units']['precipitation'] = 'inch';
    ks_assert(ks_ikumi_rain_validate($badUnits, $now) === null, 'rejects non-mm precipitation unit');

    // 5. JST >= 3 days coverage & time axis integrity
    $short2d = make_valid_payload('2026-12-22', 2);
    ks_assert(ks_ikumi_rain_validate($short2d, $now) === null, 'rejects < 3 days');
    $shifted = make_valid_payload('2026-12-23', 4);
    ks_assert(ks_ikumi_rain_validate($shifted, $now) === null, 'rejects payload missing today JST');
    $dupTime = $valid;
    $dupTime['hourly']['time'][2] = $dupTime['hourly']['time'][1];
    ks_assert(ks_ikumi_rain_validate($dupTime, $now) === null, 'rejects duplicate timestamps');
    $invalidCal = $valid;
    $invalidCal['hourly']['time'][95] = '2026-02-30T23:00';
    ks_assert(ks_ikumi_rain_validate($invalidCal, $now) === null, 'rejects invalid calendar date');

    // 6. Value validation (range, type, all-null)
    $negRain = $valid;
    $negRain['hourly']['precipitation'][10] = -0.1;
    ks_assert(ks_ikumi_rain_validate($negRain, $now) === null, 'rejects negative precipitation');
    $hugeRain = $valid;
    $hugeRain['hourly']['precipitation'][10] = 999.0;
    ks_assert(ks_ikumi_rain_validate($hugeRain, $now) === null, 'rejects excessive precipitation');
    $badProb = $valid;
    $badProb['hourly']['precipitation_probability'][10] = 101;
    ks_assert(ks_ikumi_rain_validate($badProb, $now) === null, 'rejects probability > 100');
    $strVal = $valid;
    $strVal['hourly']['precipitation'][10] = '0';
    ks_assert(ks_ikumi_rain_validate($strVal, $now) === null, 'rejects string precipitation');
    $allNullPrecip = $valid;
    $allNullPrecip['hourly']['precipitation'] = array_fill(0, count($valid['hourly']['time']), null);
    ks_assert(ks_ikumi_rain_validate($allNullPrecip, $now) === null, 'rejects all-null precipitation');
    $allNullProb = $valid;
    $allNullProb['hourly']['precipitation_probability'] = array_fill(0, count($valid['hourly']['time']), null);
    ks_assert(ks_ikumi_rain_validate($allNullProb, $now) === null, 'rejects all-null probability');
    $mismatchLen = $valid;
    array_pop($mismatchLen['hourly']['precipitation']);
    ks_assert(ks_ikumi_rain_validate($mismatchLen, $now) === null, 'rejects array length mismatch');

    // 7. Cache miss -> hit -> TTL expiry -> upstream failure 503
    $calls = 0;
    $okFetcher = static function () use (&$calls, $valid): string {
        $calls++;
        return json_encode($valid, JSON_THROW_ON_ERROR);
    };
    $r1 = ks_ikumi_rain_serve($okFetcher, $tmpDir, $now, 600);
    ks_assert($r1['status'] === 200 && $r1['cache'] === 'miss' && $calls === 1, 'initial fetch is cache miss and returns 200');
    $d1 = json_decode($r1['body'], true, 16, JSON_THROW_ON_ERROR);
    ks_assert($d1['hourly']['precipitation'][5] === null, 'encoded JSON preserves null');

    $r2 = ks_ikumi_rain_serve($okFetcher, $tmpDir, $now->modify('+300 seconds'), 600);
    ks_assert($r2['status'] === 200 && $r2['cache'] === 'hit' && $calls === 1, 'within TTL returns cache hit without upstream fetch');

    $r3 = ks_ikumi_rain_serve($okFetcher, $tmpDir, $now->modify('+601 seconds'), 600);
    ks_assert($r3['status'] === 200 && $r3['cache'] === 'miss' && $calls === 2, 'after TTL expiry refetches upstream');

    $failFetcher = static fn(): ?string => null;
    $r4 = ks_ikumi_rain_serve($failFetcher, $tmpDir, $now->modify('+1300 seconds'), 600);
    ks_assert($r4['status'] === 503 && $r4['body'] === '{"error":"rain_unavailable"}', 'expired cache + upstream outage returns 503');

    $badJsonFetcher = static fn(): string => '<html>429 Too Many Requests</html>';
    $r5 = ks_ikumi_rain_serve($badJsonFetcher, $tmpDir, $now->modify('+1300 seconds'), 600);
    ks_assert($r5['status'] === 503, 'non-JSON upstream response returns 503');

    // Midnight JST rollover: cached 3-day payload written at 23:55 JST no longer covers new day+2 -> refetches
    $rollDir = $tmpDir . '/rollover';
    mkdir($rollDir, 0700, true);
    $threeDayOnly = make_valid_payload('2026-12-22', 3);
    $rollCalls = 0;
    $rollFetcher = static function () use (&$rollCalls, $threeDayOnly, $valid): string {
        $rollCalls++;
        return json_encode($rollCalls === 1 ? $threeDayOnly : make_valid_payload('2026-12-23', 4), JSON_THROW_ON_ERROR);
    };
    $beforeMid = new DateTimeImmutable('2026-12-22T23:55:00+09:00');
    $afterMid = new DateTimeImmutable('2026-12-23T00:01:00+09:00');
    $rm1 = ks_ikumi_rain_serve($rollFetcher, $rollDir, $beforeMid, 600);
    ks_assert($rm1['status'] === 200 && $rollCalls === 1, 'pre-midnight 3-day payload accepted');
    $rm2 = ks_ikumi_rain_serve($rollFetcher, $rollDir, $afterMid, 600);
    ks_assert($rm2['status'] === 200 && $rm2['cache'] === 'miss' && $rollCalls === 2, 'post-midnight JST rollover invalidates short cache and refetches');

    // 8. Real multi-process concurrency control (flock singleflight)
    $concDir = $tmpDir . '/conc';
    mkdir($concDir, 0700, true);
    $workerScript = $concDir . '/worker.php';
    $counterFile = $concDir . '/upstream_calls.txt';
    $payloadJson = json_encode($valid, JSON_THROW_ON_ERROR);
    file_put_contents($workerScript, '<?php
require ' . var_export(realpath(__DIR__ . '/../ikumi-hourly/rain.php'), true) . ';
$now = new DateTimeImmutable("2026-12-22T16:10:00+09:00");
$fetcher = static function (): string {
    usleep(250000);
    file_put_contents(' . var_export($counterFile, true) . ', "1\n", FILE_APPEND | LOCK_EX);
    return ' . var_export($payloadJson, true) . ';
};
$res = ks_ikumi_rain_serve($fetcher, ' . var_export($concDir, true) . ', $now, 600);
echo json_encode(["status" => $res["status"], "cache" => $res["cache"]]);
');
    $p1 = proc_open([PHP_BINARY, $workerScript], [1 => ['pipe', 'w'], 2 => ['pipe', 'w']], $pipes1);
    $p2 = proc_open([PHP_BINARY, $workerScript], [1 => ['pipe', 'w'], 2 => ['pipe', 'w']], $pipes2);
    $out1 = stream_get_contents($pipes1[1]);
    $out2 = stream_get_contents($pipes2[1]);
    fclose($pipes1[1]); fclose($pipes1[2]);
    fclose($pipes2[1]); fclose($pipes2[2]);
    $code1 = proc_close($p1);
    $code2 = proc_close($p2);
    ks_assert($code1 === 0 && $code2 === 0, 'concurrent worker processes exit cleanly');
    $j1 = json_decode($out1, true);
    $j2 = json_decode($out2, true);
    $modes = [$j1['cache'] ?? '', $j2['cache'] ?? ''];
    sort($modes);
    ks_assert(($j1['status'] ?? 0) === 200 && ($j2['status'] ?? 0) === 200, 'both concurrent callers get 200');
    ks_assert($modes === ['hit-after-lock', 'miss'] || $modes === ['hit', 'miss'], 'second concurrent caller reuses locked cache: ' . implode(',', $modes));
    $callLines = is_file($counterFile) ? file($counterFile, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) : [];
    ks_assert(count($callLines) === 1, 'upstream fetched exactly once across concurrent requests');

    // 9. HTTP method enforcement (POST -> 405) via php -S
    $port = random_int(18000, 28000);
    $srv = proc_open(
        [PHP_BINARY, '-S', '127.0.0.1:' . $port, '-t', realpath(__DIR__ . '/..')],
        [1 => ['pipe', 'w'], 2 => ['pipe', 'w']],
        $srvPipes
    );
    try {
        $ready = false;
        for ($i = 0; $i < 40; $i++) {
            $sock = @fsockopen('127.0.0.1', $port, $e1, $e2, 0.1);
            if ($sock) {
                fclose($sock);
                $ready = true;
                break;
            }
            usleep(50000);
        }
        ks_assert($ready, 'php -S test server started');
        $postCtx = stream_context_create([
            'http' => [
                'method' => 'POST',
                'ignore_errors' => true,
                'timeout' => 5,
            ],
        ]);
        $postBody = @file_get_contents("http://127.0.0.1:{$port}/ikumi-hourly/rain.php?url=https://evil.example/", false, $postCtx);
        $respHeaders = $http_response_header ?? [];
        ks_assert(isset($respHeaders[0]) && str_contains($respHeaders[0], '405'), 'POST returns 405 Method Not Allowed');
        ks_assert($postBody === '{"error":"method_not_allowed"}', 'POST returns JSON error');
        $headerBlob = implode("\n", $respHeaders);
        ks_assert(stripos($headerBlob, 'Allow: GET, HEAD') !== false, '405 includes Allow: GET, HEAD');
        ks_assert(stripos($headerBlob, 'Cache-Control: no-store') !== false, 'includes Cache-Control: no-store');
        ks_assert(stripos($headerBlob, 'X-Content-Type-Options: nosniff') !== false, 'includes nosniff header');
    } finally {
        proc_terminate($srv);
        fclose($srvPipes[1]);
        fclose($srvPipes[2]);
        proc_close($srv);
    }
} finally {
    $it = new RecursiveIteratorIterator(
        new RecursiveDirectoryIterator($tmpDir, FilesystemIterator::SKIP_DOTS),
        RecursiveIteratorIterator::CHILD_FIRST
    );
    foreach ($it as $item) {
        $item->isDir() ? @rmdir($item->getPathname()) : @unlink($item->getPathname());
    }
    @rmdir($tmpDir);
}

if ($failures > 0) {
    fwrite(STDERR, "FAILED ({$failures} assertion(s))\n");
    exit(1);
}
echo "PASS: all ikumi-hourly/rain.php contract tests passed\n";
