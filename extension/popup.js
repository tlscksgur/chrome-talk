const form = document.querySelector('form');
const connect = document.querySelector('#connect');
const stop = document.querySelector('#stop');
const output = document.querySelector('output');

(async () => {
  const { room = '', off } = await chrome.storage.local.get(['room', 'off']);
  form.room.value = room;
  stop.hidden = !room || off;
})();

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  connect.disabled = true;
  stop.hidden = false;
  output.textContent = '연결하는 중…';
  const { error } = await chrome.runtime.sendMessage({ cmd: 'start', room: form.room.value.trim() });
  output.textContent = error ?? '연결됐어요';
  connect.disabled = false;
});

stop.addEventListener('click', async () => {
  await chrome.storage.local.set({ off: true });
  stop.hidden = true;
  output.textContent = '종료했어요';
});
