<?php
declare(strict_types=1);

/*
 * 生見専用の同一オリジン降水・降水確率フォールバック (read-only)
 * 固定HTTPSホスト (api.open-meteo.com) / 固定座標 (33.5, 134.3) / JST 3日以上 / 欠損はnull維持
 */

const KS_IKUMI_RAIN_UPSTREAM_URL = 'https://api.open-meteo.com/v1/forecast?latitude=33.5&longitude=134.3&hourly=precipitation,precipitation_probability&timezone=Asia%2FTokyo&forecast_days=4';
const KS_IKUMI_RAIN_LAT = 33.5;
const KS_IKUMI_RAIN_LON = 134.3;
const KS_IKUMI_RAIN_COORD_TOL = 0.2;
const KS_IKUMI_RAIN_CACHE_TTL = 600;
const KS_IKUMI_RAIN_CONNECT_TIMEOUT = 4;
const KS_IKUMI_RAIN_TIMEOUT = 8;
const KS_IKUMI_RAIN_MAX_BYTES = 262144;
const KS_IKUMI_RAIN_MAX_MM = 500.0;

function ks_ikumi_rain_jst(): DateTimeZone {
    return new DateTimeZone('Asia/Tokyo');
}

function ks_ikumi_rain_is_finite_number(mixed $v): bool {
    return (is_int($v) || is_float($v)) && is_finite((float)$v);
}

/**
 * Validate decoded Open-Meteo (or cached) rain payload strictly for Ikumi.
 * Preserves null entries as null and never coerces missing values to 0.
 *
 * @return array<string, mixed>|null
 */
function ks_ikumi_rain_validate(mixed $decoded, DateTimeImmutable $now): ?array {
    if (!is_array($decoded)) {
        return null;
    }

    if (($decoded['timezone'] ?? null) !== 'Asia/Tokyo' || ($decoded['utc_offset_seconds'] ?? null) !== 32400) {
        return null;
    }

    $lat = $decoded['latitude'] ?? null;
    $lon = $decoded['longitude'] ?? null;
    if (!ks_ikumi_rain_is_finite_number($lat) || !ks_ikumi_rain_is_finite_number($lon)) {
        return null;
    }
    if (abs((float)$lat - KS_IKUMI_RAIN_LAT) > KS_IKUMI_RAIN_COORD_TOL
        || abs((float)$lon - KS_IKUMI_RAIN_LON) > KS_IKUMI_RAIN_COORD_TOL) {
        return null;
    }

    $units = $decoded['hourly_units'] ?? null;
    if (!is_array($units)
        || ($units['precipitation'] ?? null) !== 'mm'
        || ($units['precipitation_probability'] ?? null) !== '%') {
        return null;
    }

    $hourly = $decoded['hourly'] ?? null;
    if (!is_array($hourly)) {
        return null;
    }
    $times = $hourly['time'] ?? null;
    $precip = $hourly['precipitation'] ?? null;
    $prob = $hourly['precipitation_probability'] ?? null;
    if (!is_array($times) || !array_is_list($times)
        || !is_array($precip) || !array_is_list($precip)
        || !is_array($prob) || !array_is_list($prob)) {
        return null;
    }

    $count = count($times);
    if ($count < 72 || $count > 240 || count($precip) !== $count || count($prob) !== $count) {
        return null;
    }

    $jst = ks_ikumi_rain_jst();
    $jstToday = $now->setTimezone($jst)->setTime(0, 0, 0);
    $required = [];
    for ($d = 0; $d < 3; $d++) {
        $datePrefix = $jstToday->modify('+' . $d . ' days')->format('Y-m-d');
        for ($h = 0; $h < 24; $h++) {
            $required[sprintf('%sT%02d:00', $datePrefix, $h)] = true;
        }
    }

    $outTimes = [];
    $outPrecip = [];
    $outProb = [];
    $prevTs = null;
    $covered = [];
    $validPrecip3d = 0;
    $validProb3d = 0;

    for ($i = 0; $i < $count; $i++) {
        $t = $times[$i];
        if (!is_string($t) || preg_match('/^\d{4}-\d{2}-\d{2}T\d{2}:00$/D', $t) !== 1) {
            return null;
        }
        $dt = DateTimeImmutable::createFromFormat('!Y-m-d\TH:i', $t, $jst);
        if ($dt === false || $dt->format('Y-m-d\TH:i') !== $t) {
            return null;
        }
        $ts = $dt->getTimestamp();
        if ($prevTs !== null && $ts <= $prevTs) {
            return null;
        }
        $prevTs = $ts;

        $p = $precip[$i];
        if ($p !== null) {
            if (!ks_ikumi_rain_is_finite_number($p) || $p < 0.0 || $p > KS_IKUMI_RAIN_MAX_MM) {
                return null;
            }
            $p = is_int($p) ? $p : (float)$p;
        }

        $pp = $prob[$i];
        if ($pp !== null) {
            if (!ks_ikumi_rain_is_finite_number($pp) || $pp < 0.0 || $pp > 100.0) {
                return null;
            }
            $pp = is_int($pp) ? $pp : (float)$pp;
        }

        $outTimes[] = $t;
        $outPrecip[] = $p;
        $outProb[] = $pp;

        if (isset($required[$t])) {
            $covered[$t] = true;
            if ($p !== null) {
                $validPrecip3d++;
            }
            if ($pp !== null) {
                $validProb3d++;
            }
        }
    }

    if (count($covered) !== 72 || $validPrecip3d === 0 || $validProb3d === 0) {
        return null;
    }

    $fetchedAt = is_string($decoded['fetched_at'] ?? null)
        ? $decoded['fetched_at']
        : $now->setTimezone($jst)->format(DateTimeInterface::ATOM);

    return [
        'spot' => 'ikumi',
        'source' => 'open-meteo',
        'fetched_at' => $fetchedAt,
        'latitude' => (float)$lat,
        'longitude' => (float)$lon,
        'utc_offset_seconds' => 32400,
        'timezone' => 'Asia/Tokyo',
        'hourly_units' => [
            'time' => 'iso8601',
            'precipitation' => 'mm',
            'precipitation_probability' => '%',
        ],
        'hourly' => [
            'time' => $outTimes,
            'precipitation' => $outPrecip,
            'precipitation_probability' => $outProb,
        ],
    ];
}

