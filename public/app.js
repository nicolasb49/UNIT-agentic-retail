'use strict';

const $ = id => document.getElementById(id);
const money = cents => (cents / 100).toLocaleString('de-DE', {style:'currency', currency:'EUR'});
const dateTime = new Intl.DateTimeFormat('de-DE', {dateStyle:'medium', timeStyle:'short'});
const pages = {werkstatt:'UNIT', sortiment:'Sortiment', bestellungen:'Bestellungen'};
const projects = [
  ['Sauna im Bad', 'sauna', 'Ich möchte eine Sauna in mein Badezimmer bauen. Plane einen passenden Warenkorb. Stelle mir zuerst die nötigen Rückfragen.'],
  ['Balkon gestalten', 'balcony', 'Ich möchte meinen Balkon neu gestalten. Hilf mir bei der Planung und stelle einen passenden Warenkorb zusammen.'],
  ['Garten umbauen', 'garden', 'Ich möchte meinen Garten umbauen. Plane mit mir ein Projekt und stelle die benötigten Materialien zusammen.']
];
let state = {messages:[], cart:[], orders:[], catalog:[]};
let loaded = false;
let busy = false;
let pendingMessage = '';
let noticeTimer;
let catalogSignature = '';

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}
function icon(name) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  const use = document.createElementNS(svg.namespaceURI, 'use');
  use.setAttribute('href', '#i-' + name);
  svg.setAttribute('aria-hidden', 'true');
  svg.append(use);
  return svg;
}
async function api(path, data) {
  const options = data === undefined ? {} : {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)};
  let response;
  try { response = await fetch('/api/' + path, options); }
  catch { throw new Error('Die lokale Werkstatt ist nicht erreichbar. Prüfe die Verbindung und versuche es erneut.'); }
  const result = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(result.error || 'Die Anfrage ist fehlgeschlagen.');
  return result;
}
function switchPage() {
  const route = location.hash.slice(1);
  const key = Object.hasOwn(pages, route) ? route : 'werkstatt';
  for (const page of Object.keys(pages)) $(page).hidden = page !== key;
  document.querySelectorAll('nav a').forEach(link => {
    const active = link.dataset.page === key;
    link.classList.toggle('active', active);
    if (active) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  });
  $('department-links').hidden = key !== 'sortiment';
  document.body.classList.toggle('studio-view', key === 'werkstatt');
  document.title = 'Agentic Retail · ' + pages[key];
}
const ideas = [
  ...projects.map(([name, image, brief], i) => ({name, image, brief, category:['Sauna & Bad','Balkon & Terrasse','Garten & Beet'][i]})),
  {name:'Akustik im Büro', category:'Akustik & Homeoffice', brief:'Ich möchte 3 m² Wand mit Akustikpaneelen verkleiden. Mein Budget ist 250 Euro.'},
  {name:'Tomaten vorziehen', category:'Anzucht & Gewächshaus', brief:'Ich möchte auf der Fensterbank 12 Balkontomaten vorziehen. Mein Budget ist 60 Euro.'},
  {name:'Fahrradecke einrichten', category:'Fahrrad & Garage', brief:'Ich möchte zwei Fahrräder in der Garage abstellen und reparieren. Ohne Bohren, Budget 180 Euro.'}
];

function relevance(name, context) {
  const terms = name.toLocaleLowerCase('de').match(/[\p{L}]{4,}/gu) || [];
  return terms.filter(word => context.includes(word)).length;
}

function drawEdges() {
  const stage = $('studio').getBoundingClientRect();
  if (!stage.width) return;
  const paths = [...$('satellites').children].map(slot => {
    const rect = slot.getBoundingClientRect();
    const x = rect.left - stage.left + rect.width / 2;
    const y = rect.top - stage.top + rect.height / 2;
    const cx = stage.width / 2, cy = stage.height / 2;
    const path = document.createElementNS('http://www.w3.org/2000/svg','path');
    path.setAttribute('d', 'M '+cx+' '+cy+' C '+(cx+x)/2+' '+cy+' '+(cx+x)/2+' '+y+' '+x+' '+y);
    path.setAttribute('class', slot.dataset.active === 'true' ? 'lit' : 'idle');
    path.setAttribute('pathLength','1');
    return path;
  });
  $('edges').replaceChildren(...paths);
}

