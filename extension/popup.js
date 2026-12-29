const form = document.querySelector('form');

(async () => {
  const { room = '' } = await chrome.storage.local.get('room');
  form.room.value = room;
})();

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  await chrome.storage.local.set({ room: form.room.value.trim(), wrongRoom: null });
  form.querySelector('output').textContent = '저장했어요';
});