function ks_ikumi_rain_fetch_upstream(): ?string {
    if (function_exists('curl_init')) {
        $ch = curl_init();
        if ($ch === false) {
            return null;
        }
        $body = '';
        $overflow = false;
        $opts = [
            CURLOPT_URL => KS_IKUMI_RAIN_UPSTREAM_URL,
            CURLOPT_RETURNTRANSFER => false,
            CURLOPT_FOLLOWLOCATION => false,
            CURLOPT_MAXREDIRS => 0,
            CURLOPT_CONNECTTIMEOUT => KS_IKUMI_RAIN_CONNECT_TIMEOUT,
            CURLOPT_TIMEOUT => KS_IKUMI_RAIN_TIMEOUT,
            CURLOPT_SSL_VERIFYPEER => true,
            CURLOPT_SSL_VERIFYHOST => 2,
            CURLOPT_HTTPHEADER => ['Accept: application/json'],
            CURLOPT_USERAGENT => 'KansaiSurferKS-IkumiRain/1.0',
            CURLOPT_WRITEFUNCTION => static function ($ch, string $chunk) use (&$body, &$overflow): int {
                $len = strlen($chunk);
                if (strlen($body) + $len > KS_IKUMI_RAIN_MAX_BYTES) {
                    $overflow = true;
                    return 0;
                }
                $body .= $chunk;
                return $len;
            },
        ];
        if (defined('CURLPROTO_HTTPS')) {
            $opts[CURLOPT_PROTOCOLS] = CURLPROTO_HTTPS;
        }
        curl_setopt_array($ch, $opts);
        $ok = curl_exec($ch);
        $errno = curl_errno($ch);
        $status = (int)curl_getinfo($ch, CURLINFO_RESPONSE_CODE);
        curl_close($ch);
        if ($ok === false || $overflow || $errno !== 0 || $status !== 200 || $body === '') {
            return null;
        }
        return $body;
    }

    $ctx = stream_context_create([
        'http' => [
            'method' => 'GET',
            'timeout' => KS_IKUMI_RAIN_TIMEOUT,
            'follow_location' => 0,
            'max_redirects' => 0,
            'ignore_errors' => true,
            'header' => "Accept: application/json\r\nUser-Agent: KansaiSurferKS-IkumiRain/1.0\r\n",
        ],
        'ssl' => [
            'verify_peer' => true,
            'verify_peer_name' => true,
        ],
    ]);
    $raw = @file_get_contents(KS_IKUMI_RAIN_UPSTREAM_URL, false, $ctx, 0, KS_IKUMI_RAIN_MAX_BYTES + 1);
    $headers = $http_response_header ?? [];
    if (!is_string($raw) || $raw === '' || strlen($raw) > KS_IKUMI_RAIN_MAX_BYTES) {
        return null;
    }
    if (!is_array($headers) || !isset($headers[0]) || preg_match('/^HTTP\/\S+\s+200\b/', (string)$headers[0]) !== 1) {
        return null;
    }
    return $raw;
}

