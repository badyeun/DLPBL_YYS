const els = {
  scroller: document.getElementById('chatScroller'),
  list: document.getElementById('messageList'),
  loader: document.getElementById('olderLoader'),
  form: document.getElementById('messageForm'),
  draft: document.getElementById('draftInput'),
  imageInput: document.getElementById('imageInput'),
  imagePreview: document.getElementById('imagePreview'),
  sender: document.getElementById('senderSelect'),
  debounceMs: document.getElementById('debounceMs'),
  recommendK: document.getElementById('recommendK'),
  panel: document.getElementById('recommendPanel'),
  recommendTitle: document.getElementById('recommendTitle'),
  recommendMeta: document.getElementById('recommendMeta'),
  factList: document.getElementById('factList'),
  personList: document.getElementById('personList'),
  contextList: document.getElementById('contextList'),
  serverStatus: document.getElementById('serverStatus'),
  refreshBtn: document.getElementById('refreshBtn'),
};

let nextCursor = null;
let hasMore = false;
let loadingOlder = false;
let selectedImage = null;
let debounceTimer = null;
let recommendationAbort = null;

function senderProfile(senderId) {
  if (senderId === 'user_b') return { id: 'user_b', display_name: '상대', role: 'remote' };
  return { id: 'user_a', display_name: '나', role: 'local' };
}

function formatTime(iso) {
  try {
    return new Intl.DateTimeFormat('ko-KR', { hour: '2-digit', minute: '2-digit' }).format(new Date(iso));
  } catch {
    return '';
  }
}

function messageNode(message) {
  const mine = message.sender?.role === 'local';
  const row = document.createElement('div');
  row.className = `message-row ${mine ? 'mine' : 'theirs'}`;
  row.dataset.id = message.id;

  const avatar = document.createElement('div');
  avatar.className = 'avatar';
  avatar.textContent = mine ? '🙂' : '🧡';

  const stack = document.createElement('div');
  if (!mine) {
    const sender = document.createElement('div');
    sender.className = 'sender';
    sender.textContent = message.sender?.display_name || '상대';
    stack.appendChild(sender);
  }

  const bubbleLine = document.createElement('div');
  bubbleLine.className = 'bubble-line';

  const time = document.createElement('span');
  time.className = 'time';
  time.textContent = formatTime(message.created_at);

  const bubble = document.createElement('div');
  bubble.className = 'bubble';
  const text = document.createElement('div');
  text.textContent = message.content?.text || '';
  bubble.appendChild(text);

  const image = message.content?.image;
  if (image?.url) {
    const img = document.createElement('img');
    img.src = image.url;
    img.alt = image.original_name || '첨부 이미지';
    bubble.appendChild(img);
  }

  if (mine) {
    bubbleLine.appendChild(time);
    bubbleLine.appendChild(bubble);
  } else {
    bubbleLine.appendChild(bubble);
    bubbleLine.appendChild(time);
  }
  stack.appendChild(bubbleLine);

  if (mine) {
    row.appendChild(stack);
  } else {
    row.appendChild(avatar);
    row.appendChild(stack);
  }
  return row;
}

function appendMessages(messages) {
  const frag = document.createDocumentFragment();
  for (const message of messages) frag.appendChild(messageNode(message));
  els.list.appendChild(frag);
}

function prependMessages(messages) {
  const beforeHeight = els.scroller.scrollHeight;
  const frag = document.createDocumentFragment();
  for (const message of messages) frag.appendChild(messageNode(message));
  els.list.prepend(frag);
  const afterHeight = els.scroller.scrollHeight;
  els.scroller.scrollTop += afterHeight - beforeHeight;
}

async function loadMessages({ older = false } = {}) {
  if (older && (!hasMore || loadingOlder)) return;
  loadingOlder = older;
  els.loader.classList.toggle('hidden', !older);
  const params = new URLSearchParams({ limit: '30' });
  if (older && nextCursor) {
    params.set('before_date', nextCursor.before_date);
    params.set('before_index', String(nextCursor.before_index));
  }
  const res = await fetch(`/api/messages?${params}`);
  const data = await res.json();
  if (!data.ok) throw new Error(data.detail || data.error || 'message load failed');
  nextCursor = data.pagination.next_cursor;
  hasMore = data.pagination.has_more;
  if (older) prependMessages(data.messages);
  else {
    els.list.innerHTML = '';
    appendMessages(data.messages);
    requestAnimationFrame(() => { els.scroller.scrollTop = els.scroller.scrollHeight; });
  }
  loadingOlder = false;
  els.loader.classList.add('hidden');
}

function autoresize() {
  els.draft.style.height = 'auto';
  els.draft.style.height = `${Math.min(els.draft.scrollHeight, 86)}px`;
}

function showLoadingRecommendations() {
  els.panel.classList.remove('hidden');
  els.recommendTitle.textContent = '추천 로딩 중...';
  els.recommendMeta.textContent = `k=${els.recommendK.value}`;
  for (const list of [els.factList, els.personList, els.contextList]) {
    list.innerHTML = '<div class="recommend-item">Python 백엔드 호출 중입니다.</div>';
  }
}

