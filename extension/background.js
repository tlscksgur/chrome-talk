const HOST = 'com.chrome_talk.host';
const IDLE_MS = 60_000;

// 연결된 동안에는 크롬이 서비스 워커를 끄지 않으므로 변수에 둬도 된다
let port;
let idle;
let nextId = 0;
const pending = new Map();

function connect() {
  port = chrome.runtime.connectNative(HOST);
  port.onMessage.addListener((reply) => {
    pending.get(reply.id)?.(reply);
    pending.delete(reply.id);
  });
  port.onDisconnect.addListener(() => {
    const reason = chrome.runtime.lastError?.message ?? '';
    const error = reason.includes('not found')
      ? '연결 프로그램이 없어요. install.bat을 실행하세요'
      : `연결 프로그램이 종료됐어요. ${reason}`;
    finish({ error });
  });
}

function finish(reply) {
  port = undefined;
  for (const resolve of pending.values()) resolve(reply);
  pending.clear();
}

// 호스트가 끝나면서 숨긴 채팅방도 닫는다
function disconnect() {
  port?.disconnect();
  finish({ cancelled: true, error: '연결을 끊었어요' });
}

// 한 번에 하나씩 묻는다. 방을 못 찾은 결과를 저장하기 전에 다음 요청이 나가면 엉뚱한 방이 또 열린다
let queue = Promise.resolve();
function ask(msg) {
  const reply = queue.then(() => askNow(msg));
  queue = reply.catch(() => {});
  return reply;
}

async function askNow(msg) {
  const { room, wrongRoom, off } = await chrome.storage.local.get(['room', 'wrongRoom', 'off']);
  if (off) return { cancelled: true, error: '종료한 상태예요' };
  if (!room) return { error: '툴바의 chrome-talk 아이콘을 눌러 채팅방 이름을 입력하세요' };
  // 이름이 틀리면 검색할 때마다 엉뚱한 방이 열려 읽음 처리되므로 다시 시도하지 않는다
  if (room === wrongRoom) return { error: `'${room}' 채팅방을 찾지 못했어요. 이름을 확인하거나, 카톡에서 그 방을 직접 열어 둔 채 다시 연결하세요` };

  if (!port) connect();
  clearTimeout(idle);
  idle = setTimeout(disconnect, IDLE_MS); // 구글 탭을 안 보고 있다
  const id = nextId++;
  const reply = await new Promise((resolve) => {
    pending.set(id, resolve);
    port.postMessage({ ...msg, id, room });
  });
  if (reply.wrongRoom) await chrome.storage.local.set({ wrongRoom: room });
  return reply;
}

async function start(room) {
  const saved = await chrome.storage.local.get('room');
  if (room !== saved.room) disconnect();
  await chrome.storage.local.set({ room, wrongRoom: null, off: false });
  const { error } = await ask({ cmd: 'read' });
  await chrome.storage.local.set({ connected: Date.now() }); // 열린 구글 탭이 바로 새로 읽는다
  await reviveTab();
  return { error };
}

// 확장프로그램을 설치하거나 새로고침하기 전에 열어 둔 구글 탭에는 content.js가 없어서 다시 불러와야 한다
async function reviveTab() {
  const [tab] = await chrome.tabs.query({ active: true, lastFocusedWindow: true });
  if (!/^https:\/\/www\.google\.(com|co\.kr)\/search/.test(tab?.url)) return;
  try {
    await chrome.tabs.sendMessage(tab.id, 'ping');
  } catch {
    await chrome.tabs.reload(tab.id);
  }
}

chrome.storage.onChanged.addListener(({ off }) => {
  if (off?.newValue) disconnect();
});

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  (async () => sendResponse(await (msg.cmd === 'start' ? start(msg.room) : ask(msg))))();
  return true;
});
