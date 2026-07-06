/**
 * 社外アポ判定ロジック（Python 版 src/gijiroku/classifier.py の移植）。
 *
 * 例（すべてタイトルに「社外」を含む）:
 *   <社外>ALTEX ASIA株式会社様_初回商談
 *   【社外】LINEヤフー株式会社_持田様
 *   確定<社外>辰馬酒造　大西様
 *
 * 主シグナルはタイトルの「社外」。加えて社外ドメインのゲスト有無（最も確実）、
 * 会社名接尾辞・敬称・商談語などの補助ヒューリスティックで「推定」も拾う。
 */

var STRONG_KEYWORDS = ['社外'];

var COMPANY_MARKERS = [
  '株式会社', '有限会社', '合同会社', '合資会社', '合名会社',
  '一般社団法人', '公益社団法人', '一般財団法人', '特定非営利活動法人',
  '医療法人', '学校法人',
  'co.,ltd', 'co., ltd', 'inc.', 'inc ', 'ltd.', 'corp.', 'k.k.'
];

var MEETING_WORDS = [
  '商談', 'アポ', '打ち合わせ', '打合せ', '打合わせ',
  '面談', '訪問', '会食', 'ヒアリング', 'キックオフ', 'mtg', 'meeting'
];

var HONORIFICS = ['様'];

var DEFAULT_NEGATIVE_KEYWORDS = ['社内', '1on1', '1on 1', '定例', '全社', '部会', 'ランチ'];

var DEFAULT_SCORE_THRESHOLD = 3;

/** 全角/半角・大文字小文字を吸収した比較用文字列。 */
function normalize_(text) {
  if (!text) return '';
  return text.normalize('NFKC').toLowerCase();
}

function emailDomain_(email) {
  if (!email || email.indexOf('@') < 0) return '';
  return email.split('@').pop().trim().toLowerCase();
}

function isExternalDomain_(domain, companyDomains) {
  if (!domain) return false;
  for (var i = 0; i < companyDomains.length; i++) {
    var c = companyDomains[i];
    if (domain === c || domain.slice(-(c.length + 1)) === '.' + c) return false;
  }
  return true;
}

/**
 * 予定 1 件を判定する。
 * @param {string} title タイトル
 * @param {string[]} attendeeEmails 参加者メール
 * @param {string} organizerEmail 主催者メール
 * @param {Object} cfg { companyDomains, strongKeywords, negativeKeywords, scoreThreshold }
 * @return {Object} { isExternal, confidence, score, reasons, externalDomains }
 */
function classify_(title, attendeeEmails, organizerEmail, cfg) {
  cfg = cfg || {};
  var companyDomains = cfg.companyDomains || [];
  var strongKeywords = cfg.strongKeywords || STRONG_KEYWORDS;
  var negativeKeywords = cfg.negativeKeywords || DEFAULT_NEGATIVE_KEYWORDS;
  var scoreThreshold = cfg.scoreThreshold || DEFAULT_SCORE_THRESHOLD;

  var normTitle = normalize_(title);
  var reasons = [];
  var score = 0;

  // 強シグナル: タイトルの「社外」等
  var strongHit = false;
  for (var i = 0; i < strongKeywords.length; i++) {
    if (normTitle.indexOf(normalize_(strongKeywords[i])) >= 0) {
      reasons.push('タイトルに『' + strongKeywords[i] + '』を含む');
      strongHit = true;
    }
  }

  // 強シグナル: 社外ドメインのゲスト
  var externalDomains = [];
  if (companyDomains.length) {
    var emails = (attendeeEmails || []).slice();
    if (organizerEmail) emails.push(organizerEmail);
    for (var j = 0; j < emails.length; j++) {
      var d = emailDomain_(emails[j]);
      if (isExternalDomain_(d, companyDomains)) externalDomains.push(d);
    }
  }
  externalDomains = dedupeSorted_(externalDomains);
  if (externalDomains.length) {
    reasons.push('社外ドメインの参加者: ' + externalDomains.join(', '));
  }

  if (strongHit || externalDomains.length) {
    return {
      isExternal: true, confidence: 'confirmed', score: 100,
      reasons: reasons, externalDomains: externalDomains
    };
  }

  // 社内を示唆する語があれば除外
  for (var k = 0; k < negativeKeywords.length; k++) {
    if (normTitle.indexOf(normalize_(negativeKeywords[k])) >= 0) {
      return {
        isExternal: false, confidence: 'none', score: 0,
        reasons: ['社内を示唆する『' + negativeKeywords[k] + '』を含む'], externalDomains: []
      };
    }
  }

  // 弱シグナルの合算（推定）
  for (var m = 0; m < COMPANY_MARKERS.length; m++) {
    if (normTitle.indexOf(normalize_(COMPANY_MARKERS[m])) >= 0) {
      score += 2; reasons.push('会社名接尾辞『' + COMPANY_MARKERS[m] + '』'); break;
    }
  }
  for (var n = 0; n < MEETING_WORDS.length; n++) {
    if (normTitle.indexOf(normalize_(MEETING_WORDS[n])) >= 0) {
      score += 1; reasons.push('商談語『' + MEETING_WORDS[n] + '』'); break;
    }
  }
  for (var p = 0; p < HONORIFICS.length; p++) {
    if ((title || '').indexOf(HONORIFICS[p]) >= 0) {
      score += 1; reasons.push('敬称『' + HONORIFICS[p] + '』'); break;
    }
  }

  if (score >= scoreThreshold) {
    return {
      isExternal: true, confidence: 'estimated', score: score,
      reasons: reasons, externalDomains: []
    };
  }
  return {
    isExternal: false, confidence: 'none', score: score,
    reasons: reasons, externalDomains: []
  };
}

function dedupeSorted_(arr) {
  var seen = {};
  var out = [];
  for (var i = 0; i < arr.length; i++) {
    if (arr[i] && !seen[arr[i]]) { seen[arr[i]] = true; out.push(arr[i]); }
  }
  out.sort();
  return out;
}

// node での単体テスト用エクスポート（GAS 実行時は typeof module === 'undefined'）。
if (typeof module !== 'undefined' && module.exports) {
  module.exports = { classify_: classify_, normalize_: normalize_, emailDomain_: emailDomain_ };
}
