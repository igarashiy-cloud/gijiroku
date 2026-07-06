/**
 * gijiroku (GAS 版) — 社内メンバーの Google カレンダーから社外アポを抽出。
 *
 * GAS は Google 側で実行されるアカウント自身の権限でカレンダーを読むため、
 * サービスアカウント鍵もドメイン全体委任も不要。
 * 前提: 対象カレンダーが実行アカウントに「予定の詳細をすべて表示」で共有されていること
 * （free/busy 共有だとタイトルが取れず判定できない）。
 *
 * 使い方:
 *   1. 下の CONFIG を編集
 *   2. メニュー or エディタから run() を実行 → スプレッドシートに一覧が書き出される
 *   3. （任意）Web アプリとしてデプロイすると doGet でダッシュボード表示
 */

var CONFIG = {
  // 自社ドメイン（社外ドメイン判定の基準）
  companyDomains: ['uuum.jp'],

  // 対象の指定方法: 'list'（下の targetEmails）/ 'all'（Directory API で全員・要管理者権限＋AdminDirectory有効化）
  targetMode: 'list',
  targetEmails: [
    'sato@uuum.jp',
    'suzuki@uuum.jp',
    'takahashi@uuum.jp'
  ],

  // 取得範囲
  daysBack: 7,
  daysForward: 30,

  // 出力先スプレッドシート（空ならアクティブ／なければ新規作成）
  spreadsheetId: '',
  sheetName: '社外アポ一覧',

  // 判定の上書き（省略可）
  strongKeywords: ['社外'],
  negativeKeywords: DEFAULT_NEGATIVE_KEYWORDS,
  scoreThreshold: DEFAULT_SCORE_THRESHOLD
};

/** スプレッドシートにカスタムメニューを追加。 */
function onOpen() {
  SpreadsheetApp.getUi()
    .createMenu('社外アポ')
    .addItem('いま抽出する', 'run')
    .addToUi();
}

/** メインエントリ: 抽出してスプレッドシートに書き出す。 */
function run() {
  var result = buildAppointments();
  writeToSheet(result.appointments, result.errors);
  Logger.log('%s 件抽出（エラー %s 件）', result.appointments.length, result.errors.length);
  return result;
}

/** 対象カレンダーを走査して社外アポを抽出する。 */
function buildAppointments() {
  var now = new Date();
  var start = new Date(now.getTime() - CONFIG.daysBack * 86400000);
  var end = new Date(now.getTime() + CONFIG.daysForward * 86400000);

  var targets = resolveTargets_();
  var cfg = {
    companyDomains: CONFIG.companyDomains,
    strongKeywords: CONFIG.strongKeywords,
    negativeKeywords: CONFIG.negativeKeywords,
    scoreThreshold: CONFIG.scoreThreshold
  };

  var appointments = [];
  var errors = [];

  for (var i = 0; i < targets.length; i++) {
    var email = targets[i];
    try {
      var cal = CalendarApp.getCalendarById(email);
      if (!cal) {
        errors.push({ user: email, error: 'カレンダーにアクセスできません（未共有の可能性）' });
        continue;
      }
      var events = cal.getEvents(start, end);
      for (var e = 0; e < events.length; e++) {
        var appt = extractFromEvent_(email, events[e], cfg);
        if (appt) appointments.push(appt);
      }
    } catch (err) {
      errors.push({ user: email, error: String(err) });
    }
  }

  appointments.sort(function (a, b) {
    return (a.start < b.start) ? -1 : (a.start > b.start) ? 1 : 0;
  });
  return { appointments: appointments, errors: errors };
}

