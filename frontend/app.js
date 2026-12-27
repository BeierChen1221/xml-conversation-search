const $ = id => document.getElementById(id);
const state = { conversations: [], selected: null, query: '', mode: 'compare', allVersions: false };
let selectionVersion = 0;
let dialogAction = null;
const dateFormat = new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });

async function api(path, method = 'GET', data) {
  const options = { method };
  if (data !== undefined) {
    options.headers = { 'Content-Type': 'application/json' };
    options.body = JSON.stringify(data);
  }
  const response = await fetch('/api' + path, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(typeof body.detail === 'string' ? body.detail : 'Request failed (' + response.status + ').');
  }
  return response.status === 204 ? null : response.json();
}

function el(tag, className = '', text = '') {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = text;
  return node;
}

function highlight(node, text) {
  node.textContent = '';
  if (!state.query) {
    node.textContent = text;
    return;
  }
  // Match literal text; do not treat keywords as regular expressions or HTML.
  const escaped = state.query.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const pattern = new RegExp(escaped, 'gi');
  let last = 0;
  for (const match of text.matchAll(pattern)) {
    node.append(document.createTextNode(text.slice(last, match.index)), el('mark', '', match[0]));
    last = match.index + match[0].length;
  }
  node.append(document.createTextNode(text.slice(last)));
}

function notice(message = '', error = false) {
  $('feedback').replaceChildren();
  if (message) $('feedback').append(el('div', 'notice' + (error ? ' error' : ''), message));
}

async function task(button, work) {
  if (button && button.disabled) return;
  if (button) button.disabled = true;
  notice();
  try { await work(); }
  catch (error) { notice(error.message || 'An unexpected error occurred.', true); }
  finally { if (button) button.disabled = false; }
}

function renderList() {
  $('count').textContent = state.conversations.length;
  const list = $('conversation-list');
  list.replaceChildren();
  if (!state.conversations.length) {
    list.append(el('div', 'empty-list', state.query ? 'No matching conversations.' : 'No conversations yet.'));
  }
  for (const item of state.conversations) {
    const button = el('button', 'conversation-item' + (state.selected?.id === item.id ? ' selected' : ''));
    button.type = 'button';
    if (state.selected?.id === item.id) button.setAttribute('aria-current', 'true');
    const title = el('strong');
    highlight(title, item.title);
    if (item.pinned) title.append(el('span', 'pin-dot', 'PINNED'));
    button.append(title);
    button.append(el('small', '', item.message_count + ' stored messages · ' + dateFormat.format(new Date(item.updated_at))));
    if (state.query && item.snippet) {
      const snippet = el('p', 'snippet');
      highlight(snippet, item.snippet);
      button.append(snippet);
    }
    button.onclick = () => task(button, () => select(item.id));
    list.append(button);
  }
}

function renderStats(data) {
  const stats = $('search-stats');
  stats.hidden = !data;
  stats.replaceChildren();
  if (!data) return;
  stats.append(el('strong', '', data.results.length + ' matching conversation' + (data.results.length === 1 ? '' : 's')));
  for (const [mode, timing] of Object.entries(data.timings_ms)) {
    const row = el('div', 'metric-row');
    row.append(el('span', '', mode === 'indexed' ? 'N-gram index' : 'Full scan'), el('b', '', timing.toFixed(3) + ' ms'));
    stats.append(row);
  }
  if (data.consistent !== null) {
    stats.append(el('div', 'match-note' + (data.consistent ? '' : ' warn'),
      data.consistent ? '✓ Both methods returned the same IDs.' : 'Results differ. Run again after writes finish.'));
  }
  stats.append(el('div', 'match-note', 'Measured on the current local dataset.'));
}

function renderDetail() {
  const c = state.selected;
  $('empty').hidden = !!c;
  $('detail').hidden = !c;
  if (!c) return;
  highlight($('title'), c.title);
  $('subtitle').textContent = c.message_count + ' stored messages · ' + c.active_history.length + ' in active history';
  $('pin').textContent = c.pinned ? 'Unpin' : 'Pin';
  $('export').href = '/api/conversations/' + c.id + '/export';
  $('active-tab').classList.toggle('selected', !state.allVersions);
  $('all-tab').classList.toggle('selected', state.allVersions);
  $('active-tab').setAttribute('aria-selected', String(!state.allVersions));
  $('all-tab').setAttribute('aria-selected', String(state.allVersions));
  const history = state.allVersions ? c.messages : c.active_history;
  const activeIds = new Set(c.active_history.map(m => m.message_id));
  const messages = $('messages');
  messages.replaceChildren();
  if (!history.length) messages.append(el('div', 'empty-messages', 'No stored messages. Add one below.'));
  for (const m of history) {
    const card = el('article', 'message ' + m.role);
    const meta = el('div', 'message-meta');
    const left = el('div');
    left.append(el('span', 'role ' + m.role, m.role === 'user' ? 'User' : 'Assistant'));
    const time = el('time', '', dateFormat.format(new Date(m.created_at)));
    time.dateTime = m.created_at;
    left.append(time);
    if (state.allVersions) left.append(el('span', 'version-tag', activeIds.has(m.message_id) ? 'Active' : 'Stored version'));
    const revise = el('button', 'text-button', 'Revise');
    revise.type = 'button';
    revise.onclick = () => openDialog('Revise message', 'New content (the old version is retained)', m.content, 20000, async value => {
      await mutate(c.id + '/messages/' + m.message_id + '/revise', 'POST', { content: value }, 'New message version saved.');
    });
    meta.append(left, revise);
    const text = el('p', 'message-content');
    highlight(text, m.content);
    card.append(meta, text);
    messages.append(card);
  }
}