function networkNode(entry, active, index) {
  const slot = el('div', undefined, 'satellite slot-' + index);
  slot.dataset.active = String(active);
  const button = el('button', undefined, 'orbit-card');
  button.type = 'button';
  button.disabled = busy || !loaded;
  if (entry.image) {
    const img = el('img');
    img.src = '/' + entry.image + '.svg';
    img.alt = '';
    button.append(img);
  } else button.append(icon(entry.brief ? 'plan' : 'box'));
  const copy = el('span', undefined, 'node-copy');
  const meta = entry.brief ? 'Projektidee' : (entry.qty ? entry.qty + ' × ' : '') + money(entry.price);
  copy.append(el('small', meta), el('strong', entry.name));
  button.append(copy);
  button.title = entry.name + ' im Chat besprechen';
  button.addEventListener('click', () => {
    $('prompt').value = entry.brief || 'Plane „' + entry.name + '“ (' + entry.id + ') für mein Projekt ein.';
    $('prompt').focus({preventScroll:true});
    renderNetwork();
  });
  slot.append(button);
  return slot;
}

function renderNetwork() {
  const last = state.messages.at(-1);
  const order = last?.role === 'assistant' && !state.cart.length
    ? state.orders.find(o => last.content.includes('Simulationsbestellung ' + o.id)) : null;
  const chosen = (order?.items || state.cart).map(row => ({...state.catalog.find(p => p.id === row.id), ...row}));
  const context = [pendingMessage || $('prompt').value, ...state.messages.slice(-4).map(m => m.content)].join(' ').toLocaleLowerCase('de');
  const score = item => relevance(item.name + ' ' + item.category, context);
  const rankedIdeas = ideas.map(idea => ({idea, rank:score(idea) + chosen.filter(p => p.category === idea.category).length}))
    .sort((a,b) => b.rank - a.rank);
  const matches = [...state.catalog].sort((a,b) => score(b) - score(a));
  const defaults = ['W3','B1','G1'].map(id => state.catalog.find(p => p.id === id)).filter(Boolean);
  const productPool = [...new Set([...chosen,...matches.filter(score),...defaults,...matches].map(p => p.id))];
  const ideaCount = Math.max(1, 6 - Math.max(3, chosen.length));
  const nodes = rankedIdeas.slice(0,ideaCount).map(({idea,rank}) => [idea,rank > 0]);
  for (const id of productPool.slice(0,6 - nodes.length)) {
    const selected = chosen.find(p => p.id === id);
    const item = selected || state.catalog.find(p => p.id === id);
    nodes.push([item,Boolean(selected || score(item))]);
  }
  $('satellites').replaceChildren(...nodes.map(([entry,active],i) => networkNode(entry,active,i)));
  $('studio').classList.toggle('processing',Boolean(pendingMessage));
  const summary = $('project-map');
  summary.replaceChildren();
  summary.hidden = !chosen.length;
  if (chosen.length) {
    const detail = el('details');
    const total = chosen.reduce((sum,p) => sum + p.price * p.qty,0);
    detail.append(el('summary', (order ? 'Projekt bestellt' : 'Projektplan') + ' · ' + chosen.length + ' Positionen · ' + money(total)));
    const steps = el('ol', undefined, 'process-trail');
    for (const message of state.messages.filter(m => m.role === 'user')) {
      steps.append(el('li',message.content));
    }
    const selection = state.messages.findLast(m => m.action === 'cart');
    if (selection?.explanation?.length) steps.append(el('li',selection.explanation[0]));
    const materials = el('li');
    materials.append(el('strong','Materialauswahl'));
    const list = el('ul');
    for (const item of chosen) list.append(el('li',item.qty + ' × ' + item.name));
    materials.append(list);
    steps.append(materials);
    if (order) steps.append(el('li','Bestellung ' + order.id + ' abgeschlossen'));
    detail.append(steps);
    summary.append(detail);
  }
  drawEdges();
}

function focusBasket() {
  if (document.body.classList.contains('studio-view')) { location.hash = 'sortiment'; switchPage(); }
  $('basket').focus({preventScroll:true});
  $('basket').scrollIntoView({block:'center'});
}
function showJourney(started) {
  const trail = $('journey');
  trail.hidden = !started;
  if (!started) return;
  const latest = state.messages.at(-1);
  const ordered = !pendingMessage && state.orders.some(order => latest?.content.includes('Simulationsbestellung ' + order.id));
  const current = pendingMessage ? 1 : ordered ? 3 : latest?.action === 'cart' && state.cart.length ? 2 : 0;
  const labels = ['Projekt klären', 'Auswahl planen', 'Korb prüfen'];
  if (ordered) labels.push('Bestellt');
  trail.replaceChildren(...labels.map((label,index) => {
    const step = el('li',label);
    if (index === current) step.setAttribute('aria-current','step');
    if (index < current) step.className = 'passed';
    return step;
  }));
}

