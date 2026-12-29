const form = document.querySelector('form');
const toggle = document.querySelector('#toggle');
const output = document.querySelector('output');
let off = false;

function show(isOff, message = '') {
  off = isOff;
  toggle.textContent = off ? '시작' : '종료';
  output.textContent = message;
}

(async () => {
  const saved = await chrome.storage.local.get(['room', 'off']);
  form.room.value = saved.room ?? '';
  show(Boolean(saved.off));
})();

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  await chrome.storage.local.set({ room: form.room.value.trim(), wrongRoom: null, off: false });
  show(false, '저장했어요');
});

toggle.addEventListener('click', async () => {
  await chrome.storage.local.set({ off: !off });
  show(!off, off ? '시작했어요' : '종료했어요');
});
