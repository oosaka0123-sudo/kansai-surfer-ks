/**
 * 関西サーファーKS: Gmail の【KSリサーチ】メールを GitHub に取り込む。
 *
 * - 自分（このスクリプトを動かす Google アカウント）が送った、件名が
 *   「【KSリサーチ】YYYY-MM-DD」のメールだけを読む（他人からのメールは無視）。
 * - 本文を GitHub の ks-research-inbox ブランチに
 *   ks-daily-blog/inbox/YYYY-MM-DD.md として保存する（main には書かない）。
 * - 保存したら GitHub Actions に「届いた」と知らせ、記事の下書き作りを始めさせる。
 * - 取り込んだスレッドには「KSリサーチ取込済」ラベルを付ける。
 *
 * 必要なスクリプト プロパティ（プロジェクトの設定 > スクリプト プロパティ）:
 *   GITHUB_TOKEN   kansai-surfer-ks だけに Contents: Read and write を付けたトークン（必須）
 *   GITHUB_REPO    省略時 oosaka0123-sudo/kansai-surfer-ks
 *   INBOX_BRANCH   省略時 ks-research-inbox
 *   ALLOWED_SENDERS 省略時 このアカウント自身のアドレス（カンマ区切りで追加可）
 *
 * 初回だけ ksResearchInstallTrigger を実行すると、15分ごとの自動実行が入る。
 */

var KS = {
  SUBJECT: '【KSリサーチ】',
  LABEL: 'KSリサーチ取込済',
  INBOX_DIR: 'ks-daily-blog/inbox',
  MAX_CHARS: 60000,
  EVENT: 'ks-research-received'
};

function ksConfig_() {
  var p = PropertiesService.getScriptProperties();
  var token = p.getProperty('GITHUB_TOKEN');
  if (!token) throw new Error('スクリプト プロパティ GITHUB_TOKEN がありません');
  var me = Session.getEffectiveUser().getEmail().toLowerCase();
  var allowed = (p.getProperty('ALLOWED_SENDERS') || me).split(',')
    .map(function (s) { return s.trim().toLowerCase(); })
    .filter(function (s) { return s; });
  return {
    token: token,
    repo: p.getProperty('GITHUB_REPO') || 'oosaka0123-sudo/kansai-surfer-ks',
    branch: p.getProperty('INBOX_BRANCH') || 'ks-research-inbox',
    allowed: allowed
  };
}

/** 15分ごとに呼ばれる本体。 */
function ksResearchImport() {
  var cfg = ksConfig_();
  var label = GmailApp.getUserLabelByName(KS.LABEL) || GmailApp.createLabel(KS.LABEL);
  var query = 'subject:"' + KS.SUBJECT + '" newer_than:3d -label:' + KS.LABEL.replace(/\s/g, '-');
  var threads = GmailApp.search(query, 0, 10);
  threads.forEach(function (thread) {
    var imported = false;
    thread.getMessages().forEach(function (msg) {
      var m = /【KSリサーチ】\s*(\d{4}-\d{2}-\d{2})/.exec(msg.getSubject());
      if (!m) return;
      var from = ksAddress_(msg.getFrom());
      if (cfg.allowed.indexOf(from) < 0) {
        console.warn('許可していない送り主のため無視: ' + m[1]);
        return;
      }
      var body = msg.getPlainBody();
      if (!body || body.length > KS.MAX_CHARS) {
        console.warn('本文が空か長すぎるため無視: ' + m[1]);
        return;
      }
      ksSaveResearch_(cfg, m[1], body);
      imported = true;
    });
    if (imported) thread.addLabel(label);
  });
}

function ksAddress_(from) {
  var m = /<([^>]+)>/.exec(from);
  return (m ? m[1] : from).trim().toLowerCase();
}

function ksGithub_(cfg, method, path, payload) {
  var options = {
    method: method,
    muteHttpExceptions: true,
    headers: {
      Authorization: 'Bearer ' + cfg.token,
      Accept: 'application/vnd.github+json',
      'X-GitHub-Api-Version': '2022-11-28'
    }
  };
  if (payload) {
    options.contentType = 'application/json';
    options.payload = JSON.stringify(payload);
  }
  var res = UrlFetchApp.fetch('https://api.github.com/repos/' + cfg.repo + path, options);
  var code = res.getResponseCode();
  var text = res.getContentText();
  return { code: code, json: text ? JSON.parse(text) : null };
}

function ksEnsureBranch_(cfg) {
  var ref = ksGithub_(cfg, 'get', '/git/ref/heads/' + cfg.branch);
  if (ref.code === 200) return;
  if (ref.code !== 404) throw new Error('ブランチ確認に失敗: HTTP ' + ref.code);
  var repo = ksGithub_(cfg, 'get', '');
  var base = ksGithub_(cfg, 'get', '/git/ref/heads/' + repo.json.default_branch);
  if (base.code !== 200) throw new Error('main の確認に失敗: HTTP ' + base.code);
  var made = ksGithub_(cfg, 'post', '/git/refs', {
    ref: 'refs/heads/' + cfg.branch, sha: base.json.object.sha
  });
  if (made.code !== 201) throw new Error('ブランチ作成に失敗: HTTP ' + made.code);
}

function ksSaveResearch_(cfg, day, body) {
  ksEnsureBranch_(cfg);
  var path = KS.INBOX_DIR + '/' + day + '.md';
  var encoded = Utilities.base64Encode(body, Utilities.Charset.UTF_8);
  var current = ksGithub_(cfg, 'get', '/contents/' + path + '?ref=' + encodeURIComponent(cfg.branch));
  var payload = { message: 'KSリサーチ取込 ' + day, content: encoded, branch: cfg.branch };
  if (current.code === 200) {
    if ((current.json.content || '').replace(/\n/g, '') === encoded) {
      console.log('同じ内容が保存済み: ' + day);
      return;
    }
    payload.sha = current.json.sha;
  } else if (current.code !== 404) {
    throw new Error('保存先の確認に失敗: HTTP ' + current.code);
  }
  var put = ksGithub_(cfg, 'put', '/contents/' + path, payload);
  if (put.code !== 200 && put.code !== 201) throw new Error('GitHub への保存に失敗: HTTP ' + put.code);
  var sent = ksGithub_(cfg, 'post', '/dispatches', {
    event_type: KS.EVENT, client_payload: { date: day }
  });
  if (sent.code !== 204) throw new Error('下書き作成の合図に失敗: HTTP ' + sent.code);
  console.log('取り込み完了: ' + day);
}

/** 初回に1回だけ手で実行する。15分ごとの自動実行を1つだけ入れる。 */
function ksResearchInstallTrigger() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'ksResearchImport') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('ksResearchImport').timeBased().everyMinutes(15).create();
  console.log('15分ごとの自動実行を設定しました');
}