/**
 * @return array<string, mixed>|null
 */
function ks_ikumi_rain_read_fresh_cache(string $cacheFile, DateTimeImmutable $now, int $ttl): ?array {
    if (!is_file($cacheFile) || is_link($cacheFile)) {
        return null;
    }
    $raw = @file_get_contents($cacheFile, false, null, 0, KS_IKUMI_RAIN_MAX_BYTES + 1);
    if (!is_string($raw) || $raw === '' || strlen($raw) > KS_IKUMI_RAIN_MAX_BYTES) {
        return null;
    }
    try {
        $decoded = json_decode($raw, true, 16, JSON_THROW_ON_ERROR);
    } catch (Throwable) {
        return null;
    }
    if (!is_array($decoded) || !is_string($decoded['fetched_at'] ?? null)) {
        return null;
    }
    try {
        $fetchedAt = new DateTimeImmutable($decoded['fetched_at']);
    } catch (Throwable) {
        return null;
    }
    $age = $now->getTimestamp() - $fetchedAt->getTimestamp();
    if ($age < -60 || $age >= $ttl) {
        return null;
    }
    return ks_ikumi_rain_validate($decoded, $now);
}

function ks_ikumi_rain_write_cache(string $cacheFile, string $json): bool {
    $dir = dirname($cacheFile);
    if (!is_dir($dir) || !is_writable($dir)) {
        return false;
    }
    try {
        $suffix = bin2hex(random_bytes(8));
    } catch (Throwable) {
        $suffix = str_replace('.', '', uniqid('', true));
    }
    $tmp = $cacheFile . '.tmp.' . $suffix;
    $fp = @fopen($tmp, 'xb');
    if ($fp === false) {
        return false;
    }
    $ok = false;
    try {
        @chmod($tmp, 0600);
        if (fwrite($fp, $json) === strlen($json) && fflush($fp)) {
            $ok = true;
        }
    } finally {
        fclose($fp);
    }
    if (!$ok || !@rename($tmp, $cacheFile)) {
        @unlink($tmp);
        return false;
    }
    return true;
}

function ks_ikumi_rain_encode(array $payload): ?string {
    try {
        return json_encode($payload, JSON_THROW_ON_ERROR | JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE);
    } catch (Throwable) {
        return null;
    }
}

/**
 * Serve Ikumi rain forecast JSON with short-lived cache and flock singleflight control.
 *
 * @param callable|null $fetcher Optional upstream fetcher returning raw JSON string or null (for tests).
 * @return array{status:int, body:string, cache:string}
 */