async function select(id) {
  const version = ++selectionVersion;
  const selected = await api('/conversations/' + id);
  if (version !== selectionVersion) return;
  state.selected = selected;
  state.allVersions = Boolean(state.query);
  $('content').value = '';
  renderList();
  renderDetail();
}

async function refreshList() {
  if (state.query) {
    const data = await api('/search?' + new URLSearchParams({ q: state.query, mode: state.mode }));
    state.conversations = data.results;
    renderStats(data);
  } else {
    state.conversations = await api('/conversations');
    renderStats(null);
  }
  $('list-caption').textContent = state.query ? 'Search results' : 'All conversations';
  renderList();
}

async function clearSearch() {
  state.query = '';
  $('keyword').value = '';
  await refreshList();
  if (!state.selected && state.conversations.length) await select(state.conversations[0].id);
  renderDetail();
}

async function mutate(path, method, data, message) {
  const value = await api('/conversations/' + path, method, data);
  ++selectionVersion;
  state.selected = value;
  renderDetail();
  await refreshList();
  notice(message);
}

function openDialog(title, label, initial, maxLength, action) {
  $('dialog-title').textContent = title;
  $('dialog-label').textContent = label;
  $('dialog-input').value = initial;
  $('dialog-input').maxLength = maxLength;
  $('dialog-input').rows = maxLength > 200 ? 5 : 2;
  dialogAction = action;
  $('dialog').showModal();
  $('dialog-input').focus();
}

function newConversation() {
  openDialog('New conversation', 'Conversation title', '', 200, async value => {
    const c = await api('/conversations', 'POST', { title: value });
    ++selectionVersion;
    state.selected = c;
    state.allVersions = false;
    $('content').value = '';
    await clearSearch();
    notice('Conversation created.');
  });
}

$('new').onclick = newConversation;
$('empty-new').onclick = newConversation;
$('cancel').onclick = () => $('dialog').close();
$('dialog-form').onsubmit = event => {
  event.preventDefault();
  const value = $('dialog-input').value.trim();
  if (!value) return;
  task($('dialog-save'), async () => {
    try {
      await dialogAction(value);
      $('dialog').close();
    } catch (error) {
      // Keep input recoverable and show the error where it is visible.
      alert(error.message);
    }
  });
};
$('search-form').onsubmit = event => {
  event.preventDefault();
  const query = $('keyword').value.trim();
  if (!query) return;
  task($('search-submit'), async () => {
    const mode = $('mode').value;
    const data = await api('/search?' + new URLSearchParams({ q: query, mode }));
    state.query = query;
    state.mode = mode;
    state.conversations = data.results;
    $('list-caption').textContent = 'Search results';
    renderStats(data);
    if (!data.results.length) {
      ++selectionVersion;
      state.selected = null;
    } else if (!data.results.some(c => c.id === state.selected?.id)) {
      await select(data.results[0].id);
    }
    // Search covers all stored versions, not only the active conversation path.
    state.allVersions = true;
    renderList();
    renderDetail();
  });
};
$('clear').onclick = () => task($('clear'), clearSearch);
$('active-tab').onclick = () => { state.allVersions = false; renderDetail(); };
$('all-tab').onclick = () => { state.allVersions = true; renderDetail(); };
$('pin').onclick = () => task($('pin'), () => mutate(state.selected.id + '/pin', 'PATCH', { pinned: !state.selected.pinned }, 'Pin status updated.'));
$('rename').onclick = () => {
  const c = state.selected;
  openDialog('Rename conversation', 'New title', c.title, 200, value =>
    mutate(c.id, 'PATCH', { title: value }, 'Title updated.'));
};
$('delete').onclick = () => {
  const c = state.selected;
  if (!confirm('Delete "' + c.title + '" and all its stored messages? This cannot be undone.')) return;
  task($('delete'), async () => {
    await api('/conversations/' + c.id, 'DELETE');
    ++selectionVersion;
    state.selected = null;
    await refreshList();
    if (state.conversations.length) await select(state.conversations[0].id);
    renderDetail();
    notice('Conversation deleted.');
  });
};
$('message-form').onsubmit = event => {
  event.preventDefault();
  const content = $('content').value.trim();
  if (!content) return;
  task($('add-submit'), async () => {
    await mutate(state.selected.id + '/messages', 'POST',
      { role: $('role').value, content }, 'Message stored.');
    $('content').value = '';
  });
};

task(null, async () => {
  await refreshList();
  if (state.conversations.length) await select(state.conversations[0].id);
});