/** CalendarEvent 1 件を判定し、社外アポなら整形して返す。 */
function extractFromEvent_(owner, event, cfg) {
  var title = event.getTitle() || '';

  var attendees = [];
  var guests = event.getGuestList();
  for (var g = 0; g < guests.length; g++) {
    var em = guests[g].getEmail();
    if (em) attendees.push(em);
  }
  var creators = event.getCreators() || [];
  var organizer = creators.length ? creators[0] : null;

  var r = classify_(title, attendees, organizer, cfg);
  if (!r.isExternal) return null;

  var startVal, endVal;
  if (event.isAllDayEvent()) {
    startVal = Utilities.formatDate(event.getAllDayStartDate(), 'Asia/Tokyo', 'yyyy-MM-dd');
    endVal = Utilities.formatDate(event.getAllDayEndDate(), 'Asia/Tokyo', 'yyyy-MM-dd');
  } else {
    startVal = event.getStartTime().toISOString();
    endVal = event.getEndTime().toISOString();
  }

  return {
    owner: owner,
    title: title,
    start: startVal,
    end: endVal,
    location: event.getLocation() || '',
    confidence: r.confidence,
    reasons: r.reasons,
    external_domains: r.externalDomains,
    attendees: attendees,
    html_link: '',
    event_id: event.getId() || ''
  };
}

/** 対象メール一覧を解決する。 */
function resolveTargets_() {
  if (CONFIG.targetMode === 'all') {
    return listAllUsers_();
  }
  return CONFIG.targetEmails.slice();
}

/**
 * Directory API で組織全員を列挙（要: AdminDirectory 拡張サービス有効化＋管理者権限）。
 * サービス > Admin SDK API を追加してから使う。
 */
function listAllUsers_() {
  var emails = [];
  var pageToken;
  do {
    var resp = AdminDirectory.Users.list({
      customer: 'my_customer',
      maxResults: 500,
      orderBy: 'email',
      query: 'isSuspended=false',
      pageToken: pageToken
    });
    (resp.users || []).forEach(function (u) {
      if (u.primaryEmail) emails.push(u.primaryEmail);
    });
    pageToken = resp.nextPageToken;
  } while (pageToken);
  return emails;
}

/** 抽出結果をスプレッドシートに書き出す。 */
function writeToSheet(appointments, errors) {
  var ss = CONFIG.spreadsheetId
    ? SpreadsheetApp.openById(CONFIG.spreadsheetId)
    : (SpreadsheetApp.getActiveSpreadsheet() || SpreadsheetApp.create('gijiroku 社外アポ'));

  var sheet = ss.getSheetByName(CONFIG.sheetName) || ss.insertSheet(CONFIG.sheetName);
  sheet.clear();

  var headers = ['日時', '終了', '確度', '担当者', 'タイトル', '相手ドメイン', '場所', '判定理由'];
  var rows = [headers];

  appointments.forEach(function (a) {
    rows.push([
      a.start,
      a.end,
      a.confidence === 'confirmed' ? '確定' : '推定',
      a.owner,
      a.title,
      (a.external_domains || []).join(', '),
      a.location,
      (a.reasons || []).join(' / ')
    ]);
  });

  sheet.getRange(1, 1, rows.length, headers.length).setValues(rows);
  sheet.getRange(1, 1, 1, headers.length).setFontWeight('bold');
  sheet.setFrozenRows(1);
  sheet.autoResizeColumns(1, headers.length);

  if (errors && errors.length) {
    var errSheet = ss.getSheetByName('取得エラー') || ss.insertSheet('取得エラー');
    errSheet.clear();
    var errRows = [['対象', 'エラー']].concat(errors.map(function (e) { return [e.user, e.error]; }));
    errSheet.getRange(1, 1, errRows.length, 2).setValues(errRows);
  }
  return ss.getUrl();
}

/** Web アプリ: ダッシュボードを表示する。 */
function doGet() {
  var result = buildAppointments();
  var payload = {
    generated_at: new Date().toISOString(),
    count: result.appointments.length,
    meta: { mode: 'gas', users: resolveTargets_().length },
    errors: result.errors,
    appointments: result.appointments
  };
  var tmpl = HtmlService.createTemplateFromFile('Dashboard');
  tmpl.dataJson = JSON.stringify(payload);
  return tmpl.evaluate()
    .setTitle('社外アポ一覧')
    .addMetaTag('viewport', 'width=device-width, initial-scale=1');
}
