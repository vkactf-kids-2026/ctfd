(() => {
  const app = document.getElementById('durak-app');
  if (!app) return;
  const base = app.dataset.api.replace(/\/lobby$/, '');
  const content = document.getElementById('durak-content');
  const error = document.getElementById('durak-error');
  let room = null, selected = null, busy = false, refreshing = false, stopped = false, last = '';
  const suits = ['♠', '♥', '♦', '♣'];
  const ranks = ['6', '7', '8', '9', '10', 'В', 'Д', 'К', 'Т'];
  const esc = value => String(value).replace(/[&<>"']/g, c => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[c]));
  function showError(message) { error.textContent = message; error.hidden = !message; }
  async function api(path, data) {
    const response = await fetch(base + path, {credentials:'same-origin', cache:'no-store', headers:{'Accept':'application/json', 'Content-Type':'application/json', 'CSRF-Token':window.init.csrfNonce}, ...(data ? {method:'POST', body:JSON.stringify(data)} : {})});
    if (response.redirected || response.status === 403) { stopped = true; throw Error('Сессия истекла. Войдите заново и откройте игру.'); }
    const result = await response.json();
    if (!response.ok) throw Error(result.error || 'Не удалось выполнить действие');
    return result;
  }
  const button = (action, text, extra = '') => `<button type="button" class="btn btn-primary" data-action="${action}" ${extra}>${text}</button>`;
  function card(c, attrs = '', active = false) {
    return `<button type="button" class="durak-card ${[1,2].includes(Math.floor(c/9))?'red':''} ${active?'selected':''}" aria-label="${ranks[c%9]} ${suits[Math.floor(c/9)]}" ${attrs}><span>${ranks[c%9]}</span><span>${suits[Math.floor(c/9)]}</span></button>`;
  }
  function renderRoom() {
    last = '';
    if (room.status === 'waiting') {
      content.innerHTML = `<h2>Комната №${room.id}</h2><p>Ждём второго игрока. Другой участник может присоединиться через вкладку «Дурак».</p>${button('leave','Закрыть комнату')}`;
      return;
    }
    const attack = room.you === room.attacker;
    const covered = room.table.every(p => p[1] !== null);
    const opponent = room.players[1-room.you];
    let status = room.finished ? (room.loser === null ? 'Ничья' : room.loser === room.you ? 'Вы проиграли' : 'Вы победили!') : room.taking ? (attack ? 'Соперник берёт. Подкиньте карты или завершите заход.' : 'Вы берёте. Соперник завершает заход.') : attack ? 'Вы атакуете' : 'Вы защищаетесь';
    content.innerHTML = `<div class="durak-stats"><span>Комната №${room.id} · ${esc(opponent.name)} · карт: ${room.opponent_count}</span><span>Колода: ${room.deck_count} · Козырь: ${ranks[room.trump%9]} ${suits[Math.floor(room.trump/9)]}</span></div>
      <div class="durak-opponent" aria-label="Карты соперника: ${room.opponent_count}">${'<span class="durak-back" aria-hidden="true"></span>'.repeat(Math.min(room.opponent_count,12))}</div>
      <div class="durak-table">${room.table.length ? room.table.map((pair,i) => `<div class="durak-pair">${card(pair[0], !attack && !room.taking && pair[1]===null && !room.finished ? `data-target="${i}" aria-pressed="${selected===i}"` : 'disabled', selected===i)}${pair[1]!==null?card(pair[1],'disabled'):''}</div>`).join('') : '<span>Стол свободен</span>'}</div>
      <p class="durak-status">${status}</p>
      ${!attack && !room.taking && !room.finished ? '<p class="text-center">Выберите карту на столе, затем карту в своей руке.</p>' : ''}
      <div class="durak-hand" aria-label="Ваши карты">${room.hand.map(c => card(c, room.finished ? 'disabled' : `data-card="${c}"`)).join('')}</div>
      <div class="durak-actions">${room.finished ? button('back','К комнатам') : `${!attack && room.table.length && !covered && !room.taking ? button('take','Беру') : ''}${attack && room.table.length && (covered || room.taking) ? button('end',room.taking?'Завершить заход':'Бито') : ''}${button('leave','Сдаться')}${Date.now()/1000-room.updated >= 180 ? button('timeout','Завершить по тайм-ауту') : ''}`}</div>`;
  }
  async function refresh() {
    if (busy || refreshing || stopped || document.hidden) return;
    refreshing = true;
    try {
      if (room) {
        const id = room.id;
        const next = await api(`/rooms/${id}`);
        if (busy || room?.id !== id || next.version < room.version) return;
        if (next.version !== room.version || (Date.now()/1000-next.updated>=180 && !content.querySelector('[data-action="timeout"]') && next.status==='playing')) { room=next; selected=null; renderRoom(); }
      } else {
        const lobby = await api('/lobby');
        if (busy || room) return;
        if (lobby.room_id) { room = await api(`/rooms/${lobby.room_id}`); selected=null; renderRoom(); return; }
        const signature = JSON.stringify(lobby.rooms);
        if (last === signature) return;
        last = signature;
        content.innerHTML = `<div class="durak-toolbar"><h2>Открытые комнаты</h2>${button('create','Создать комнату')}</div>${lobby.rooms.length ? lobby.rooms.map(r => `<div class="durak-room"><span>№${r.id} · ${esc(r.host)}</span>${button('join','Присоединиться',`data-room="${r.id}"`)}</div>`).join('') : '<p>Пока комнат нет. Создайте свою и пригласите другого участника.</p>'}`;
      }
    } catch (e) { showError(e.message); }
    finally { refreshing = false; }
  }
  content.addEventListener('click', async event => {
    const el = event.target.closest('button');
    if (!el || busy) return;
    if (el.dataset.target !== undefined) { selected = Number(el.dataset.target); renderRoom(); return; }
    if (el.dataset.action === 'back') { room=null; last=''; await refresh(); return; }
    if (el.dataset.action === 'leave' && room.status==='playing' && !window.confirm('Сдаться и покинуть партию?')) return;
    let data, path;
    if (el.dataset.card !== undefined) {
      const attacking = room.you===room.attacker;
      if (!attacking && selected===null) { showError('Сначала выберите непокрытую карту на столе'); return; }
      data = {action:attacking?'attack':'defend', card:Number(el.dataset.card), target:selected, version:room.version};
      path = `/rooms/${room.id}`;
    } else if (el.dataset.action==='create') { path='/rooms'; data={}; }
    else if (el.dataset.action==='join') { path=`/rooms/${el.dataset.room}`; data={action:'join'}; }
    else { path=`/rooms/${room.id}`; data={action:el.dataset.action,version:room.version}; }
    busy=true; showError('');
    try { room=await api(path,data); selected=null; if (data.action==='leave' && !room.players) { room=null; last=''; } else renderRoom(); }
    catch(e) { showError(e.message); }
    finally { busy=false; await refresh(); }
  });
  refresh();
  const timer = setInterval(refresh, 2000);
  window.addEventListener('pagehide', () => clearInterval(timer));
  document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
})();
