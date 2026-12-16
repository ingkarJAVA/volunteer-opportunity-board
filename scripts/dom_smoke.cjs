// Optional DOM integration test. Run only against a disposable local test database.
// npm install --no-save --package-lock=false jsdom
// Run via: python scripts/run_dom_smoke.py
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM } = require('jsdom');

const base = 'http://127.0.0.1:' + (process.env.SMOKE_PORT || '8000');
const root = path.resolve(__dirname, '..', 'frontend');
const html = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
const api = fs.readFileSync(path.join(root, 'api.js'), 'utf8');
const app = fs.readFileSync(path.join(root, 'app.js'), 'utf8');
const tag = process.env.SMOKE_TAG;
if (!tag) throw new Error('Run this test via scripts/run_dom_smoke.py');
const title = 'Cleanup ' + tag;
const edited = 'Edited ' + title;
const password = 'demo-test-password';
const tokenKey = 'voluntr.access_token';

const wait = async (check, label) => {
  for (let i = 0; i < 200; i++) {
    if (check()) return;
    await new Promise(resolve => setTimeout(resolve, 25));
  }
  throw new Error('Timed out: ' + label);
};

async function makePage(token) {
  const dom = new JSDOM(html, {url: base, runScripts: 'outside-only', pretendToBeVisual: true});
  const w = dom.window;
  // JSDOM does not provide fetch or native modal-dialog methods.
  w.fetch = (target, options) => fetch(new URL(target, base), options);
  w.confirm = () => true;
  w.HTMLDialogElement.prototype.showModal = function () { this.setAttribute('open', ''); };
  w.HTMLDialogElement.prototype.close = function () { this.removeAttribute('open'); };
  if (token) w.sessionStorage.setItem(tokenKey, token);
  const ready = new Promise(resolve => w.document.addEventListener('DOMContentLoaded', resolve, {once:true}));
  w.eval(api + "\n" + app);
  await ready;
  const $ = s => w.document.querySelector(s);
  return {
    w, $, close: () => w.close(),
    click: s => $(s).click(),
    submit: s => $(s).dispatchEvent(new w.Event('submit', {bubbles:true,cancelable:true})),
    set: (s,v) => { $(s).value=v; },
    text: s => $(s).textContent,
    visible: s => !$(s).classList.contains('hidden'),
    token: () => w.sessionStorage.getItem(tokenKey)
  };
}
async function signup(p, role) {
  p.click('#open-auth');
  p.click('#tab-register');
  p.set('#auth-name',role);
  p.set('#auth-role',role);
  p.set('#auth-email',role+'-'+tag+'@example.com');
  p.set('#auth-password',password);
  p.submit('#auth-form');
  await wait(()=>p.text('#auth-title')==='Log in to continue','registration '+role);
  p.set('#auth-password','wrong-password');
  p.submit('#auth-form');
  await wait(()=>p.text('#auth-error').includes('Incorrect'),'invalid credentials');
  p.set('#auth-password',password);
  p.submit('#auth-form');
  await wait(()=>p.visible('#logout'),'login '+role);
  assert.ok(p.token());
}
async function create(p, name) {
  p.click('#new-opportunity');
  p.set('#edit-title',name);
  p.set('#edit-category','Environment '+tag);
  p.set('#edit-location','SDU Campus');
  p.set('#edit-description','Test opportunity');
  p.submit('#editor-form');
  await wait(()=>p.text('#dashboard-content').includes(name),'create '+name);
}
const row = (p,name) => [...p.w.document.querySelectorAll('#dashboard-content tr')].find(r=>r.textContent.includes(name));
async function search(p,name) {
  p.set('#search-input',name);
  p.submit('#filter-form');
  await wait(()=>p.text('#list-status')==='','search');
}
async function main() {
  const owner=await makePage(), student=await makePage();
  let restored;
  try {
    await signup(owner,'organizer');
    await create(owner,title);
    row(owner,title).querySelector('[data-action=edit]').click();
    owner.set('#edit-title',edited);
    owner.submit('#editor-form');
    await wait(()=>row(owner,edited),'edit');
    await create(owner,'Delete '+tag);
    row(owner,'Delete '+tag).querySelector('[data-action=delete]').click();
    await wait(()=>owner.text('#toast')==='Opportunity deleted.','delete');
    assert.equal(await wait(()=>!row(owner,'Delete '+tag),'delete refresh'),undefined);

    await signup(student,'student');
    await search(student,edited);
    const card=student.$('.opportunity-card');
    assert.ok(card.textContent.includes(edited));
    card.querySelector('button').click();
    await wait(()=>student.$('#details-content button')?.textContent==='Apply now','details');
    student.$('#details-content button').click();
    await wait(()=>student.text('#dashboard-content').includes(edited),'apply');
    student.$('.opportunity-card button').click();
    await wait(()=>student.$('#details-content button')?.textContent.includes('Already applied'),'duplicate state');
    assert.ok(student.$('#details-content button').disabled);
    student.$('#details-dialog .close-dialog').click();

    row(owner,edited).querySelector('[data-action=manage]').click();
    await wait(()=>owner.$('[data-action=decide]'),'manage');
    assert.ok(!owner.text('#dashboard-content').includes('Mark completed'));
    [...owner.w.document.querySelectorAll('[data-action=decide]')].find(b=>b.textContent==='Approve').click();
    await wait(()=>owner.text('#dashboard-content').includes('Mark completed'),'approve');
    [...owner.w.document.querySelectorAll('[data-action=decide]')].find(b=>b.textContent==='Mark completed').click();
    await wait(()=>owner.text('#dashboard-content').includes('completed'),'complete');

    restored=await makePage(student.token());
    await wait(()=>restored.visible('#logout'),'restore JWT');
    await wait(()=>restored.text('#dashboard-content').includes('completed'),'persistent completion');
    await search(restored,'missing-'+tag);
    assert.ok(restored.text('#opportunity-grid').includes('No matching opportunities'));

    const fetchReal=restored.w.fetch;
    restored.w.fetch=()=>Promise.reject(new Error('Simulated connection failure'));
    restored.click('#clear-filters');
    await wait(()=>restored.visible('#retry-list'),'error state');
    assert.ok(restored.text('#list-status').includes('Cannot connect'));
    restored.w.fetch=fetchReal;
    restored.click('#retry-list');
    await wait(()=>restored.text('#list-status')==='','retry');
    restored.click('#logout');
    assert.equal(restored.token(),null);
    assert.ok(!restored.visible('#dashboard'));

    const expired=await makePage('not-a-valid-token');
    try {
      await wait(()=>expired.token()===null,'invalid JWT cleanup');
      assert.ok(expired.visible('#open-auth'));
    } finally { expired.close(); }
    console.log('DOM integration passed: registration, login, invalid credentials, CRUD, apply, duplicate state, approve, complete, restored JWT, empty/error/retry, logout.');
  } finally { owner.close(); student.close(); restored?.close(); }
}
main().catch(error=>{ console.error(error); process.exitCode=1; });
