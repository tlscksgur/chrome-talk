const POLL_MS = 10_000;
let fakes = [];
let shown = '';
let busy = false;

// 구글 클래스 이름은 자주 바뀌므로, 제목(h3)이 하나만 들어 있는 가장 큰 상자를 결과 하나로 본다
function results() {
  const blocks = new Set();
  for (const h3 of document.querySelectorAll('#rso a h3')) {
    let el = h3;
    while (el.parentElement.id !== 'rso' && el.parentElement.querySelectorAll('a h3').length === 1) {
      el = el.parentElement;
    }
    blocks.add(el);
  }
  return [...blocks];
}

// closed shadow DOM: 구글 페이지의 스크립트가 대화 내용을 읽지 못하게 한다
function shadowBox(css, ...children) {
  const host = document.createElement('div');
  const style = document.createElement('style');
  style.textContent = css;
  host.attachShadow({ mode: 'closed' }).append(style, ...children);
  return host;
}

function line(className, text) {
  const div = document.createElement('div');
  div.className = className;
  div.textContent = text;
  return div;
}

function fakeResult({ who, time, text }, block) {
  const title = getComputedStyle(block.querySelector('h3'));
  return shadowBox(
    `:host { display: block; margin: 0 0 30px; max-width: 600px; color: ${getComputedStyle(block).color};
       font: 14px/1.58 ${title.fontFamily}; }
     .time { font-size: 12px; }
     .who { color: ${title.color}; font-size: ${title.fontSize}; line-height: 1.3; margin: 2px 0 3px; }
     .text { white-space: pre-line; overflow-wrap: anywhere; opacity: .75; }`,
    line('time', time), line('who', who), line('text', text),
  );
}

function render(messages) {
  const blocks = results();
  const key = JSON.stringify([messages, blocks.length]);
  if (key === shown && fakes.every((f) => f.isConnected)) return;
  shown = key;
  for (const f of fakes) f.remove();
  // 최신 메시지가 맨 위
  fakes = messages.slice(-blocks.length).reverse().map((m, i) => {
    const fake = fakeResult(m, blocks[i]);
    blocks[i].after(fake);
    return fake;
  });
}

async function refresh() {
  if (busy || document.hidden || !results().length) return;
  busy = true;
  try {
    const { messages, error } = await chrome.runtime.sendMessage({ cmd: 'read' });
    render(error ? [{ who: 'chrome-talk', time: '', text: error }] : messages);
  } finally {
    busy = false;
  }
}

function openInput(target) {
  const input = document.createElement('input');
  const status = line('status', '');
  input.setAttribute('aria-label', '카카오톡 답장');
  status.setAttribute('role', 'alert');
  const { color, fontFamily } = getComputedStyle(target);
  const box = shadowBox(
    `:host { display: block; max-width: 600px; margin: -24px 0 24px; }  /* 결과 아래 여백 안으로 */
     input { width: 100%; box-sizing: border-box; padding: 2px 0; border: 0; border-bottom: 1px solid #8884;
       outline: 0; background: none; color: ${color}; font: 14px/1.58 ${fontFamily}; }
     .status { color: ${color}; font: 12px ${fontFamily}; }`,
    input, status,
  );
  target.after(box);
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

document.addEventListener('dblclick', (e) => {
  if (e.target.closest('a, button, input, textarea')) return;
  const target = [...fakes, ...results()].find((b) => b.contains(e.target));
  if (!target) return;
  getSelection().removeAllRanges();
  openInput(target);
});
document.addEventListener('visibilitychange', refresh);
setInterval(refresh, POLL_MS);
refresh();
