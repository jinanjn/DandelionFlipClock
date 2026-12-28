// 校验改造后的农历/节气/时区显示逻辑（在 Node 中抽取页面纯函数运行）
const fs = require('fs');
const html = fs.readFileSync(__dirname + '/../app/assets/clock/index.html', 'utf8');
const m = html.match(/<script>([\s\S]*?)<\/script>/);

function makeEl() {
  return {
    innerHTML: '', textContent: '', style: {}, className: '', offsetWidth: 600, offsetHeight: 120,
    appendChild() {}, removeChild() {},
    getBoundingClientRect() { return { left: 0, top: 0, width: 200, height: 80 }; },
    getElementsByTagName() { return [{ textContent: '1' }]; },
    setAttribute() {}, getAttribute() { return 'tok'; }
  };
}
const cache = {};
let fakeNow = Date.UTC(2026, 1, 17, 16, 0, 0); // 2026-02-18 00:00:00 北京时间

function makeSandbox(utcOffsetMin) {
  const RealDate = Date;
  class MockDate extends RealDate {
    constructor(...args) {
      if (args.length === 0) super(fakeNow);
      else super(...args);
    }
    static now() { return fakeNow; }
    getTimezoneOffset() { return -utcOffsetMin; }
  }
  const sandbox = {
    Date: MockDate,
    navigator: { userAgent: 'Mozilla/5.0 Chrome/33.0.0.0 Safari/537.36' },
    document: {
      documentElement: { className: '' }, body: { appendChild() {}, removeChild() {} },
      getElementById(id) { return cache[id] || (cache[id] = makeEl()); },
      createElement() { return makeEl(); }, addEventListener() {}
    },
    window: { innerWidth: 1280, innerHeight: 800, addEventListener() {} },
    XMLHttpRequest: function () { this.open = () => {}; this.send = () => {}; },
    console: { log() {} },
    setTimeout: () => 1, setInterval: () => 1,
    Math, JSON, isFinite, parseInt, String, Number
  };
  sandbox.window.document = sandbox.document;
  // 在脚本尾部导出内部测试钩子
  let code = m[1].replace(/\}\)\(\);\s*$/, 'window.__test = {dispDate: dispDate, beijingDate: beijingDate, baziLine: baziLine, lunarDayLine: lunarDayLine, lunarInfo: lunarInfo, syncTime: syncTime, setTz: function(v){tzOffsetMin=v;}, setH12: function(v){hour12=v;}, hourOf: hourOf, setNowBase: function(base){baseServer=base;baseLocal=Date.now();synced=true;}};\n})();');
  const vm = require('vm');
  vm.createContext(sandbox);
  vm.runInContext(code, sandbox, { timeout: 3000 });
  return sandbox.window.__test;
}

// 场景1：真实时刻 = 2026-02-17 16:00 UTC（北京时间 2026-02-18 00:00），NTP 基准设为此 UTC
function check(cond, msg) {
  if (!cond) { console.error('FAIL:', msg); process.exit(1); }
  console.log('PASS:', msg);
}

// 固定内部 now() = fakeNow：通过 setNowBase(fakeNow) 让 baseServer 等于 fakeNow
let t = makeSandbox(480);
t.setNowBase(fakeNow);
t.setTz(480);
let s = t.dispDate();
check(s.getUTCHours() === 0 && s.getUTCMinutes() === 0 && s.getUTCFullYear() === 2026 && s.getUTCMonth() === 1 && s.getUTCDate() === 18,
  'Asia/Shanghai 时区时钟显示 2026-02-18 00:00');
check(t.lunarDayLine(t.beijingDate()).indexOf('正月') >= 0 || t.lunarDayLine(t.beijingDate()).indexOf('一') >= 0,
  '2026-02-18 农历计算：' + t.lunarDayLine(t.beijingDate()));
check(t.baziLine(t.beijingDate(), fakeNow).indexOf('丙午年') >= 0,
  '立春后干支年为丙午：' + t.baziLine(t.beijingDate(), fakeNow));

// 2026 春节当天（2月17日）应为农历正月初一（2026 春节是 2月17日）
let t2 = makeSandbox(480);
let cny = Date.UTC(2026, 1, 17, 4, 0, 0); // 北京 2月17日 12:00
t2.setNowBase(cny);
check(t2.lunarDayLine(t2.beijingDate()).indexOf('正月') === 0 || t2.lunarDayLine(t2.beijingDate()).indexOf('一月') >= 0,
  '2026-02-17 春节农历月日：' + t2.lunarDayLine(t2.beijingDate()));

// 立春前（2026-02-04 03:00 北京时间 = 2026-02-03 19:00 UTC）仍为上一年干支 乙巳
let beforeLc = Date.UTC(2026, 1, 3, 19, 0, 0);
t2.setNowBase(beforeLc);
check(t2.baziLine(t2.beijingDate(), beforeLc).indexOf('乙巳年') >= 0,
  '立春前干支年仍为乙巳：' + t2.baziLine(t2.beijingDate(), beforeLc));

// 场景2：设备本地时区为纽约（UTC-5），选择“中国标准时间”后时钟显示北京 00:00，农历一致
let nyTz = makeSandbox(-300);
nyTz.setNowBase(fakeNow);
nyTz.setTz(480);
let s2 = nyTz.dispDate();
check(s2.getUTCHours() === 0 && s2.getUTCDate() === 18, '设备为纽约时区，选北京时间后显示 00:00');
check(nyTz.baziLine(nyTz.beijingDate(), fakeNow) === t.baziLine(t.beijingDate(), fakeNow), '农历干支与设备时区无关');

// 场景3：设备本地时区为纽约，选择“跟随系统”（tzOffsetMin=-300），时钟显示前一天 11:00，农历仍按北京时间
nyTz.setTz(-300);
let s3 = nyTz.dispDate();
check(s3.getUTCHours() === 11 && s3.getUTCDate() === 17, '跟随系统(纽约 UTC-5)显示 2026-02-17 11:00');
check(nyTz.baziLine(nyTz.beijingDate(), fakeNow).indexOf('丙午年') >= 0, '纽约时区下农历仍按北京时间');

console.log('全部历法与时区测试通过。');
