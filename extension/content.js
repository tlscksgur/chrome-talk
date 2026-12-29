const POLL_MS = 10_000;
let fakes = [];
let shown = '';
let busy = false;
let again = false;
let off = false;
const inputs = new Set();

// 일반 결과, 하위 링크(표의 한 줄), 동영상의 제목
const TITLE = 'a h3, td h3:has(a), a [role=heading]';

// 구글 클래스 이름은 자주 바뀌므로, 제목이 하나만 들어 있는 가장 큰 상자를 결과 하나로 본다
function results() {
  const blocks = new Set();
  for (const title of document.querySelectorAll(`#rso :is(${TITLE})`)) {
    let el = title;
    while (el.parentElement.id !== 'rso' && el.parentElement.querySelectorAll(TITLE).length === 1) {
      el = el.parentElement;
    }
    // 하위 링크는 대화가 티 나서 빼고, 접혀 있는 결과(너비 0)와 가로로 늘어선 카드도 뺀다
    if (!el.matches('tr') && el.offsetWidth > 400) blocks.add(el);
  }
  return [...blocks].slice(1); // 맨 위 결과는 눈에 잘 띄어서 비워 둔다
}

// closed shadow DOM: 구글 페이지의 스크립트가 대화 내용을 읽지 못하게 한다
function shadowBox(css, ...children) {
  const host = document.createElement('div');
  const style = document.createElement('style');
  style.textContent = `:host { display: block; max-width: 600px; } ${css}`;
  host.attachShadow({ mode: 'closed' }).append(style, ...children);
  return host;
}

function putBelow(target, box) {
  // 일반 결과는 아래 여백이 커서, 그 안으로 끌어올려 설명 글 바로 밑에 붙인다
  box.style.margin = target.parentElement.id === 'rso' ? '-24px 0 24px' : '0 0 8px';
  target.after(box);
}

function line(className, text) {
  const div = document.createElement('div');
  div.className = className;
  div.textContent = text;
  return div;
}

// 큰 제목 없이 결과의 설명 글처럼 작은 글씨로만 보여준다
function fakeLine({ who, time, text }, block) {
  const { fontFamily } = getComputedStyle(block.querySelector(TITLE));
  return shadowBox(
    `div { color: ${getComputedStyle(block).color}; opacity: .65; font: 14px/1.58 ${fontFamily};
       white-space: pre-line; overflow-wrap: anywhere; }`,
    line('', who ? `${time} · ${who} — ${text}` : text),
  );
}

function render(messages) {
  const blocks = results();
  const key = JSON.stringify([messages, blocks.length]);
  if (key === shown && fakes.every((f) => f.isConnected)) return;
  shown = key;
  for (const f of fakes) f.remove();
  fakes = [];
  // 최신 메시지가 맨 아래. 결과보다 메시지가 많으면 남는 것은 마지막에 이어 붙인다
  for (const [i, m] of messages.entries()) {
    const fake = fakeLine(m, blocks[Math.min(i, blocks.length - 1)]);
    putBelow(blocks[i] ?? fakes.at(-1), fake);
    fakes.push(fake);
  }
}

async function refresh() {
  const count = results().length;
  if (off || document.hidden || !count) return;
  if (busy) {
    again = true;
    return;
  }
  busy = true;
  again = false;
  try {
    const { messages, error, cancelled } = await chrome.runtime.sendMessage({ cmd: 'read', count: Math.max(count, 10) });
    if (off || cancelled || again) return;
    render(error ? [{ text: error }] : messages);
  } finally {
    busy = false;
    if (again) refresh();
  }
}

function openInput(target) {
  const input = document.createElement('input');
  const status = line('status', '');
  input.setAttribute('aria-label', '카카오톡 답장');
  status.setAttribute('role', 'alert');
  const { color, fontFamily } = getComputedStyle(target);
  const box = shadowBox(
    `input { width: 100%; box-sizing: border-box; padding: 2px 0; border: 0; border-bottom: 1px solid #8884;
       outline: 0; background: none; color: ${color}; opacity: .5; font: 12px/1.58 ${fontFamily}; }
     .status { color: ${color}; font: 12px ${fontFamily}; }`,
    input, status,
  );
  putBelow(target, box);
  inputs.add(box);
  input.focus();

  for (const type of ['keydown', 'keypress', 'keyup']) {
    input.addEventListener(type, (e) => e.stopPropagation()); // 구글 단축키가 먹지 않게
  }
  input.addEventListener('keydown', async (e) => {
    if (e.key === 'Escape') box.remove();
    // 한글 조합 중의 Enter는 글자 확정이다
    if (e.key !== 'Enter' || e.isComposing || input.readOnly || !input.value.trim()) return;
    input.readOnly = true;
    status.textContent = '';
    try {
      const { error } = await chrome.runtime.sendMessage({ cmd: 'send', text: input.value });
      if (error) throw new Error(error);
      box.remove();
      refresh();
    } catch (err) {
      status.textContent = err.message;
      input.readOnly = false;
    }
  });
}

function closeInputs() {
  for (const box of inputs) box.remove();
  inputs.clear();
}

// 남이 볼 때 바로 숨길 수 있게, 입력칸 밖을 누르면 쓰던 글까지 지운다
document.addEventListener('click', (e) => {
  if (![...inputs].some((box) => box.contains(e.target))) closeInputs();
}, true);
document.addEventListener('dblclick', (e) => {
  if (off || e.target.closest('a, button, input, textarea')) return;
  const target = [...fakes, ...results()].find((b) => b.contains(e.target));
  if (!target) return;
  getSelection().removeAllRanges();
  openInput(target);
});
document.addEventListener('visibilitychange', refresh);
chrome.storage.onChanged.addListener((changes) => {
  if (changes.off) off = changes.off.newValue;
  if (off) for (const f of fakes) f.remove();
  if (off || changes.room) closeInputs(); // 쓰던 답장이 바뀐 채팅방으로 가지 않게
  if (changes.connected) refresh();
});
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => sendResponse()); // 살아 있다는 응답
setInterval(refresh, POLL_MS);
(async () => {
  ({ off = false } = await chrome.storage.local.get('off'));
  refresh();
})();
