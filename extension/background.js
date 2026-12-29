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
      ? '연결 프로그램이 없어요. host/install.py를 실행하세요'
      : `연결 프로그램이 종료됐어요. ${reason}`;
    port = undefined;
    for (const resolve of pending.values()) resolve({ error });
    pending.clear();
  });
}

async function ask(msg) {
  const { room, wrongRoom } = await chrome.storage.local.get(['room', 'wrongRoom']);
  if (!room) return { error: '툴바의 chrome-talk 아이콘을 눌러 채팅방 이름을 입력하세요' };
  // 이름이 틀리면 검색할 때마다 엉뚱한 방이 열려 읽음 처리되므로 다시 시도하지 않는다
  if (room === wrongRoom) return { error: `'${room}'과 이름이 정확히 같은 채팅방이 없어요` };

  if (!port) connect();
  clearTimeout(idle);
  // 구글 탭을 안 보면 호스트를 끝내서 숨긴 채팅방도 닫는다
  idle = setTimeout(() => {
    port?.disconnect();
    port = undefined;
  }, IDLE_MS);
  const id = nextId++;
  const reply = await new Promise((resolve) => {
    pending.set(id, resolve);
    port.postMessage({ ...msg, id, room });
  });
  if (reply.wrongRoom) await chrome.storage.local.set({ wrongRoom: room });
  return reply;
}

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  (async () => sendResponse(await ask(msg)))();
  return true;
});