function draftButton(label, draft) {
  const button = el('button',label,'adjust-plan');
  button.type = 'button';
  button.disabled = busy;
  button.addEventListener('click', () => {
    const input = $('prompt');
    if (!input.value.trim()) input.value = draft;
    input.focus();
    input.setSelectionRange(input.value.length,input.value.length);
  });
  return button;
}

function messageNode(role, content, pending = false, explanation = [], review = false, latest = false) {
  const node = el('div', undefined, 'message ' + role + (pending ? ' pending' : ''));
  node.append(el('small', role === 'user' ? 'Du' : 'UNIT'), el('p', content));
  if (explanation.length) {
    const detail = el('details', undefined, 'explanation');
    detail.open = latest;
    detail.append(el('summary', review ? 'Warum diese Auswahl?' : 'Kurz erklärt'));
    const list = el('ul');
    for (const check of explanation) list.append(el('li', check));
    detail.append(list);
    node.append(detail);
  }
  if (review) {
    const button = el('button', 'Warenkorb prüfen', 'review');
    button.addEventListener('click', focusBasket);
    const actions = el('div',undefined,'plan-actions');
    actions.append(button,draftButton('Auswahl anpassen','Bitte ändere am Vorschlag Folgendes: '));
    node.append(actions);
  }
  if (pending) {
    const context = [pendingMessage,...state.messages.slice(-2).map(m => m.content)].join(' ').toLocaleLowerCase('de');
    const categories = [...new Set(state.catalog.filter(item => relevance(item.name + ' ' + item.category,context)).map(item => item.category))];
    if (categories.length) node.append(el('div','Passend zum Gespräch: ' + categories.slice(0,3).join(' · '),'planning-context'));
    const tools = el('span', undefined, 'work-tools');
    tools.setAttribute('aria-hidden', 'true');
    tools.append(icon('saw'), icon('hammer'));
    node.prepend(tools);
  }
  if (role === 'assistant' && content.includes('Simulationsbestellung WR-')) {
    const receipt = el('a', 'Bestellbeleg ansehen', 'receipt-link');
    receipt.href = '#bestellungen';
    node.append(receipt);
  }
  return node;
}
function renderChat() {
  const log = $('log');
  log.replaceChildren(...state.messages.map((m, i) => messageNode(m.role, m.content, false, m.explanation,
    i === state.messages.length - 1 && !pendingMessage && m.action === 'cart' && state.cart.length > 0,
    i === state.messages.length - 1 && !pendingMessage)));
  if (pendingMessage) log.append(messageNode('user', pendingMessage), messageNode('assistant', 'UNIT plant deinen Einkauf …', true));
  const started = Boolean(state.messages.length || pendingMessage);
  showJourney(started);
  $('intro').classList.toggle('in-chat', started);
  $('new-project').hidden = !state.messages.length;
  $('prompt').placeholder = started ? 'Antworte UNIT …' : 'Beschreibe dein Projekt …';
  log.scrollTop = log.scrollHeight;
}
function emptyBox(label, description, glyph) {
  const box = el('div', undefined, 'empty');
  box.append(icon(glyph), el('strong', label), el('p', description));
  return box;
}
function renderCart() {
  const cart = $('cart');
  cart.replaceChildren();
  let total = 0;
  if (!state.cart.length) {
    const empty = el('div', undefined, 'cart-empty');
    const drawing = el('div', undefined, 'cart-drawing');
    drawing.append(icon('cart'));
    empty.append(drawing, el('strong', 'Dein Warenkorb ist leer'));
    cart.append(empty);
  } else {
    const items = el('div', undefined, 'cart-items');
    for (const row of state.cart) {
      const item = state.catalog.find(p => p.id === row.id);
      if (!item) continue;
      const subtotal = row.qty * item.price;
      total += subtotal;
      const line = el('div', undefined, 'cart-row');
      const amounts = el('div', undefined, 'row-foot');
      amounts.append(el('span', row.qty + ' × ' + money(item.price)), el('b', money(subtotal)));
      line.append(el('strong', item.name), amounts);
      items.append(line);
    }
    cart.append(items);
  }
  const qty = state.cart.reduce((sum, row) => sum + row.qty, 0);
  $('count').textContent = qty;
  $('bag-count').textContent = qty;
  $('count').setAttribute('aria-label', qty + ' Artikel');
  $('total').textContent = money(total);
  $('cart-actions').hidden = !qty;
}
function renderSteps() {
  const finished = !state.cart.length && state.messages.at(-1)?.content?.includes('Simulationsbestellung WR-');
  const current = finished ? 3 : pendingMessage ? 1 : state.cart.length ? 2 : 0;
  const steps = [['chat','Projekt besprechen'],['plan','Warenkorb zusammenstellen'],['cart','Warenkorb selbst prüfen']];
  $('steps').replaceChildren(...steps.map(([glyph,title], i) => {
    const step = el('li', undefined, i === current ? 'current' : i < current ? 'complete' : '');
    const mark = el('span', undefined, 'step-icon');
    mark.append(icon(i < current ? 'check' : glyph));
    step.append(mark, el('span', title));
    return step;
  }));
}
function notify(message) {
  clearTimeout(noticeTimer);
  $('notice').textContent = message;
  noticeTimer = setTimeout(() => { $('notice').textContent = ''; }, 4500);
}
function showShelf(category = '') {
  $('category').value = category;
  $('search').value = '';
  renderProducts();
  location.hash = 'sortiment';
}
function renderDepartments() {
  const departments = [...new Set(state.catalog.map(item => item.category))];
  const signature = departments.join('|');
  if (catalogSignature === signature) return;
  catalogSignature = signature;
  $('department-links').replaceChildren();
  $('category').replaceChildren(new Option('Alle Abteilungen', ''));
  for (const category of departments) {
    $('category').add(new Option(category, category));
    const link = el('button', category);
    link.type = 'button';
    link.addEventListener('click', () => showShelf(category));
    $('department-links').append(link);
  }
}
function productCard(item) {
  const card = el('article', undefined, 'merch-card');
  const details = el('div', undefined, 'merch-details');
  details.append(el('span', item.category, 'department'), el('h3', item.name), el('p', item.unit));
  const foot = el('div', undefined, 'merch-foot');
  const add = el('button', undefined, 'add-item');
  add.type = 'button';
  add.setAttribute('aria-label', item.name + ' in den Warenkorb legen');
  add.title = 'In den Warenkorb';
  add.append(icon('cart'), el('span', '+'));
  add.disabled = busy || !loaded;
  const placeItem = () => act('cart/add', {id:item.id, qty:1}, placeItem);
  add.addEventListener('click', placeItem);
  foot.append(el('strong', money(item.price)), add);
  const plan = el('button', 'Im Projekt besprechen', 'discuss');
  plan.type = 'button';
  plan.disabled = busy || !loaded;
  plan.addEventListener('click', () => {
    location.hash = 'werkstatt';
    switchPage();
    $('prompt').value = 'Ich interessiere mich für „' + item.name + '“ (' + item.id + '). Welches Zubehör brauche ich für mein Projekt?';
    $('prompt').focus();
  });
  card.append(details, foot, plan);
  return card;
}
function renderProducts() {
  const q = $('search').value.trim().toLocaleLowerCase('de-DE');
  const category = $('category').value;
  const matches = state.catalog.filter(item => {
    const words = [item.id, item.name, item.category, item.unit].join(' ').toLocaleLowerCase('de-DE');
    return (!category || item.category === category) && q.split(/\s+/).every(word => words.includes(word));
  });
  const container = $('products');
  container.replaceChildren(...matches.map(productCard));
  if (!matches.length && loaded) container.append(emptyBox('Keine Artikel gefunden', 'Wähle eine andere Abteilung oder ändere die Suche.', 'search'));
  $('result-count').textContent = matches.length + ' Artikel';
  const term = $('search-term');
  term.hidden = !q;
  term.replaceChildren(el('span', 'Suche nach „' + $('search').value.trim() + '“'));
  const clear = el('button', 'Suche löschen');
  clear.addEventListener('click', () => { $('search').value = ''; renderProducts(); });
  term.append(clear);

}
function renderOrders() {
  const host = $('orders');
  host.replaceChildren();
  if (!state.orders.length) {
    host.append(emptyBox('Noch keine Bestellungen', 'Sobald dein Projekt eingekauft ist, findest du hier den Beleg.', 'box'));
    return;
  }
  for (const order of state.orders) {
    const detail = el('details', undefined, 'order');
    detail.open = order === state.orders[0];
    detail.append(el('summary', order.id + ' · ' + money(order.total)), el('div', dateTime.format(new Date(order.created)), 'order-meta'));
    for (const item of order.items) {
      const line = el('div', undefined, 'order-line');
      line.append(el('span', item.qty + ' × ' + item.name), el('b', money(item.qty * item.price)));
      detail.append(line);
    }
    host.append(detail);
  }
}
function render() {
  renderNetwork();
  renderChat();
  renderCart();
  renderSteps();
  renderDepartments();
  renderProducts();
  renderOrders();
  for (const button of document.querySelectorAll('#send,#new-project,#checkout,.template')) button.disabled = busy || !loaded;
  $('prompt').disabled = busy || !loaded;
  $('composer').setAttribute('aria-busy', String(busy));
}
function showError(target, error, retry) {
  const button = el('button', 'Erneut versuchen');
  button.type = 'button';
  button.addEventListener('click', retry);
  target.replaceChildren(document.createTextNode(error.message), button);
}
async function readHealth() {
  const badge = $('connection');
  try {
    const h = await api('health');
    badge.className = 'connection ' + (h.online ? 'online' : 'offline');
    badge.lastChild.textContent = h.online ? 'Lokal verbunden' : 'Offline';
    badge.title = h.online ? 'Lokale Verbindung aktiv' : 'Lokale Verbindung unterbrochen';
  } catch { badge.className = 'connection offline'; badge.lastChild.textContent = 'Status unbekannt'; }
}
async function init() {
  try {
    state = await api('state');
    loaded = true;
    $('feedback').replaceChildren();
  } catch (err) { showError($('feedback'), err, init); }
  render();
}
async function act(path, data, retry) {
  if (busy || !loaded) return;
  busy = true;
  $('feedback').replaceChildren();
  $('cart-error').replaceChildren();
  if (path === 'chat') {
    pendingMessage = data.message;
    $('prompt').value = '';
  }
  render();
  try {
    const previousOrder = state.orders[0]?.id;
    state = await api(path, data);
    if (path === 'checkout' && state.orders[0]?.id !== previousOrder) {
      $('prompt').value = '';
      location.hash = 'werkstatt';
      switchPage();
      notify('Bestellung ' + state.orders[0].id + ' abgeschlossen. Dein neuer Chat ist bereit.');
    }
    if (path === 'cart/add') notify(state.catalog.find(p => p.id === data.id).name + ' liegt im Warenkorb.');
    if (path === 'reset') $('prompt').value = '';
  } catch (err) {
    if (path === 'chat') $('prompt').value = data.message;
    if (path === 'cart/add') notify(err.message);
    else showError(path === 'checkout' ? $('cart-error') : $('feedback'), err, retry);
  } finally {
    busy = false;
    pendingMessage = '';
    render();
    if (path === 'chat' || path === 'reset') $('prompt').focus({preventScroll:true});
    readHealth();
  }
}
function send() {
  const message = $('prompt').value.trim();
  if (message) act('chat', {message}, send);
}
function checkout() { act('checkout', {}, checkout); }
function reset() {
  if (confirm('Neues Projekt starten und den aktuellen Chat und Warenkorb leeren? Deine Bestellungen bleiben gespeichert.')) act('reset', {}, reset);
}
$('composer').addEventListener('submit', event => { event.preventDefault(); send(); });
$('prompt').addEventListener('keydown', event => {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) { event.preventDefault(); send(); }
});
$('checkout').addEventListener('click', checkout);
$('new-project').addEventListener('click', reset);
$('shop-search').addEventListener('submit', event => {
  event.preventDefault();
  $('category').value = '';
  location.hash = 'sortiment';
  renderProducts();
});
$('search').addEventListener('input', () => {
  if (location.hash === '#sortiment') renderProducts();
});
$('category').addEventListener('change', renderProducts);
$('all-stock').addEventListener('click', () => showShelf());
$('open-cart').addEventListener('click', focusBasket);
window.addEventListener('hashchange', switchPage);
new ResizeObserver(drawEdges).observe($('studio'));
switchPage();
render();
init();
readHealth();
window.setInterval(() => { if (!document.hidden) readHealth(); }, 30000);