function ks_ikumi_rain_serve(
    ?callable $fetcher = null,
    ?string $cacheDir = null,
    ?DateTimeImmutable $now = null,
    int $ttl = KS_IKUMI_RAIN_CACHE_TTL
): array {
    $now = $now ?? new DateTimeImmutable('now', ks_ikumi_rain_jst());
    $fetcher = $fetcher ?? 'ks_ikumi_rain_fetch_upstream';
    $dir = $cacheDir ?? sys_get_temp_dir();
    $key = substr(hash('sha256', __FILE__), 0, 12);
    $cacheFile = rtrim($dir, DIRECTORY_SEPARATOR) . DIRECTORY_SEPARATOR . 'ks-ikumi-rain-' . $key . '.json';
    $lockFile = rtrim($dir, DIRECTORY_SEPARATOR) . DIRECTORY_SEPARATOR . 'ks-ikumi-rain-' . $key . '.lock';

    $cached = ks_ikumi_rain_read_fresh_cache($cacheFile, $now, $ttl);
    if ($cached !== null) {
        $encoded = ks_ikumi_rain_encode($cached);
        if ($encoded !== null) {
            return ['status' => 200, 'body' => $encoded, 'cache' => 'hit'];
        }
    }

    $lockFp = (is_dir($dir) && is_writable($dir)) ? @fopen($lockFile, 'cb') : false;
    $locked = false;
    if ($lockFp !== false) {
        $locked = flock($lockFp, LOCK_EX);
    }

    try {
        if ($locked) {
            $cached = ks_ikumi_rain_read_fresh_cache($cacheFile, $now, $ttl);
            if ($cached !== null) {
                $encoded = ks_ikumi_rain_encode($cached);
                if ($encoded !== null) {
                    return ['status' => 200, 'body' => $encoded, 'cache' => 'hit-after-lock'];
                }
            }
        }

        $raw = $fetcher();
        if (!is_string($raw) || $raw === '' || strlen($raw) > KS_IKUMI_RAIN_MAX_BYTES) {
            return ['status' => 503, 'body' => '{"error":"rain_unavailable"}', 'cache' => 'error'];
        }

        try {
            $decoded = json_decode($raw, true, 16, JSON_THROW_ON_ERROR);
        } catch (Throwable) {
            return ['status' => 503, 'body' => '{"error":"rain_unavailable"}', 'cache' => 'error'];
        }

        // Ignore any fetched_at coming from upstream; stamp server fetch time.
        if (is_array($decoded)) {
            unset($decoded['fetched_at']);
        }
        $validated = ks_ikumi_rain_validate($decoded, $now);
        if ($validated === null) {
            return ['status' => 503, 'body' => '{"error":"rain_unavailable"}', 'cache' => 'error'];
        }

        $encoded = ks_ikumi_rain_encode($validated);
        if ($encoded === null) {
            return ['status' => 503, 'body' => '{"error":"rain_unavailable"}', 'cache' => 'error'];
        }

        ks_ikumi_rain_write_cache($cacheFile, $encoded);
        return ['status' => 200, 'body' => $encoded, 'cache' => 'miss'];
    } finally {
        if ($locked && is_resource($lockFp)) {
            flock($lockFp, LOCK_UN);
        }
        if (is_resource($lockFp)) {
            fclose($lockFp);
        }
    }
}

function ks_ikumi_rain_handle_http(): void {
    header('Content-Type: application/json; charset=utf-8');
    header('X-Content-Type-Options: nosniff');
    header('X-Robots-Tag: noindex, nofollow');
    header('Cache-Control: no-store');

    $method = strtoupper((string)($_SERVER['REQUEST_METHOD'] ?? 'GET'));
    if ($method !== 'GET' && $method !== 'HEAD') {
        header('Allow: GET, HEAD');
        http_response_code(405);
        echo '{"error":"method_not_allowed"}';
        return;
    }

    $result = ks_ikumi_rain_serve();
    http_response_code($result['status']);
    if ($method === 'HEAD') {
        return;
    }
    echo $result['body'];
}

if (PHP_SAPI !== 'cli' && !defined('KS_IKUMI_RAIN_NO_AUTO_RUN')) {
    ks_ikumi_rain_handle_http();
}
