// GAS 版 Classifier.gs を node で実行し、Python 版と同じ判定になることを確認する。
// 実行: node gas/classifier.test.js
const { classify_ } = require('./Classifier.gs');

const CFG = { companyDomains: ['uuum.jp'] };
let pass = 0, fail = 0;

function check(name, cond) {
  if (cond) { pass++; }
  else { fail++; console.error('FAIL:', name); }
}

// タイトルに「社外」を含む代表例 → confirmed
[
  '<社外>ALTEX ASIA株式会社様_初回商談',
  '【社外】LINEヤフー株式会社_持田様',
  '確定<社外>辰馬酒造　大西様',
  '〈社外〉A社商談',
  '（社外）B社様',
  '[社外] C社 MTG',
].forEach((t) => {
  const r = classify_(t, [], null, CFG);
  check('confirmed: ' + t, r.isExternal && r.confidence === 'confirmed');
});

// 社外ドメインのゲスト → confirmed
(() => {
  const r = classify_('打ち合わせ', ['taro@uuum.jp', 'guest@partner.co.jp'], null, CFG);
  check('external guest domain', r.isExternal && r.confidence === 'confirmed' &&
    r.externalDomains.indexOf('partner.co.jp') >= 0);
})();

// 社内ドメインのみ → 除外
check('internal only', !classify_('定例MTG', ['a@uuum.jp', 'b@uuum.jp'], null, CFG).isExternal);

// サブドメインは社内扱い
check('subdomain internal', !classify_('打ち合わせ', ['a@mail.uuum.jp'], null, CFG).isExternal);

// 推定: 会社名+様+商談 → estimated
(() => {
  const r = classify_('株式会社サンプル 山田様 商談', [], null, CFG);
  check('estimated', r.isExternal && r.confidence === 'estimated');
})();

// 会社名だけ(score=2)はしきい値未満 → none
check('below threshold', !classify_('株式会社サンプル 資料作成', [], null, CFG).isExternal);

// 社内予定は除外
['社内定例', '1on1 田中さん', '全社ミーティング', 'チームランチ'].forEach((t) => {
  check('internal excluded: ' + t, !classify_(t, [], null, CFG).isExternal);
});

// negative が弱シグナルに勝つ
check('negative beats weak', !classify_('社内向け 株式会社サンプル 説明会', [], null, CFG).isExternal);

// 空・null
check('empty', !classify_('', [], null, CFG).isExternal);
check('null', !classify_(null, [], null, CFG).isExternal);

console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