function clearRecommendations() {
  els.panel.classList.add('hidden');
  for (const list of [els.factList, els.personList, els.contextList]) list.innerHTML = '';
}

function renderRecommendationList(container, items) {
  container.innerHTML = '';
  for (const item of items || []) {
    const div = document.createElement('div');
    div.className = 'recommend-item';
    div.textContent = item.text;
    div.title = '클릭하면 입력창에 추가됩니다';
    div.addEventListener('click', () => {
      els.draft.value = `${els.draft.value}${els.draft.value.endsWith(' ') || !els.draft.value ? '' : ' '}${item.text}`;
      els.draft.focus();
      autoresize();
      scheduleRecommendations();
    });
    container.appendChild(div);
  }
}

async function fetchRecommendations() {
  const draft = els.draft.value.trim();
  if (!draft) {
    clearRecommendations();
    return;
  }
  showLoadingRecommendations();
  if (recommendationAbort) recommendationAbort.abort();
  recommendationAbort = new AbortController();
  try {
    const res = await fetch('/api/recommendations', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        draft,
        k: Number(els.recommendK.value || 2),
        metadata: {
          requested_at: new Date().toISOString(),
          debounce_ms: Number(els.debounceMs.value || 5000),
        },
      }),
      signal: recommendationAbort.signal,
    });
    const data = await res.json();
    if (!data.ok) throw new Error(data.detail || data.error || 'recommendation failed');
    els.recommendTitle.textContent = '대화 맥락 추천';
    els.recommendMeta.textContent = `k=${data.k}`;
    renderRecommendationList(els.factList, data.recommendations.fact_based);
    renderRecommendationList(els.personList, data.recommendations.person_based);
    renderRecommendationList(els.contextList, data.recommendations.context_based);
  } catch (err) {
    if (err.name === 'AbortError') return;
    els.recommendTitle.textContent = '추천 호출 실패';
    els.recommendMeta.textContent = '';
    const msg = `<div class="recommend-item recommend-error">${err.message}</div>`;
    els.factList.innerHTML = msg;
    els.personList.innerHTML = msg;
    els.contextList.innerHTML = msg;
  }
}

function scheduleRecommendations() {
  if (debounceTimer) clearTimeout(debounceTimer);
  if (!els.draft.value.trim()) {
    clearRecommendations();
    return;
  }
  els.panel.classList.remove('hidden');
  els.recommendTitle.textContent = '입력 대기 중...';
  els.recommendMeta.textContent = `${Number(els.debounceMs.value || 5000)}ms 후 호출`;
  for (const list of [els.factList, els.personList, els.contextList]) {
    list.innerHTML = '<div class="recommend-item">입력이 멈추면 추천을 가져옵니다.</div>';
  }
  debounceTimer = setTimeout(fetchRecommendations, Number(els.debounceMs.value || 5000));
}

function fileToDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
}

els.imageInput.addEventListener('change', async () => {
  const file = els.imageInput.files?.[0];
  if (!file) {
    selectedImage = null;
    els.imagePreview.classList.add('hidden');
    return;
  }
  const dataUrl = await fileToDataUrl(file);
  selectedImage = { name: file.name, data_url: dataUrl };
  els.imagePreview.textContent = `이미지 첨부: ${file.name}`;
  els.imagePreview.classList.remove('hidden');
});

els.draft.addEventListener('input', () => {
  autoresize();
  scheduleRecommendations();
});
els.debounceMs.addEventListener('change', scheduleRecommendations);
els.recommendK.addEventListener('change', scheduleRecommendations);

els.form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const text = els.draft.value.trim();
  if (!text && !selectedImage) return;
  const sender = senderProfile(els.sender.value);
  const res = await fetch('/api/messages', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      text,
      image: selectedImage,
      sender,
      client_created_at: new Date().toISOString(),
    }),
  });
  const data = await res.json();
  if (!data.ok) {
    alert(`전송 실패: ${data.detail || data.error}`);
    return;
  }
  appendMessages([data.message]);
  els.scroller.scrollTop = els.scroller.scrollHeight;
  els.draft.value = '';
  autoresize();
  selectedImage = null;
  els.imageInput.value = '';
  els.imagePreview.classList.add('hidden');
  clearRecommendations();
});

els.scroller.addEventListener('scroll', () => {
  if (els.scroller.scrollTop < 80) loadMessages({ older: true }).catch(console.error);
});

els.refreshBtn.addEventListener('click', () => loadMessages().catch(console.error));

async function checkHealth() {
  try {
    const res = await fetch('/api/health');
    const data = await res.json();
    els.serverStatus.textContent = data.ok ? `연결됨 · ${data.python_backend_url}` : '서버 오류';
  } catch {
    els.serverStatus.textContent = '서버 연결 실패';
  }
}

checkHealth();
loadMessages().catch(err => {
  els.serverStatus.textContent = `로드 실패: ${err.message}`;
});
