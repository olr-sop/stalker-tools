'use strict';

/* ========================================================================== */
/*  X-Ray Graph Viewer                                                        */
/* ========================================================================== */

const $ = (id) => document.getElementById(id);
const canvas = $('canvas');
const ctx = canvas.getContext('2d', { alpha: false });

const COLORS = {  bg: '#0b0f14',
  vertex: '#c3d2e3',
  vertexDim: 'rgba(120, 145, 170, 0.16)',
  edge: 'rgba(120, 155, 190, 0.22)',
  edgeStrong: 'rgba(150, 190, 225, 0.45)',
  restricted: '#ff6b6b',
  transition: '#57d6d2',
  oneWay: '#ffb454',
  start: '#7cf0b2',
  target: '#ffb454',
  path: '#69e39a',
  reachable: 'rgba(105, 227, 154, 0.55)',
  frontier: '#ff8f5e',
  cross: 'rgba(94, 200, 255, 0.55)',
  text: '#d8e2ee',
  muted: '#8b9bb0',
};

const AI_NODE_DRAW_LIMIT = 800000;

const state = {
  meta: null,
  graph: null,
  vertices: [],
  levels: [],
  levelById: new Map(),
  levelVertices: new Map(),
  levelCenters: new Map(),
  levelStats: new Map(),
  adjacency: [],
  edgeSet: new Set(),
  oneWaySet: new Set(),
  levelLinks: [],
  levelMapPositions: null,
  allCells: null,
  allCellsKey: null,
  maps: null,
  worldMapImage: null,
  worldMapLoading: false,
  worldMapRect: [0, 0, 1024, 2048],
  mapView: null,
  mapIndoorCells: new Map(),
  mapLevelLabels: [],
  smartTerrains: [],
  smartByName: new Map(),
  simulation: null,
  respawners: [],
  spawnObjects: [],
  spawnCounts: null,
  spawnCategories: null,
  spawnSource: '',
  spawnFiles: [],
  spawnFile: null,
  smartRoute: null,
  hoverSmart: null,
  hoverSpawn: null,
  levelTextures: new Map(),
  levelTextureCache: new Map(),
  levelTextureVariant: new Map(),
  levelTextureLoading: new Set(),
  aiAtlas: null,
  aiAtlasDark: null,
  aiAtlasGlyphs: null,
  view: 'level',
  levelId: null,
  masks: [[255, 0, 255, 255]],
  presetId: null,
  filterMasks: true,
  engineMode: true,
  pickMode: null,
  selected: null,
  selectedSmart: null,
  selectedRespawner: null,
  selectedSpawn: null,
  hover: null,
  start: null,
  target: null,
  path: null,
  reachable: null,
  fail: null,
  names: new Map(),
  namesLoaded: new Set(),
  ai: null,
  anim: null,
  transform: { scale: 1, cx: 0, cz: 0 },
  width: 0,
  height: 0,
  dpr: 1,
  drag: null,
  style: {
    styleVersion: 4,
    showLevelBg: true,
    showGlobalMap: true,
    showMapMinimaps: true,
    showUnderground: true,
    showGameGraph: false,
    showLevelLabels: true,
    showSmartLabels: false,
    showRespawnLabels: false,
    showSpawnLabels: false,
    showSmartTerrains: false,
    showSimLinks: false,
    showRespawners: false,
    showVertices: true,
    showEdges: true,
    showRestricted: true,
    showTransitions: true,
    showOneWay: true,
    showNames: false,
    aiRegions: true,
    aiNodes: false,
    aiLinks: true,
    aiOneWay: true,
    aiGraph: true,
    bgOpacity: 0.55,
    edgeWidth: 1,
    vertexScale: 1,
    pathWidth: 2.4,
    labelSize: 10,
    aiNodeScale: 0.65,
    smartScale: 1.0,
    respawnScale: 1.4,
    showSpawnObjects: false,
    spawnVisibility: {
      stalkers: true,
      monsters: true,
      items: false,
      lights: false,
      restrictors: false,
      zones: false,
      transitions: true,
    },
    spawnScale: 1.0,
  },
};

const STYLE_DEFAULTS = { ...state.style };
const STYLE_KEY = 'xrayGraphViewerStyle';

/* ========================================================================== */
/*  Small helpers                                                             */
/* ========================================================================== */

function esc(value) {
  return String(value).replace(/[&<>"']/g, (ch) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[ch]));
}

function fmt(value, digits = 1) {
  return Number(value).toFixed(digits);
}

function clamp(value, min, max) {
  return Math.max(min, Math.min(max, value));
}

function hslToRgb(h, s, l) {
  h = ((h % 360) + 360) % 360;
  s = clamp(s, 0, 1);
  l = clamp(l, 0, 1);
  const c = (1 - Math.abs(2 * l - 1)) * s;
  const hp = h / 60;
  const x = c * (1 - Math.abs((hp % 2) - 1));
  let r = 0, g = 0, b = 0;
  if (hp < 1) { r = c; g = x; }
  else if (hp < 2) { r = x; g = c; }
  else if (hp < 3) { g = c; b = x; }
  else if (hp < 4) { g = x; b = c; }
  else if (hp < 5) { r = x; b = c; }
  else { r = c; b = x; }
  const m = l - c / 2;
  return [
    Math.round((r + m) * 255),
    Math.round((g + m) * 255),
    Math.round((b + m) * 255),
  ];
}

function levelColor(levelId) {
  return `hsl(${(levelId * 47) % 360}, 62%, 62%)`;
}

function showLoading(text) {
  $('loading-text').textContent = text || 'Загрузка…';
  $('loading').classList.remove('hidden');
}

function hideLoading() {
  $('loading').classList.add('hidden');
}

let toastTimer = null;
function toast(text) {
  const node = $('toast');
  node.textContent = text;
  node.classList.add('visible');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => node.classList.remove('visible'), 2200);
}

async function fetchJson(url) {
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`${url}: ${response.status} ${await response.text()}`);
  }
  return response.json();
}

async function fetchBuffer(url) {
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`${url}: ${response.status} ${await response.text()}`);
  }
  return response.arrayBuffer();
}

function readStyleControls() {
  const style = state.style;
  style.showLevelBg = $('show-level-bg').checked;
  style.showGlobalMap = $('show-global-map').checked;
  style.showMapMinimaps = $('show-map-minimaps').checked;
  style.showUnderground = $('show-underground').checked;
  style.showGameGraph = $('show-game-graph').checked;
  style.showLevelLabels = $('show-level-labels').checked;
  style.showSmartLabels = $('show-smart-labels').checked;
  style.showRespawnLabels = $('show-respawn-labels').checked;
  style.showSpawnLabels = $('show-spawn-labels').checked;
  style.showSmartTerrains = $('show-smart-terrains').checked;
  style.showSimLinks = $('show-sim-links').checked;
  style.showRespawners = $('show-respawners').checked;
  style.showVertices = $('show-vertices').checked;
  style.showEdges = $('show-edges').checked;
  style.showRestricted = $('show-restricted').checked;
  style.showTransitions = $('show-transitions').checked;
  style.showOneWay = $('show-oneway').checked;
  style.showNames = $('show-names').checked;
  style.aiRegions = $('ai-region').checked;
  style.aiNodes = $('ai-nodes').checked;
  style.aiLinks = $('ai-links').checked;
  style.aiOneWay = $('ai-oneway').checked;
  style.aiGraph = $('ai-graph').checked;
  style.showSpawnObjects = $('show-spawn-objects').checked;
  style.spawnVisibility = style.spawnVisibility || {};
  for (const input of document.querySelectorAll(
    '#spawn-category-controls input[data-category]')) {
    style.spawnVisibility[input.dataset.category] = input.checked;
  }
  style.bgOpacity = Number($('bg-opacity').value) / 100;
  style.edgeWidth = Number($('edge-width').value);
  style.vertexScale = Number($('vertex-size').value);
  style.pathWidth = Number($('path-width').value);
  style.labelSize = Number($('label-size').value);
  style.aiNodeScale = Number($('ai-node-size').value);
  style.smartScale = Number($('smart-size').value);
  style.respawnScale = Number($('respawn-size').value);
  style.spawnScale = Number($('spawn-size').value);
  $('bg-opacity-value').textContent = String(Math.round(style.bgOpacity * 100));
  $('edge-width-value').textContent = style.edgeWidth.toFixed(1);
  $('vertex-size-value').textContent = style.vertexScale.toFixed(1);
  $('path-width-value').textContent = style.pathWidth.toFixed(1);
  $('label-size-value').textContent = String(style.labelSize);
  $('ai-node-size-value').textContent = style.aiNodeScale.toFixed(2);
  $('smart-size-value').textContent = style.smartScale.toFixed(1);
  $('respawn-size-value').textContent = style.respawnScale.toFixed(1);
  $('spawn-size-value').textContent = style.spawnScale.toFixed(1);
  updateLayerBadges();
}

function applyStyleControls() {
  const style = state.style;
  $('show-level-bg').checked = !!style.showLevelBg;
  $('show-global-map').checked = !!style.showGlobalMap;
  $('show-map-minimaps').checked = !!style.showMapMinimaps;
  $('show-underground').checked = !!style.showUnderground;
  $('show-game-graph').checked = !!style.showGameGraph;
  $('show-level-labels').checked = !!style.showLevelLabels;
  $('show-smart-labels').checked = !!style.showSmartLabels;
  $('show-respawn-labels').checked = !!style.showRespawnLabels;
  $('show-spawn-labels').checked = !!style.showSpawnLabels;
  $('show-smart-terrains').checked = !!style.showSmartTerrains;
  $('show-sim-links').checked = !!style.showSimLinks;
  $('show-respawners').checked = !!style.showRespawners;
  $('show-vertices').checked = !!style.showVertices;
  $('show-edges').checked = !!style.showEdges;
  $('show-restricted').checked = !!style.showRestricted;
  $('show-transitions').checked = !!style.showTransitions;
  $('show-oneway').checked = !!style.showOneWay;
  $('show-names').checked = !!style.showNames;
  $('ai-region').checked = !!style.aiRegions;
  $('ai-nodes').checked = !!style.aiNodes;
  $('ai-links').checked = !!style.aiLinks;
  $('ai-oneway').checked = !!style.aiOneWay;
  $('ai-graph').checked = !!style.aiGraph;
  $('show-spawn-objects').checked = !!style.showSpawnObjects;
  for (const input of document.querySelectorAll(
    '#spawn-category-controls input[data-category]')) {
    const category = input.dataset.category;
    input.checked = !!style.spawnVisibility?.[category];
  }
  $('bg-opacity').value = String(Math.round(style.bgOpacity * 100));
  $('edge-width').value = String(style.edgeWidth);
  $('vertex-size').value = String(style.vertexScale);
  $('path-width').value = String(style.pathWidth);
  $('label-size').value = String(style.labelSize);
  $('ai-node-size').value = String(style.aiNodeScale);
  $('smart-size').value = String(style.smartScale);
  $('respawn-size').value = String(style.respawnScale);
  $('spawn-size').value = String(style.spawnScale);
  $('bg-opacity-value').textContent = String(Math.round(style.bgOpacity * 100));
  $('edge-width-value').textContent = style.edgeWidth.toFixed(1);
  $('vertex-size-value').textContent = style.vertexScale.toFixed(1);
  $('path-width-value').textContent = style.pathWidth.toFixed(1);
  $('label-size-value').textContent = String(style.labelSize);
  $('ai-node-size-value').textContent = style.aiNodeScale.toFixed(2);
  $('smart-size-value').textContent = style.smartScale.toFixed(1);
  $('respawn-size-value').textContent = style.respawnScale.toFixed(1);
  $('spawn-size-value').textContent = style.spawnScale.toFixed(1);
  updateLayerBadges();
}

function updateLayerBadges() {
  for (const node of document.querySelectorAll('[data-state-for]')) {
    const checkbox = $(node.dataset.stateFor);
    if (!checkbox) continue;
    const on = !!checkbox.checked;
    node.textContent = on ? 'вкл' : 'выкл';
    node.classList.toggle('on', on);
  }
}

function ensureGraphVisible() {
  if (state.style.showGameGraph && $('show-game-graph').checked) return;
  state.style.showGameGraph = true;
  $('show-game-graph').checked = true;
  saveStyle();
  updateLayerBadges();
}

function loadStyle() {
  try {
    const raw = localStorage.getItem(STYLE_KEY);
    if (raw) {
      const data = JSON.parse(raw);
      if (data && typeof data === 'object'
        && data.styleVersion === state.style.styleVersion) {
        Object.assign(state.style, data);
      }
    }
  } catch (error) {
    console.warn('style:', error);
  }
  applyStyleControls();
  readStyleControls();
}

function saveStyle() {
  try {
    localStorage.setItem(STYLE_KEY, JSON.stringify(state.style));
  } catch (error) {
    console.warn('style save:', error);
  }
}

function resetStyle() {
  Object.assign(state.style, STYLE_DEFAULTS);
  state.style.spawnVisibility = { ...STYLE_DEFAULTS.spawnVisibility };
  applyStyleControls();
  readStyleControls();
  saveStyle();
  draw();
}

function loadWorldMap() {
  if (state.worldMapImage || state.worldMapLoading) return;
  state.worldMapLoading = true;
  const image = new Image();
  image.onload = () => {
    state.worldMapImage = image;
    state.worldMapLoading = false;
    if (state.view === 'map') draw();
  };
  image.onerror = () => {
    state.worldMapLoading = false;
    const roots = (state.meta && state.meta.texture_roots) || [];
    if (roots.length) console.warn('global map texture roots:', roots);
    toast(roots.length
      ? 'Глобальная карта не найдена в папках текстур'
      : 'Папка текстур не найдена — укажите её в панели «Игра / геймдата»');
  };
  image.src = '/api/textures/global_map';
}

function loadAITexture() {
  if (state.aiAtlas) return;
  const image = new Image();
  image.onload = () => {
    state.aiAtlas = image;
    try {
      const canvas = document.createElement('canvas');
      canvas.width = image.width;
      canvas.height = image.height;
      const g = canvas.getContext('2d');
      g.drawImage(image, 0, 0);
      const pixels = g.getImageData(0, 0, canvas.width, canvas.height);
      const data = pixels.data;
      const tileSize = Math.floor(canvas.width / 4);
      for (let row = 0; row < 4; row += 1) {
        for (let col = 0; col < 4; col += 1) {
          const ox = col * tileSize;
          const oy = row * tileSize;
          const visited = new Uint8Array(tileSize * tileSize);
          const queue = [];
          const isBackground = (x, y) => {
            const pos = ((oy + y) * canvas.width + (ox + x)) * 4;
            const lum = 0.299 * data[pos] + 0.587 * data[pos + 1] + 0.114 * data[pos + 2];
            return lum > 60;
          };
          const seed = (x, y) => {
            const index = y * tileSize + x;
            if (visited[index] || !isBackground(x, y)) return;
            visited[index] = 1;
            queue.push(index);
          };
          for (let x = 0; x < tileSize; x += 1) {
            seed(x, 0);
            seed(x, tileSize - 1);
          }
          for (let y = 0; y < tileSize; y += 1) {
            seed(0, y);
            seed(tileSize - 1, y);
          }
          for (let head = 0; head < queue.length; head += 1) {
            const index = queue[head];
            const x = index % tileSize;
            const y = Math.floor(index / tileSize);
            for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
              const nx = x + dx;
              const ny = y + dy;
              if (nx < 0 || nx >= tileSize || ny < 0 || ny >= tileSize) continue;
              const neighbor = ny * tileSize + nx;
              if (visited[neighbor] || !isBackground(nx, ny)) continue;
              visited[neighbor] = 1;
              queue.push(neighbor);
            }
          }
          for (let y = 0; y < tileSize; y += 1) {
            for (let x = 0; x < tileSize; x += 1) {
              const pos = ((oy + y) * canvas.width + (ox + x)) * 4;
              if (visited[y * tileSize + x]) {
                data[pos + 3] = 0;
              } else {
                const lum = 0.299 * data[pos] + 0.587 * data[pos + 1] + 0.114 * data[pos + 2];
                if (lum < 90) {
                  data[pos] = 255;
                  data[pos + 1] = 255;
                  data[pos + 2] = 255;
                  data[pos + 3] = 245;
                } else {
                  data[pos + 3] = 235;
                }
              }
            }
          }
        }
      }
      g.putImageData(pixels, 0, 0);
      state.aiAtlasGlyphs = canvas;

      // A darkened copy is still useful as a fallback.
      const dark = document.createElement('canvas');
      dark.width = image.width;
      dark.height = image.height;
      const dg = dark.getContext('2d');
      dg.drawImage(image, 0, 0);
      dg.globalCompositeOperation = 'source-atop';
      dg.fillStyle = 'rgba(0, 0, 0, 0.5)';
      dg.fillRect(0, 0, dark.width, dark.height);
      state.aiAtlasDark = dark;
    } catch (error) {
      state.aiAtlasGlyphs = image;
      state.aiAtlasDark = image;
    }
    if (state.view === 'ai') draw();
  };
  image.src = '/api/textures/ai_arrows';
}

function levelTextureVariants(levelId) {
  const placement = mapPlacement(levelId);
  return (placement && placement.texture_variants) || [];
}

function levelTextureLabel(variant) {
  return String(variant || '').split('/').pop().replace('#', ' #');
}

function currentLevelTextureVariant(levelId) {
  const variants = levelTextureVariants(levelId);
  return state.levelTextureVariant.get(levelId) || variants[0] || null;
}

function updateLevelTextureSelect(levelId) {
  const row = $('level-texture-row');
  const select = $('level-texture-select');
  if (!row || !select) return;
  const variants = levelTextureVariants(levelId);
  if (variants.length <= 1) {
    row.classList.add('mode-hidden');
    select.innerHTML = '';
    return;
  }
  row.classList.remove('mode-hidden');
  select.innerHTML = '';
  for (const variant of variants) {
    const option = document.createElement('option');
    option.value = variant;
    option.textContent = levelTextureLabel(variant);
    select.appendChild(option);
  }
  const current = currentLevelTextureVariant(levelId);
  if (current) select.value = current;
}

function redrawLevelTexture(levelId) {
  if (state.view === 'map' && state.style.showMapMinimaps) {
    draw();
  } else if ((state.view === 'level' || state.view === 'ai')
      && state.levelId === levelId) {
    draw();
  }
}

function loadLevelTexture(levelId, variant = null) {
  const variants = levelTextureVariants(levelId);
  if (!variants.length) return;
  const chosen = variant || currentLevelTextureVariant(levelId) || variants[0];
  state.levelTextureVariant.set(levelId, chosen);
  if (state.levelId === levelId) updateLevelTextureSelect(levelId);
  const key = `${levelId}::${chosen}`;
  const cached = state.levelTextureCache.get(key);
  if (cached) {
    state.levelTextures.set(levelId, cached);
    redrawLevelTexture(levelId);
    return;
  }
  if (state.levelTextureLoading.has(key)) return;
  const level = state.levelById.get(levelId);
  if (!level) return;
  state.levelTextureLoading.add(key);
  const image = new Image();
  image.onload = () => {
    state.levelTextureCache.set(key, image);
    state.levelTextureLoading.delete(key);
    if (currentLevelTextureVariant(levelId) !== chosen) return;
    state.levelTextures.set(levelId, image);
    if (state.levelId === levelId) updateLevelTextureSelect(levelId);
    redrawLevelTexture(levelId);
  };
  image.onerror = () => {
    state.levelTextureLoading.delete(key);
    if (state.levelId === levelId) {
      const roots = (state.meta && state.meta.texture_roots) || [];
      toast(roots.length
        ? `Текстура карты не найдена: ${level.name}`
        : 'Папка текстур не найдена — укажите её в панели «Игра / геймдата»');
    }
  };
  image.src = `/api/textures/level/${encodeURIComponent(level.name)}`
    + `?variant=${encodeURIComponent(chosen)}`;
}

function loadAllLevelTextures() {
  for (const level of state.levels) {
    loadLevelTexture(level.id);
  }
}

/* ========================================================================== */
/*  Boot                                                                      */
/* ========================================================================== */

function gamePathValue(meta) {
  return meta.game_path || meta.game_root || meta.gamedata || '';
}

function texturePathValue(meta) {
  const overrides = meta.texture_override || [];
  return overrides[0] || meta.textures || '';
}

function renderGameSelection(meta) {
  $('gamedata-input').value = gamePathValue(meta);
  $('textures-input').value = texturePathValue(meta);
  $('gamedata-error').textContent = '';
  const status = $('gamedata-status');
  if (meta.loaded) {
    status.textContent = meta.fsgame ? 'fsgame.ltx' : 'gamedata';
  } else {
    status.textContent = meta.game_path
      ? 'последний путь — проверьте и загрузите'
      : 'не выбрана';
  }
  status.title = [meta.gamedata, meta.game_root].filter(Boolean).join('\n');
  const roots = meta.texture_roots || [];
  const textureStatus = $('textures-status');
  textureStatus.textContent = roots.length
    ? `найдено папок: ${roots.length}`
    : 'не найдена';
  textureStatus.title = roots.join('\n');
}

function enterSetupMode(meta) {
  renderGameSelection(meta);
  document.body.classList.add('setup-mode');
  $('meta-line').textContent = 'путь к игре не выбран';
}

async function boot() {
  try {
    showLoading('Загрузка…');
    state.meta = await fetchJson('/api/meta');
    renderGameSelection(state.meta);
    if (!state.meta.loaded) {
      enterSetupMode(state.meta);
      hideLoading();
      return;
    }
    document.body.classList.remove('setup-mode');
    showLoading('Загрузка game.graph…');
    state.graph = await fetchJson('/api/game_graph');
    state.maps = await fetchJson('/api/maps');
    buildIndexes();
    buildLevelSelect();
    await loadPresets();
    await loadSpawnList();
    try {
      await loadSmartTerrains();
    } catch (error) {
      console.warn('smart terrains:', error);
      toast(`Смарт-террейны не загружены: ${error.message}`);
    }
    try {
      await loadSimulation();
    } catch (error) {
      console.warn('simulation:', error);
    }
    try {
      await loadSpawnCategories();
    } catch (error) {
      console.warn('spawn categories:', error);
    }
    try {
      await loadSpawnObjects();
    } catch (error) {
      console.warn('spawn objects:', error);
      toast(`Спавн-объекты не загружены: ${error.message}`);
    }
    loadWorldMap();
    loadAITexture();
    state.levelId = null;
    $('level-select').value = '';
    setView('map');
    loadAllNames();
    updateMetaLine();
    hideLoading();
  } catch (error) {
    console.error(error);
    hideLoading();
    toast(`Ошибка загрузки: ${error.message}`);
    $('meta-line').textContent = String(error.message || error);
  }
}

async function applyGamedata() {
  const input = $('gamedata-input');
  const status = $('gamedata-status');
  const errorBox = $('gamedata-error');
  const value = input.value.trim();
  const textures = $('textures-input').value.trim();
  errorBox.textContent = '';
  if (!value) {
    status.textContent = 'не выбрана';
    errorBox.textContent = 'Укажите папку игры или gamedata.';
    toast('Укажите папку игры или gamedata');
    return;
  }
  status.textContent = 'проверка…';
  $('gamedata-apply').disabled = true;
  try {
    const response = await fetch('/api/gamedata', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ path: value, textures }),
    });
    let payload = null;
    try {
      payload = await response.json();
    } catch (error) {
      payload = { error: String(error) };
    }
    if (!response.ok) throw new Error(payload.error || `${response.status}`);
    status.textContent = payload.saved ? 'загружено' : 'загружено (settings не сохранён)';
    showLoading('Переключение геймдаты…');
    setTimeout(() => window.location.reload(), 250);
  } catch (error) {
    status.textContent = 'ошибка';
    errorBox.textContent = String(error.message || error);
    toast(`Игра не загружена: ${error.message}`);
    $('gamedata-apply').disabled = false;
  }
}

async function browseFolder(inputId, statusId, title) {
  const input = $(inputId);
  const status = statusId ? $(statusId) : null;
  if (status) status.textContent = 'открываю диалог…';
  try {
    const response = await fetch('/api/pick-folder', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ initial: input.value.trim(), title }),
    });
    let payload = null;
    try {
      payload = await response.json();
    } catch (error) {
      payload = { error: String(error) };
    }
    if (!response.ok) throw new Error(payload.error || `${response.status}`);
    if (payload.path) {
      input.value = payload.path;
      if (status) status.textContent = '';
    } else if (status) {
      status.textContent = 'выбор отменён';
    }
  } catch (error) {
    if (status) status.textContent = 'диалог недоступен';
    toast(`Не удалось открыть выбор папки: ${error.message}`);
  }
}

function buildIndexes() {
  state.vertices = state.graph.vertices;
  state.levels = state.graph.levels;
  state.levelById = new Map(state.levels.map((level) => [level.id, level]));
  state.levelVertices = new Map();
  state.levelCenters = new Map();
  state.levelStats = new Map((state.graph.level_stats || []).map((item) => [item.id, item]));
  state.adjacency = state.vertices.map((vertex) => vertex.edges || []);
  state.edgeSet = new Set();
  state.oneWaySet = new Set();
  for (const vertex of state.vertices) {
    for (const [target] of vertex.edges || []) {
      state.edgeSet.add(`${vertex.id},${target}`);
    }
  }
  for (const edge of state.graph.one_way || []) {
    state.oneWaySet.add(`${edge.from},${edge.to}`);
  }
  const sums = new Map();
  for (const vertex of state.vertices) {
    if (!state.levelVertices.has(vertex.level)) {
      state.levelVertices.set(vertex.level, []);
    }
    state.levelVertices.get(vertex.level).push(vertex.id);
    const sum = sums.get(vertex.level) || [0, 0, 0];
    sum[0] += vertex.global[0];
    sum[1] += vertex.global[1];
    sum[2] += vertex.global[2];
    sums.set(vertex.level, sum);
  }
  for (const [levelId, sum] of sums) {
    const count = state.levelVertices.get(levelId).length || 1;
    state.levelCenters.set(levelId, [sum[0] / count, sum[1] / count, sum[2] / count]);
  }
  state.levelLinks = state.graph.level_links || [];
}

function buildLevelSelect() {
  const select = $('level-select');
  select.innerHTML = '';
  const placeholder = document.createElement('option');
  placeholder.value = '';
  placeholder.textContent = '— выберите уровень —';
  select.appendChild(placeholder);
  for (const level of state.levels) {
    const stats = state.levelStats.get(level.id) || {};
    const option = document.createElement('option');
    option.value = String(level.id);
    option.textContent = `${level.name}  ·  ${stats.vertices ?? '?'} v`;
    select.appendChild(option);
  }
  select.value = state.levelId == null ? '' : String(state.levelId);
  select.addEventListener('change', () => {
    if (!select.value) return;
    const levelId = Number(select.value);
    if (levelId !== state.levelId) {
      setLevel(levelId);
    }
    if (state.view !== 'level' && state.view !== 'ai') setView('level');
  });
}

function updateMetaLine() {
  const meta = state.meta;
  if (!meta) return;
  $('meta-line').textContent =
    `${meta.vertex_count} вершин · ${meta.edge_count} рёбер · ` +
    `${meta.levels.length} уровней · one-way ${meta.one_way} · ` +
    meta.graph_sha256.slice(0, 12) + '…';
}

/* ========================================================================== */
/*  Smart terrains / respawners                                               */
/* ========================================================================== */

async function loadSmartTerrains() {
  const payload = await fetchJson('/api/smart_terrains');
  state.smartTerrains = payload.smart_terrains || [];
  state.respawners = payload.respawners || [];
  state.smartByName = new Map(state.smartTerrains.map((item) => [item.name, item]));
  state.smartCounts = payload.counts || null;
  buildSmartTerrainSelects();
}

async function loadSimulation() {
  const payload = await fetchJson('/api/simulation');
  state.simulation = payload || null;
  const links = payload?.links || [];
  const showSim = $('show-sim-links');
  const label = $('sim-links-label');
  if (showSim) {
    showSim.disabled = !links.length;
    if (!links.length) showSim.checked = false;
  }
  if (label) {
    label.classList.toggle('muted', !links.length);
    label.title = links.length
      ? `Цели смарт-террейнов: ${links.length}`
      : 'Цели смарт-террейнов есть только в CS';
  }
  state.style.showSimLinks = !!showSim?.checked;
  updateLayerBadges();
}

async function loadSpawnCategories() {
  const payload = await fetchJson('/api/spawn_categories');
  state.spawnCategories = payload || null;
  state.style.spawnVisibility = state.style.spawnVisibility || {};
  for (const category of payload?.categories || []) {
    if (!(category.id in state.style.spawnVisibility)) {
      state.style.spawnVisibility[category.id] = false;
    }
  }
  renderSpawnCategoryControls();
  if (payload?.error) {
    toast(`spawn_categories.json: ${payload.error}`);
  }
}

function renderSpawnCategoryControls() {
  const container = $('spawn-category-controls');
  if (!container) return;
  container.innerHTML = '';
  for (const category of state.spawnCategories?.categories || []) {
    const label = document.createElement('label');
    const input = document.createElement('input');
    input.type = 'checkbox';
    input.dataset.category = category.id;
    input.checked = !!state.style.spawnVisibility?.[category.id];
    input.addEventListener('input', () => {
      state.style.spawnVisibility = state.style.spawnVisibility || {};
      state.style.spawnVisibility[category.id] = input.checked;
      saveStyle();
      draw();
    });
    label.appendChild(input);
    label.append(` ${category.label || category.id}`);
    container.appendChild(label);
  }
}

async function loadSpawnList() {
  const payload = await fetchJson('/api/spawns');
  state.spawnFiles = payload.spawns || [];
  state.spawnFile = payload.active || null;
  const select = $('spawn-select');
  if (!select) return;
  select.innerHTML = '';
  if (!state.spawnFiles.length) {
    const option = document.createElement('option');
    option.value = '';
    option.textContent = 'level.spawn (fallback)';
    select.appendChild(option);
    select.value = '';
    return;
  }
  for (const spawn of state.spawnFiles) {
    const option = document.createElement('option');
    option.value = spawn.name;
    option.textContent = `${spawn.name} · ${(spawn.size / (1024 * 1024)).toFixed(1)} МБ`;
    select.appendChild(option);
  }
  if (state.spawnFile) select.value = state.spawnFile;
}

async function selectSpawn(name) {
  const response = await fetch('/api/spawns', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name }),
  });
  let payload = null;
  try {
    payload = await response.json();
  } catch (error) {
    payload = { error: String(error) };
  }
  if (!response.ok) throw new Error(payload.error || String(response.status));
  state.spawnFile = payload.active || name;
  showLoading('Перечитываю спавн…');
  try {
    await loadSmartTerrains();
    await loadSimulation();
    await loadSpawnObjects();
    draw();
    toast(`Спавн: ${state.spawnFile}`);
  } finally {
    hideLoading();
  }
}

async function loadSpawnObjects() {
  const payload = await fetchJson('/api/spawn_objects');
  state.spawnObjects = payload.objects || [];
  state.spawnCounts = payload.counts || null;
  state.spawnSource = payload.source_name || payload.source || '';
  const source = $('spawn-source');
  if (source) source.textContent = state.spawnSource;
  const status = $('spawn-status');
  if (status) {
    const counts = state.spawnCounts || {};
    const allParts = Object.entries(counts)
      .sort((a, b) => b[1] - a[1])
      .map(([key, value]) => `${spawnCategoryLabel(key)} ${value}`);
    const parts = allParts.slice(0, 5);
    status.textContent = `${state.spawnObjects.length} объектов (${state.spawnSource})` +
      (parts.length ? ` · ${parts.join(' · ')}${allParts.length > parts.length ? ' …' : ''}` : '');
    status.title = allParts.join(' · ');
  }
}

function smartTerrainOption(item) {
  const type = smartTerrainTypeLabel(item.type);
  const capacity = item.capacity == null ? '?' : String(Math.round(item.capacity));
  return `${item.name} · ${type} · cap ${capacity}`;
}

function buildSmartTerrainSelects() {
  const start = $('st-start');
  const target = $('st-target');
  if (!start || !target) return;
  start.innerHTML = '';
  target.innerHTML = '';
  const levels = [...state.levels].sort((a, b) => a.id - b.id);
  for (const level of levels) {
    const items = state.smartTerrains.filter((item) => item.level === level.id);
    if (!items.length) continue;
    const groupStart = document.createElement('optgroup');
    groupStart.label = level.name;
    const groupTarget = document.createElement('optgroup');
    groupTarget.label = level.name;
    for (const item of items) {
      for (const group of [groupStart, groupTarget]) {
        const option = document.createElement('option');
        option.value = item.name;
        option.textContent = smartTerrainOption(item);
        group.appendChild(option);
      }
    }
    start.appendChild(groupStart);
    target.appendChild(groupTarget);
  }

  const usable = state.smartTerrains.filter((item) => item.vertex != null);
  const lagers = usable.filter((item) => item.type === 'general_lager');
  const defaults = lagers.length >= 2 ? lagers : usable;
  const first = defaults[0] || null;
  const second = defaults.find((item) => item !== first) || first;
  if (first) start.value = first.name;
  if (second) target.value = second.name;
  updateSmartLabels();
}

function updateSmartLabels() {
  const start = state.smartByName.get($('st-start')?.value);
  const target = state.smartByName.get($('st-target')?.value);
  $('st-start-label').textContent = start
    ? `${start.name} · v${start.vertex} (${fmt(start.distance ?? 0)} м)`
    : '—';
  $('st-target-label').textContent = target
    ? `${target.name} · v${target.vertex} (${fmt(target.distance ?? 0)} м)`
    : '—';
}

function setSmartRouteStatus(text, className = 'muted') {
  const node = $('st-status');
  if (!node) return;
  node.className = `hint ${className}`.trim();
  node.textContent = text;
}

function buildSmartRoute() {
  const from = state.smartByName.get($('st-start')?.value);
  const to = state.smartByName.get($('st-target')?.value);
  if (!from || !to) {
    setSmartRouteStatus('Выберите стартовый и целевой смарт-террейн.', 'fail');
    return;
  }
  if (from.vertex == null || to.vertex == null) {
    setSmartRouteStatus('У выбранного ST нет ближайшего граф-поинта.', 'fail');
    return;
  }
  state.smartRoute = { from: from.name, to: to.name };
  state.start = from.vertex;
  state.target = to.vertex;
  $('start-label').textContent = `v${from.vertex} · ST ${from.name}`;
  $('target-label').textContent = `v${to.vertex} · ST ${to.name}`;
  setSmartRouteStatus(
    `${from.name} [${from.type || '?'}] → ${to.name} [${to.type || '?'}]\n` +
    `граф-поинты: v${from.vertex} (${fmt(from.distance ?? 0)} м) → ` +
    `v${to.vertex} (${fmt(to.distance ?? 0)} м)`,
    'ok',
  );
  if (state.view !== 'map') setView('map');
  runPath();
}

function clearSmartRoute() {
  state.smartRoute = null;
  setSmartRouteStatus(
    'Точки ST и респавнеров видны на общей карте и в просмотре уровня. ' +
    'Маршрут приближённый: от ближайшего граф-поинта стартового ST до ближайшего ' +
    'граф-поинта цели.',
    'muted',
  );
  clearSimulation();
}

function hiddenIndoorLevel(levelId) {
  if (state.view !== 'map' || state.style.showUnderground) return false;
  const placement = mapPlacement(levelId);
  return !placement || !placement.placed;
}

function smartTerrainScreen(item) {
  if (!item || !['map', 'level', 'ai'].includes(state.view)) {
    return { x: 0, y: 0, visible: false };
  }
  if (hiddenIndoorLevel(item.level)) {
    return { x: 0, y: 0, visible: false };
  }
  return vertexScreenPosition({ level: item.level, local: item.pos });
}

function nearestSmartTerrain(screenXValue, screenYValue, maxDistance = 10) {
  if (!['map', 'level', 'ai'].includes(state.view) || !state.style.showSmartTerrains) return null;
  let best = null;
  let bestDistance = maxDistance;
  for (const item of state.smartTerrains) {
    const pos = smartTerrainScreen(item);
    if (!pos.visible) continue;
    const distance = Math.hypot(pos.x - screenXValue, pos.y - screenYValue);
    if (distance < bestDistance) {
      bestDistance = distance;
      best = item;
    }
  }
  return best;
}

function nearestRespawner(screenXValue, screenYValue, maxDistance = 10) {
  if (!['map', 'level', 'ai'].includes(state.view) || !state.style.showRespawners) return null;
  let best = null;
  let bestDistance = maxDistance;
  for (const item of state.respawners) {
    const pos = smartTerrainScreen(item);
    if (!pos.visible) continue;
    const distance = Math.hypot(pos.x - screenXValue, pos.y - screenYValue);
    if (distance < bestDistance) {
      bestDistance = distance;
      best = item;
    }
  }
  return best;
}

/* ========================================================================== */
/*  Presets / masks                                                           */
/* ========================================================================== */

async function loadPresets() {
  const payload = await fetchJson('/api/presets');
  const presets = payload.presets || [];
  const select = $('preset-select');
  select.innerHTML = '';
  for (const preset of presets) {
    const option = document.createElement('option');
    option.value = preset.id;
    option.textContent = preset.used_by?.length
      ? `${preset.label}  ·  ${preset.used_by.slice(0, 2).join(', ')}`
      : preset.label;
    select.appendChild(option);
  }
  select.addEventListener('change', () => {
    const preset = presets.find((item) => item.id === select.value);
    if (!preset) return;
    state.presetId = preset.id;
    $('mask-input').value = preset.masks.map((mask) => mask.join(',')).join('; ');
    applyMaskInput();
  });
  const initial = presets.find((item) => item.id === 'flesh_terrain')
    || presets.find((item) => item.id === 'all-255')
    || presets[0];
  if (initial) {
    select.value = initial.id;
    state.presetId = initial.id;
    $('mask-input').value = initial.masks.map((mask) => mask.join(',')).join('; ');
    applyMaskInput();
  }
}

function parseMasks(text) {
  const masks = [];
  for (const chunk of String(text).split(';')) {
    const values = chunk.split(',').map((part) => Number(part.trim()));
    if (values.length !== 4) continue;
    if (values.some((value) => !Number.isFinite(value) || value < 0 || value > 255)) continue;
    masks.push(values.map((value) => Math.round(value)));
  }
  return masks;
}

function applyMaskInput() {
  const masks = parseMasks($('mask-input').value);
  if (!masks.length) {
    $('mask-status').textContent = 'нет валидных масок';
    return;
  }
  state.masks = masks;
  state.filterMasks = true;
  state.path = null;
  state.reachable = null;
  state.fail = null;
  state.anim = null;
  $('btn-animate').disabled = true;
  $('mask-status').textContent = `${masks.length} маска(и)`;
  updateResult('Маска применена. Постройте путь.', 'muted');
  draw();
}

function maskMatch(vertex, masks) {
  for (const mask of masks) {
    let ok = true;
    for (let index = 0; index < 4; index += 1) {
      if (mask[index] !== 255 && mask[index] !== vertex.types[index]) {
        ok = false;
        break;
      }
    }
    if (ok) return true;
  }
  return false;
}

function vertexFillColor(matched, restricted, transition, normalColor) {
  // ``restricted`` here means the restricted highlight is enabled; the mask
  // only dims the fill and does not erase the "restricted" signal.
  if (restricted) {
    return matched ? COLORS.restricted : 'rgba(255, 107, 107, 0.55)';
  }
  if (!matched) return COLORS.vertexDim;
  if (transition) return COLORS.transition;
  return normalColor;
}

/* ========================================================================== */
/*  View / transform                                                          */
/* ========================================================================== */

function updateModeUI() {
  const mode = state.view === 'ai' ? 'level' : state.view;
  const show = (id, visible) => {
    const node = $(id);
    if (node) node.classList.toggle('mode-hidden', !visible);
  };
  const layerMode = mode === 'map' || mode === 'level';
  show('panel-layers', layerMode);
  show('layer-map', mode === 'map');
  show('layer-level', mode === 'level');
  show('layer-graph', layerMode);
  show('layer-ai', mode === 'level');
  show('layer-smart', layerMode);
  show('layer-respawn', layerMode);
  show('layer-spawn', layerMode);
  show('panel-simulation', layerMode);
  show('panel-inspector', true);
  show('panel-sizes', true);
  const layersTitle = $('layers-title');
  if (layersTitle) {
    layersTitle.textContent = mode === 'map'
      ? 'Слои общей карты'
      : mode === 'level' ? 'Слои уровня' : 'Слои';
  }
  updateLayerBadges();
  const hints = {
    map: '«Общая карта» — стартовый режим. Раскройте слой слева или кликните по подписи уровня.',
    level: 'Подробный просмотр уровня: включайте слои и их подписи в панели «Слои».',
    ai: 'AI-сетка включена поверх подробного просмотра уровня.',
    all: 'Все уровни сеткой; переходы между уровнями показаны стрелками.',
    world: 'Топология уровней: только узлы уровней и направленные связи.',
  };
  if ($('view-hint')) $('view-hint').textContent = hints[state.view] || '';
}

function setView(view) {
  const visual = view === 'ai' ? 'level' : view;
  state.view = view;
  const sidebar = $('sidebar');
  if (sidebar) sidebar.scrollTop = 0;
  for (const id of ['all', 'map', 'level', 'world']) {
    $(`view-${id}`).classList.toggle('active', id === visual);
  }
  if ($('show-ai-layer')) $('show-ai-layer').checked = view === 'ai';
  $('level-select').disabled = view === 'world' || view === 'all' || view === 'map';

  if (view === 'map') {
    state.levelId = null;
    state.selected = null;
    clearObjectSelection();
    $('level-select').value = '';
    if (state.style.showMapMinimaps) loadAllLevelTextures();
    updateModeUI();
    fitMap();
    return;
  }
  if (view === 'level' || view === 'ai') {
    if (state.levelId == null) {
      const first = state.levels[0];
      if (first) {
        state.levelId = first.id;
        $('level-select').value = String(first.id);
        loadLevelTexture(first.id);
        loadNames(first.id);
      }
    }
    updateModeUI();
    updateLevelTextureSelect(state.levelId);
    fit();
    return;
  }
  updateModeUI();
  draw();
}

function currentLevelName() {
  return state.levelById.get(state.levelId)?.name || '';
}

function levelBounds(levelId) {
  const vertices = state.levelVertices.get(levelId) || [];
  let minX = Infinity, minZ = Infinity, maxX = -Infinity, maxZ = -Infinity;
  for (const id of vertices) {
    const vertex = state.vertices[id];
    minX = Math.min(minX, vertex.local[0]);
    maxX = Math.max(maxX, vertex.local[0]);
    minZ = Math.min(minZ, vertex.local[2]);
    maxZ = Math.max(maxZ, vertex.local[2]);
  }
  if (!Number.isFinite(minX)) return { minX: -10, maxX: 10, minZ: -10, maxZ: 10 };
  return { minX, maxX, minZ, maxZ };
}

function aiBounds() {
  if (!state.ai) return null;
  const h = state.ai.header;
  return {
    minX: h.min[0],
    maxX: h.max[0],
    minZ: h.min[2],
    maxZ: h.max[2],
  };
}

function fit() {
  if (state.view === 'map') {
    fitMap();
    return;
  }
  if (state.view === 'world' || state.view === 'all') {
    draw();
    return;
  }
  let bounds;
  if (state.view === 'world') {
    let minX = Infinity, minZ = Infinity, maxX = -Infinity, maxZ = -Infinity;
    for (const vertex of state.vertices) {
      minX = Math.min(minX, vertex.global[0]);
      maxX = Math.max(maxX, vertex.global[0]);
      minZ = Math.min(minZ, vertex.global[2]);
      maxZ = Math.max(maxZ, vertex.global[2]);
    }
    bounds = { minX, maxX, minZ, maxZ };
  } else {
    bounds = (state.view === 'ai' && aiBounds()) || levelBounds(state.levelId);
    const graphBounds = levelBounds(state.levelId);
    if (state.view === 'ai' && state.ai) {
      bounds = {
        minX: Math.min(bounds.minX, graphBounds.minX),
        maxX: Math.max(bounds.maxX, graphBounds.maxX),
        minZ: Math.min(bounds.minZ, graphBounds.minZ),
        maxZ: Math.max(bounds.maxZ, graphBounds.maxZ),
      };
    }
  }
  const width = Math.max(1, bounds.maxX - bounds.minX);
  const height = Math.max(1, bounds.maxZ - bounds.minZ);
  const left = state.width > 760 ? 340 : 0;
  const scale = Math.min(
    Math.max(40, state.width - left - 24) * 0.94 / width,
    Math.max(40, state.height - 40) * 0.86 / height,
  );
  state.transform.scale = Math.max(0.001, scale);
  state.transform.cx = (bounds.minX + bounds.maxX) / 2;
  state.transform.cz = (bounds.minZ + bounds.maxZ) / 2;
  draw();
}

function screenX(worldX) {
  return (worldX - state.transform.cx) * state.transform.scale + state.screenCx;
}

function screenY(worldZ) {
  return -(worldZ - state.transform.cz) * state.transform.scale + state.height / 2;
}

function world(screenXValue, screenYValue) {
  return {
    x: (screenXValue - state.screenCx) / state.transform.scale + state.transform.cx,
    z: -(screenYValue - state.height / 2) / state.transform.scale + state.transform.cz,
  };
}

function resizeCanvas() {
  state.dpr = window.devicePixelRatio || 1;
  state.width = window.innerWidth;
  state.height = window.innerHeight;
  state.allCells = null;
  state.allCellsKey = null;
  const left = state.width > 760 ? 340 : 0;
  state.screenCx = left + Math.max(1, state.width - left - 20) / 2;
  canvas.width = Math.max(1, Math.round(state.width * state.dpr));
  canvas.height = Math.max(1, Math.round(state.height * state.dpr));
  canvas.style.width = `${state.width}px`;
  canvas.style.height = `${state.height}px`;
  ctx.setTransform(state.dpr, 0, 0, state.dpr, 0, 0);
  if (state.view === 'map' && state.maps) {
    state.mapView = null;
    fitMap();
  } else {
    draw();
  }
}

/* ========================================================================== */
/*  Drawing                                                                   */
/* ========================================================================== */

function draw() {
  ctx.setTransform(state.dpr, 0, 0, state.dpr, 0, 0);
  ctx.fillStyle = COLORS.bg;
  ctx.fillRect(0, 0, state.width, state.height);
  if (!state.graph) return;
  if (state.view === 'world') {
    drawWorld();
  } else if (state.view === 'all') {
    drawAll();
  } else if (state.view === 'map') {
    drawMapView();
  } else if (state.view === 'ai') {
    drawAIMap();
  } else {
    drawLevel();
  }
  drawOverlayInfo();
}

function hasCrossEdge(vertex, levelId) {
  return vertex.edges.some(([target]) => state.vertices[target].level !== levelId);
}

function vertexIsRestricted(vertex) {
  return vertex.types[1] !== 0;
}

function vertexIsTransition(vertex) {
  // A level transition is a graph vertex with an edge to another level.
  // Do not use types[0] === 0: CS/CoP leave tVertexTypes[0] zero for every
  // vertex, while SoC-style data also uses zero for ordinary special graph points.
  return hasCrossEdge(vertex, vertex.level);
}

function vertexVisible(vertex) {
  if (state.style.showVertices) return true;
  return (vertexIsRestricted(vertex) && state.style.showRestricted)
    || (vertexIsTransition(vertex) && state.style.showTransitions);
}

function vertexLabelsPossible() {
  return state.style.showVertices
    || state.style.showRestricted
    || state.style.showTransitions;
}

function drawLevelBackdrop() {
  if (!state.style.showLevelBg) return;
  const image = state.levelTextures.get(state.levelId);
  const placement = mapPlacement(state.levelId);
  if (!image || !placement || !placement.bound_rect) return;
  const bound = placement.bound_rect;
  const x = screenX(bound[0]);
  const y = screenY(bound[3]);
  const width = (bound[2] - bound[0]) * state.transform.scale;
  const height = (bound[3] - bound[1]) * state.transform.scale;
  if (width <= 0 || height <= 0) return;
  ctx.save();
  ctx.globalAlpha = state.style.bgOpacity;
  ctx.drawImage(image, x, y, width, height);
  ctx.restore();
}

function drawLevel() {
  const levelId = state.levelId;
  const levelName = currentLevelName();
  const levelIds = state.levelVertices.get(levelId) || [];
  const showEdges = state.style.showEdges;
  const showVertices = state.style.showVertices;
  const showRestricted = state.style.showRestricted;
  const showTransitions = state.style.showTransitions;
  const showOneWay = state.style.showOneWay;
  const filter = state.filterMasks && state.masks.length > 0;
  const showGraph = state.style.showGameGraph;

  drawLevelBackdrop();

  if (showGraph && (showEdges || showOneWay)) {
    ctx.lineWidth = state.style.edgeWidth;
    for (const id of levelIds) {
      const vertex = state.vertices[id];
      const dim = filter && !maskMatch(vertex, state.masks);
      for (const [target, distance] of vertex.edges) {
        const other = state.vertices[target];
        if (!other || other.level !== levelId) continue;
        const oneWay = state.oneWaySet.has(`${id},${target}`);
        if (!showEdges && !(oneWay && showOneWay)) continue;
        if (oneWay) {
          ctx.strokeStyle = showOneWay ? 'rgba(255, 180, 84, 0.62)' : COLORS.edge;
        } else {
          ctx.strokeStyle = dim ? 'rgba(120, 155, 190, 0.10)' : COLORS.edge;
        }
        const x1 = screenX(vertex.local[0]);
        const y1 = screenY(vertex.local[2]);
        const x2 = screenX(other.local[0]);
        const y2 = screenY(other.local[2]);
        ctx.beginPath();
        ctx.moveTo(x1, y1);
        ctx.lineTo(x2, y2);
        ctx.stroke();
        if (oneWay && showOneWay && state.transform.scale > 0.35) {
          drawArrow(x1, y1, x2, y2, 'rgba(255, 180, 84, 0.9)', edgeArrowSize(4));
        }
      }
    }
  }

  // Path / reachable overlays are drawn under the vertices.
  if (showGraph) {
    drawPathOverlay();
    drawReachableOverlay();
  }

  if (showGraph) {
    for (const id of levelIds) {
      const vertex = state.vertices[id];
      const restricted = vertexIsRestricted(vertex);
      const transition = vertexIsTransition(vertex);
      const highlightRestricted = restricted && showRestricted;
      const highlightTransition = transition && showTransitions;
      if (!showVertices && !highlightRestricted && !highlightTransition) continue;
      const matched = !filter || maskMatch(vertex, state.masks);
      const x = screenX(vertex.local[0]);
      const y = screenY(vertex.local[2]);
      if (x < -20 || x > state.width + 20 || y < -20 || y > state.height + 20) continue;
      const radius = clamp(2.4 + Math.log10(state.transform.scale + 1) * 1.8, 2.2, 6.2)
        * state.style.vertexScale;
      ctx.beginPath();
      ctx.arc(x, y, radius, 0, Math.PI * 2);
      ctx.fillStyle = vertexFillColor(
        matched, highlightRestricted, highlightTransition, COLORS.vertex);
      ctx.fill();
      if (highlightTransition && matched) {
        ctx.strokeStyle = 'rgba(87, 214, 210, 0.65)';
        ctx.lineWidth = state.style.edgeWidth;
        ctx.beginPath();
        ctx.arc(x, y, radius + 2.5 * state.style.vertexScale, 0, Math.PI * 2);
        ctx.stroke();
      }
      if (!matched) {
        ctx.strokeStyle = 'rgba(255, 120, 120, 0.35)';
        ctx.lineWidth = state.style.edgeWidth;
        ctx.beginPath();
        ctx.arc(x, y, radius + 1.5 * state.style.vertexScale, 0, Math.PI * 2);
        ctx.stroke();
      }
    }
  }

  if (showGraph) {
    drawMarkers();
    if (state.style.showNames && vertexLabelsPossible()) {
      drawVertexNames(levelId);
    }
    drawFailOverlay();
  }
  drawSpawnObjects();
  drawSimulationLinks();
  drawSmartTerrains();
  drawRespawners();
}

function drawWorld() {
  const showOneWay = state.style.showOneWay;
  const positions = levelMapLayout();
  state.levelMapPositions = positions;

  const pairSeen = new Set();
  for (const link of state.levelLinks) {
    const from = positions.get(link.from_level);
    const to = positions.get(link.to_level);
    if (!from || !to) continue;
    const reverse = state.levelLinks.find((item) =>
      item.from_level === link.to_level && item.to_level === link.from_level);
    const key = [link.from_level, link.to_level].sort((a, b) => a - b).join('-');
    if (pairSeen.has(key)) continue;
    pairSeen.add(key);
    const oneWay = !reverse;
    let x1 = from.x;
    let y1 = from.y;
    let x2 = to.x;
    let y2 = to.y;
    const dx = x2 - x1;
    const dy = y2 - y1;
    const len = Math.hypot(dx, dy) || 1;
    const off = reverse ? 4 : 0;
    const px = -dy / len;
    const py = dx / len;
    x1 += px * off;
    y1 += py * off;
    x2 += px * off;
    y2 += py * off;
    ctx.strokeStyle = oneWay && showOneWay
      ? 'rgba(255, 180, 84, 0.8)'
      : 'rgba(94, 200, 255, 0.38)';
    ctx.lineWidth = (oneWay && showOneWay ? 1.6 : 1) * state.style.edgeWidth;
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
    ctx.stroke();
    if (oneWay) {
      drawArrow(x1, y1, x2, y2, 'rgba(255, 180, 84, 0.9)', edgeArrowSize(5));
    }
    if (link.count > 1) {
      const mx = (x1 + x2) / 2;
      const my = (y1 + y2) / 2;
      ctx.font = '9px Segoe UI, Arial';
      ctx.fillStyle = oneWay && showOneWay ? '#ffd08a' : COLORS.muted;
      ctx.textAlign = 'center';
      ctx.fillText(String(link.count), mx, my - 3);
    }
  }

  // Level nodes.
  for (const level of state.levels) {
    const pos = positions.get(level.id);
    const stats = state.levelStats.get(level.id) || {};
    const active = level.id === state.levelId;
    ctx.beginPath();
    ctx.arc(pos.x, pos.y, active ? 10 : 7, 0, Math.PI * 2);
    ctx.fillStyle = active ? levelColor(level.id) : 'rgba(20, 30, 42, 0.96)';
    ctx.fill();
    ctx.strokeStyle = levelColor(level.id);
    ctx.lineWidth = active ? 2 : 1.2;
    ctx.stroke();
    ctx.font = `${active ? 'bold ' : ''}12px Segoe UI, Arial`;
    ctx.fillStyle = COLORS.text;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(level.name, pos.x, pos.y - 16);
    ctx.font = '10px Segoe UI, Arial';
    ctx.fillStyle = COLORS.muted;
    ctx.fillText(`${stats.vertices ?? 0} v`, pos.x, pos.y + 17);
    if (state.start != null && state.vertices[state.start].level === level.id) {
      ctx.strokeStyle = COLORS.start;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(pos.x, pos.y, active ? 16 : 13, 0, Math.PI * 2);
      ctx.stroke();
    }
    if (state.target != null && state.vertices[state.target].level === level.id) {
      ctx.strokeStyle = COLORS.target;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(pos.x, pos.y, active ? 20 : 17, 0, Math.PI * 2);
      ctx.stroke();
    }
  }
  ctx.textAlign = 'start';
  ctx.textBaseline = 'alphabetic';
}

function levelMapLayout() {
  const n = Math.max(1, state.levels.length);
  const cx = (state.width + 340) / 2;
  const cy = state.height / 2;
  const radius = Math.max(120, Math.min((state.width - 340) / 2 - 70, state.height * 0.36));
  const map = new Map();
  state.levels.forEach((level, index) => {
    const angle = -Math.PI / 2 + (2 * Math.PI * index) / n;
    map.set(level.id, {
      x: cx + Math.cos(angle) * radius,
      y: cy + Math.sin(angle) * radius,
    });
  });
  return map;
}

function allLayout() {
  const key = `${state.width}x${state.height}`;
  if (state.allCells && state.allCellsKey === key) {
    return state.allCells;
  }
  const levels = state.levels;
  const left = state.width > 760 ? 348 : 8;
  const right = state.width - 14;
  const top = 14;
  const bottom = state.height - 14;
  const availW = Math.max(200, right - left);
  const availH = Math.max(200, bottom - top);
  const n = Math.max(1, levels.length);
  let cols = Math.ceil(Math.sqrt(n * (availW / availH)));
  cols = clamp(cols, 3, 6);
  const rows = Math.ceil(n / cols);
  const cellW = availW / cols;
  const cellH = availH / rows;
  const cells = new Map();
  levels.forEach((level, index) => {
    const column = index % cols;
    const row = Math.floor(index / cols);
    const x = left + column * cellW;
    const y = top + row * cellH;
    const header = 20;
    const pad = 6;
    const inner = {
      x: x + pad,
      y: y + header,
      w: cellW - pad * 2,
      h: cellH - header - pad,
    };
    const bounds = levelBounds(level.id);
    const width = Math.max(1, bounds.maxX - bounds.minX);
    const height = Math.max(1, bounds.maxZ - bounds.minZ);
    const scale = Math.min(inner.w / width, inner.h / height) * 0.9;
    const cx = (bounds.minX + bounds.maxX) / 2;
    const cz = (bounds.minZ + bounds.maxZ) / 2;
    cells.set(level.id, {
      x, y, w: cellW, h: cellH, inner, scale, cx, cz,
      screenCx: inner.x + inner.w / 2,
      screenCy: inner.y + inner.h / 2,
      header,
    });
  });
  state.allCells = cells;
  state.allCellsKey = key;
  return cells;
}

function allScreen(vertex, cells = state.allCells) {
  const cell = cells?.get(vertex.level);
  if (!cell) return { x: 0, y: 0, visible: false };
  return {
    x: cell.screenCx + (vertex.local[0] - cell.cx) * cell.scale,
    y: cell.screenCy - (vertex.local[2] - cell.cz) * cell.scale,
    visible: true,
  };
}

function mapPlacement(levelId) {
  const level = state.levelById.get(levelId);
  if (!level || !state.maps?.levels) return null;
  return state.maps.levels[level.name] || null;
}

function mapGlobalRect() {
  return state.maps?.global_map?.bound_rect || state.worldMapRect;
}

function mapPointFor(levelId, x, z) {
  const placement = mapPlacement(levelId);
  if (!placement || !placement.placed) return null;
  const bound = placement.bound_rect;
  const global = placement.global_rect;
  const nx = (x - bound[0]) / (bound[2] - bound[0]);
  const ny = 1 - (z - bound[1]) / (bound[3] - bound[1]);
  return {
    mx: global[0] + nx * (global[2] - global[0]),
    my: global[1] + ny * (global[3] - global[1]),
  };
}

function mapScreenX(mx) {
  return (mx - state.mapView.cx) * state.mapView.scale + state.mapView.screenCx;
}

function mapScreenY(my) {
  return (my - state.mapView.cy) * state.mapView.scale + state.mapView.screenCy;
}

function mapInverse(sx, sy) {
  return {
    mx: (sx - state.mapView.screenCx) / state.mapView.scale + state.mapView.cx,
    my: (sy - state.mapView.screenCy) / state.mapView.scale + state.mapView.cy,
  };
}

function fitMap() {
  if (!state.maps) {
    drawAll();
    return;
  }
  const global = mapGlobalRect();
  const indoorWidth = state.style.showUnderground && state.width > 1000 ? 220 : 0;
  const left = state.width > 760 ? 348 : 8;
  const right = state.width - 14 - indoorWidth;
  const top = 14;
  const bottom = state.height - 14;
  const availW = Math.max(120, right - left);
  const availH = Math.max(120, bottom - top);
  const mapW = Math.max(1, global[2] - global[0]);
  const mapH = Math.max(1, global[3] - global[1]);
  const scale = Math.min(availW / mapW, availH / mapH) * 0.98;
  state.mapView = {
    scale,
    cx: (global[0] + global[2]) / 2,
    cy: (global[1] + global[3]) / 2,
    screenCx: left + availW / 2,
    screenCy: top + availH / 2,
  };
  draw();
}

function mapRectScreen(rect) {
  const x0 = mapScreenX(rect[0]);
  const y0 = mapScreenY(rect[1]);
  const x1 = mapScreenX(rect[2]);
  const y1 = mapScreenY(rect[3]);
  return {
    x: Math.min(x0, x1),
    y: Math.min(y0, y1),
    w: Math.abs(x1 - x0),
    h: Math.abs(y1 - y0),
  };
}

function computeIndoorCells() {
  const cells = new Map();
  if (!state.style.showUnderground) return cells;
  const indoorWidth = state.width > 1000 ? 220 : 0;
  if (!indoorWidth || !state.maps) return cells;
  const levels = state.levels.filter((level) => {
    const placement = mapPlacement(level.id);
    return placement && !placement.placed;
  });
  if (!levels.length) return cells;
  const x = state.width - 14 - indoorWidth + 8;
  const top = 14;
  const bottom = state.height - 14;
  const cellH = (bottom - top) / levels.length;
  levels.forEach((level, index) => {
    const y = top + index * cellH;
    const pad = 5;
    const header = 18;
    const inner = {
      x: x + pad,
      y: y + header,
      w: indoorWidth - pad * 2,
      h: cellH - header - pad,
    };
    const bounds = levelBounds(level.id);
    const width = Math.max(1, bounds.maxX - bounds.minX);
    const height = Math.max(1, bounds.maxZ - bounds.minZ);
    const scale = Math.min(inner.w / width, inner.h / height) * 0.9;
    const cx = (bounds.minX + bounds.maxX) / 2;
    const cz = (bounds.minZ + bounds.maxZ) / 2;
    cells.set(level.id, {
      x, y, w: indoorWidth, h: cellH, inner, scale, cx, cz,
      screenCx: inner.x + inner.w / 2,
      screenCy: inner.y + inner.h / 2,
      header,
    });
  });
  return cells;
}

function indoorScreen(vertex, cell) {
  return {
    x: cell.screenCx + (vertex.local[0] - cell.cx) * cell.scale,
    y: cell.screenCy - (vertex.local[2] - cell.cz) * cell.scale,
    visible: true,
  };
}

function vertexScreenPosition(vertex) {
  if (state.view === 'map') {
    const placement = mapPlacement(vertex.level);
    if (placement && placement.placed) {
      const point = mapPointFor(vertex.level, vertex.local[0], vertex.local[2]);
      if (!point) return { x: 0, y: 0, visible: false };
      return { x: mapScreenX(point.mx), y: mapScreenY(point.my), visible: true };
    }
    const cell = state.mapIndoorCells.get(vertex.level);
    if (cell) return indoorScreen(vertex, cell);
    return { x: 0, y: 0, visible: false };
  }
  if (state.view === 'all') {
    return allScreen(vertex, state.allCells);
  }
  if (state.view === 'world') {
    return { x: screenX(vertex.global[0]), y: screenY(vertex.global[2]), visible: true };
  }
  if (vertex.level !== state.levelId) {
    return { x: 0, y: 0, visible: false };
  }
  return {
    x: screenX(vertex.local[0]),
    y: screenY(vertex.local[2]),
    visible: true,
  };
}

function quadPoint(p0, control, p1, t) {
  const u = 1 - t;
  return {
    x: u * u * p0.x + 2 * u * t * control.x + t * t * p1.x,
    y: u * u * p0.y + 2 * u * t * control.y + t * t * p1.y,
  };
}

function drawCurveArrow(p0, control, p1, color, size) {
  const a = quadPoint(p0, control, p1, 0.58);
  const b = quadPoint(p0, control, p1, 0.66);
  drawArrow(a.x, a.y, b.x, b.y, color, size);
}

function drawAllHeaders(cells) {
  for (const level of state.levels) {
    const cell = cells.get(level.id);
    if (!cell) continue;
    const active = level.id === state.levelId;
    const stats = state.levelStats.get(level.id) || {};
    ctx.fillStyle = 'rgba(9, 14, 20, 0.9)';
    ctx.fillRect(cell.x + 1, cell.y + 1, cell.w - 2, cell.header - 2);
    ctx.font = `${active ? 'bold ' : ''}${Math.max(8, state.style.labelSize - 0.5)}px Segoe UI, Arial`;
    ctx.fillStyle = active ? COLORS.text : COLORS.muted;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillText(level.name, cell.x + 8, cell.y + 10);
    ctx.font = `${Math.max(8, state.style.labelSize - 0.5)}px Segoe UI, Arial`;
    ctx.fillStyle = COLORS.muted;
    ctx.textAlign = 'right';
    ctx.fillText(`${stats.vertices ?? 0} v`, cell.x + cell.w - 7, cell.y + 10);
  }
  ctx.textAlign = 'start';
  ctx.textBaseline = 'alphabetic';
}

function drawAll() {
  const cells = allLayout();
  state.allCells = cells;
  const filter = state.filterMasks && state.masks.length > 0;
  const showRestricted = state.style.showRestricted;
  const showTransitions = state.style.showTransitions;
  const showOneWay = state.style.showOneWay;
  const showEdges = state.style.showEdges;
  const showVertices = state.style.showVertices;

  // Cell backgrounds and labels.
  for (const level of state.levels) {
    const cell = cells.get(level.id);
    if (!cell) continue;
    const active = level.id === state.levelId;
    const radius = 6;
    ctx.beginPath();
    ctx.moveTo(cell.x + radius, cell.y);
    ctx.lineTo(cell.x + cell.w - radius, cell.y);
    ctx.quadraticCurveTo(cell.x + cell.w, cell.y, cell.x + cell.w, cell.y + radius);
    ctx.lineTo(cell.x + cell.w, cell.y + cell.h - radius);
    ctx.quadraticCurveTo(cell.x + cell.w, cell.y + cell.h, cell.x + cell.w - radius, cell.y + cell.h);
    ctx.lineTo(cell.x + radius, cell.y + cell.h);
    ctx.quadraticCurveTo(cell.x, cell.y + cell.h, cell.x, cell.y + cell.h - radius);
    ctx.lineTo(cell.x, cell.y + radius);
    ctx.quadraticCurveTo(cell.x, cell.y, cell.x + radius, cell.y);
    ctx.closePath();
    ctx.fillStyle = active ? 'rgba(22, 44, 60, 0.72)' : 'rgba(14, 21, 29, 0.66)';
    ctx.fill();
    ctx.strokeStyle = active ? levelColor(level.id) : 'rgba(48, 67, 86, 0.75)';
    ctx.lineWidth = active ? 1.8 : 1;
    ctx.stroke();

    const stats = state.levelStats.get(level.id) || {};
    ctx.font = `${active ? 'bold ' : ''}${Math.max(8, state.style.labelSize - 0.5)}px Segoe UI, Arial`;
    ctx.fillStyle = active ? COLORS.text : COLORS.muted;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillText(`${level.name}`, cell.x + 8, cell.y + 10);
    ctx.font = `${Math.max(8, state.style.labelSize - 0.5)}px Segoe UI, Arial`;
    ctx.fillStyle = COLORS.muted;
    ctx.textAlign = 'right';
    ctx.fillText(`${stats.vertices ?? 0} v`, cell.x + cell.w - 7, cell.y + 10);
  }

  // Intra-level edges.
  if (showEdges || showOneWay) {
    for (const vertex of state.vertices) {
      const a = allScreen(vertex, cells);
      const dim = filter && !maskMatch(vertex, state.masks);
      for (const [target] of vertex.edges) {
        const other = state.vertices[target];
        if (!other || other.level !== vertex.level) continue;
        const oneWay = state.oneWaySet.has(`${vertex.id},${target}`);
        if (!showEdges && !(oneWay && showOneWay)) continue;
        const b = allScreen(other, cells);
        ctx.strokeStyle = oneWay && showOneWay
          ? 'rgba(255, 180, 84, 0.55)'
          : (dim ? 'rgba(120, 155, 190, 0.07)' : 'rgba(120, 155, 190, 0.16)');
        ctx.lineWidth = (oneWay && showOneWay ? 1 : 0.6) * state.style.edgeWidth;
        ctx.beginPath();
        ctx.moveTo(a.x, a.y);
        ctx.lineTo(b.x, b.y);
        ctx.stroke();
      }
    }
  }

  // Cross-level edges as curves with arrows.
  for (const vertex of state.vertices) {
    const a = allScreen(vertex, cells);
    for (const [target] of vertex.edges) {
      const other = state.vertices[target];
      if (!other || other.level === vertex.level) continue;
      const oneWay = state.oneWaySet.has(`${vertex.id},${target}`);
      if (!showEdges && !(oneWay && showOneWay)) continue;
      const b = allScreen(other, cells);
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      const length = Math.hypot(dx, dy) || 1;
      const nx = -dy / length;
      const ny = dx / length;
      const bend = Math.min(52, length * 0.16);
      const control = { x: (a.x + b.x) / 2 + nx * bend, y: (a.y + b.y) / 2 + ny * bend };
      const color = oneWay && showOneWay
        ? 'rgba(255, 180, 84, 0.42)'
        : 'rgba(94, 200, 255, 0.32)';
      ctx.strokeStyle = color;
      ctx.lineWidth = (oneWay && showOneWay ? 1.2 : 0.9) * state.style.edgeWidth;
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.quadraticCurveTo(control.x, control.y, b.x, b.y);
      ctx.stroke();
      drawCurveArrow(a, control, b, color, edgeArrowSize(4));
    }
  }

  // Path across all levels.
  drawAllPath(cells);

  // Reachable / failure overlays.
  if (state.reachable) {
    for (const id of state.reachable.vertices || []) {
      const vertex = state.vertices[id];
      const pos = allScreen(vertex, cells);
      if (!pos.visible) continue;
      ctx.fillStyle = 'rgba(105, 227, 154, 0.24)';
      ctx.beginPath();
      ctx.arc(pos.x, pos.y, 3.2, 0, Math.PI * 2);
      ctx.fill();
    }
  }
  if (state.fail) {
    for (const vertex of state.fail.frontier || []) {
      const pos = allScreen(vertex, cells);
      if (!pos.visible) continue;
      ctx.strokeStyle = COLORS.frontier;
      ctx.lineWidth = 1.4;
      ctx.beginPath();
      ctx.arc(pos.x, pos.y, 4.2, 0, Math.PI * 2);
      ctx.stroke();
    }
    if (state.fail.oneWayCut) {
      ctx.strokeStyle = 'rgba(255, 143, 94, 0.7)';
      ctx.lineWidth = 1.2;
      ctx.setLineDash([4, 3]);
      for (const edge of state.fail.oneWayCut) {
        const from = state.vertices[edge.from];
        const to = state.vertices[edge.to];
        const a = allScreen(from, cells);
        const b = allScreen(to, cells);
        if (!a.visible || !b.visible) continue;
        ctx.beginPath();
        ctx.moveTo(a.x, a.y);
        ctx.lineTo(b.x, b.y);
        ctx.stroke();
      }
      ctx.setLineDash([]);
    }
  }

  // Vertices.
  if (showVertices || showRestricted || showTransitions) {
    for (const vertex of state.vertices) {
      const restricted = vertexIsRestricted(vertex);
      const transition = vertexIsTransition(vertex);
      const highlightRestricted = restricted && showRestricted;
      const highlightTransition = transition && showTransitions;
      if (!showVertices && !highlightRestricted && !highlightTransition) continue;
      const pos = allScreen(vertex, cells);
      if (!pos.visible) continue;
      const matched = !filter || maskMatch(vertex, state.masks);
      const radius = (highlightRestricted ? 2.4 : highlightTransition ? 2.2 : 1.6)
        * state.style.vertexScale;
      ctx.beginPath();
      ctx.arc(pos.x, pos.y, radius, 0, Math.PI * 2);
      ctx.fillStyle = vertexFillColor(
        matched, highlightRestricted, highlightTransition, 'rgba(220, 235, 250, 0.85)');
      ctx.fill();
    }
  }

  if (state.selected != null && vertexVisible(state.vertices[state.selected])) {
    const vertex = state.vertices[state.selected];
    const pos = allScreen(vertex, cells);
    if (pos.visible) {
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 1.2;
      ctx.beginPath();
      ctx.arc(pos.x, pos.y, 6, 0, Math.PI * 2);
      ctx.stroke();
    }
  }

  drawAllHeaders(cells);
  drawMarkers();
  ctx.textAlign = 'start';
  ctx.textBaseline = 'alphabetic';
}

function drawAllPath(cells) {
  if (!state.path || state.path.path.length < 2) return;
  const path = state.path.path;
  ctx.lineWidth = state.style.pathWidth;
  ctx.strokeStyle = 'rgba(105, 227, 154, 0.92)';
  ctx.shadowColor = 'rgba(105, 227, 154, 0.45)';
  ctx.shadowBlur = 6;
  for (let index = 0; index < path.length - 1; index += 1) {
    const from = state.vertices[path[index]];
    const to = state.vertices[path[index + 1]];
    const a = allScreen(from, cells);
    const b = allScreen(to, cells);
    if (!a.visible || !b.visible) continue;
    if (from.level !== to.level) {
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      const length = Math.hypot(dx, dy) || 1;
      const bend = Math.min(52, length * 0.16);
      const control = {
        x: (a.x + b.x) / 2 - (dy / length) * bend,
        y: (a.y + b.y) / 2 + (dx / length) * bend,
      };
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.quadraticCurveTo(control.x, control.y, b.x, b.y);
      ctx.stroke();
      drawCurveArrow(a, control, b, 'rgba(105, 227, 154, 0.9)', pathArrowSize(4));
    } else {
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      ctx.stroke();
      if (state.transform.scale > 0.5) {
        drawArrow(a.x, a.y, b.x, b.y, 'rgba(105, 227, 154, 0.9)', pathArrowSize(4));
      }
    }
  }
  ctx.shadowBlur = 0;
}

function drawMapPath() {
  if (!state.path || state.path.path.length < 2) return;
  const path = state.path.path;
  ctx.lineWidth = state.style.pathWidth;
  ctx.strokeStyle = 'rgba(105, 227, 154, 0.92)';
  ctx.shadowColor = 'rgba(105, 227, 154, 0.5)';
  ctx.shadowBlur = 6;
  for (let index = 0; index < path.length - 1; index += 1) {
    const from = state.vertices[path[index]];
    const to = state.vertices[path[index + 1]];
    const a = vertexScreenPosition(from);
    const b = vertexScreenPosition(to);
    if (!a.visible || !b.visible) continue;
    if (from.level !== to.level) {
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      const length = Math.hypot(dx, dy) || 1;
      const bend = Math.min(44, length * 0.18);
      const control = {
        x: (a.x + b.x) / 2 - (dy / length) * bend,
        y: (a.y + b.y) / 2 + (dx / length) * bend,
      };
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.quadraticCurveTo(control.x, control.y, b.x, b.y);
      ctx.stroke();
      drawCurveArrow(a, control, b, 'rgba(105, 227, 154, 0.9)', pathArrowSize(4));
    } else {
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      ctx.stroke();
    }
  }
  ctx.shadowBlur = 0;
}

function drawIndoorCells(cells) {
  for (const [levelId, cell] of cells) {
    const level = state.levelById.get(levelId);
    if (!level) continue;
    const active = levelId === state.levelId;
    ctx.beginPath();
    ctx.moveTo(cell.x + 6, cell.y);
    ctx.lineTo(cell.x + cell.w - 6, cell.y);
    ctx.quadraticCurveTo(cell.x + cell.w, cell.y, cell.x + cell.w, cell.y + 6);
    ctx.lineTo(cell.x + cell.w, cell.y + cell.h - 6);
    ctx.quadraticCurveTo(cell.x + cell.w, cell.y + cell.h, cell.x + cell.w - 6, cell.y + cell.h);
    ctx.lineTo(cell.x + 6, cell.y + cell.h);
    ctx.quadraticCurveTo(cell.x, cell.y + cell.h, cell.x, cell.y + cell.h - 6);
    ctx.lineTo(cell.x, cell.y + 6);
    ctx.quadraticCurveTo(cell.x, cell.y, cell.x + 6, cell.y);
    ctx.closePath();
    ctx.fillStyle = active ? 'rgba(24, 48, 64, 0.88)' : 'rgba(12, 18, 26, 0.86)';
    ctx.fill();
    if (state.style.showMapMinimaps) {
      const image = state.levelTextures.get(levelId);
      if (image) {
        ctx.save();
        ctx.globalAlpha = 0.7;
        ctx.drawImage(image, cell.inner.x, cell.inner.y, cell.inner.w, cell.inner.h);
        ctx.restore();
      }
    }
    ctx.strokeStyle = active ? levelColor(levelId) : 'rgba(48, 67, 86, 0.8)';
    ctx.lineWidth = active ? 1.6 : 1;
    ctx.stroke();
  }
}

function drawPlacedLevelMinimaps() {
  if (!state.style.showMapMinimaps) return;
  for (const level of state.levels) {
    const placement = mapPlacement(level.id);
    if (!placement || !placement.placed) continue;
    const image = state.levelTextures.get(level.id);
    if (!image) continue;
    const rect = mapRectScreen(placement.global_rect);
    if (rect.w <= 0 || rect.h <= 0) continue;
    ctx.save();
    ctx.globalAlpha = 0.8;
    ctx.drawImage(image, rect.x, rect.y, rect.w, rect.h);
    ctx.restore();
  }
}

function spawnObjectKey(item) {
  return `${item.level}:${item.id ?? item.name}:${item.section}`;
}

function drawSpawnObjects() {
  if (!state.style.showSpawnObjects || !state.spawnObjects.length) return;
  const zoom = state.view === 'map'
    ? (state.mapView?.scale || 0)
    : state.transform.scale;
  const base = (state.view === 'map'
    ? clamp(2.0 + zoom * 0.8, 2.0, 5.0)
    : clamp(2.4 + Math.log10(zoom + 1) * 1.6, 2.4, 6.0))
    * state.style.spawnScale;
  ctx.globalAlpha = 0.72;
  for (const item of state.spawnObjects) {
    if (item.category === 'smart_terrain' || item.category === 'respawner') continue;
    if (!spawnLayerEnabled(item.category)) continue;
    if (hiddenIndoorLevel(item.level)) continue;
    const pos = vertexScreenPosition({ level: item.level, local: item.pos });
    if (!pos.visible) continue;
    const color = spawnCategoryColor(item.category);
    const shape = spawnCategoryShape(item.category);
    const size = base * (item.category === 'monster' ? 1.25 : 1);
    ctx.beginPath();
    if (shape === 'diamond') {
      ctx.moveTo(pos.x, pos.y - size);
      ctx.lineTo(pos.x + size, pos.y);
      ctx.lineTo(pos.x, pos.y + size);
      ctx.lineTo(pos.x - size, pos.y);
      ctx.closePath();
    } else if (shape === 'square') {
      ctx.rect(pos.x - size * 0.75, pos.y - size * 0.75, size * 1.5, size * 1.5);
    } else if (shape === 'triangle') {
      ctx.moveTo(pos.x, pos.y - size);
      ctx.lineTo(pos.x + size, pos.y + size * 0.8);
      ctx.lineTo(pos.x - size, pos.y + size * 0.8);
      ctx.closePath();
    } else if (shape === 'ring') {
      ctx.arc(pos.x, pos.y, size, 0, Math.PI * 2);
    } else {
      ctx.arc(pos.x, pos.y, size, 0, Math.PI * 2);
    }
    if (shape === 'ring') {
      ctx.strokeStyle = color;
      ctx.lineWidth = Math.max(1, size * 0.45);
      ctx.stroke();
    } else {
      ctx.fillStyle = color;
      ctx.fill();
      ctx.strokeStyle = 'rgba(6, 11, 17, 0.75)';
      ctx.lineWidth = 0.7;
      ctx.stroke();
    }
    if (state.selectedSpawn === spawnObjectKey(item)) {
      ctx.globalAlpha = 1;
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 1.8;
      ctx.beginPath();
      ctx.arc(pos.x, pos.y, size + 4, 0, Math.PI * 2);
      ctx.stroke();
      ctx.globalAlpha = 0.72;
    }
    if (state.style.showSpawnLabels || state.hoverSpawn === spawnObjectKey(item)) {
      ctx.font = `${Math.max(8, state.style.labelSize - 1)}px Segoe UI, Arial`;
      const text = item.name;
      const width = ctx.measureText(text).width + 6;
      const labelX = pos.x + size + 4;
      const labelY = pos.y - size - 3;
      ctx.fillStyle = 'rgba(6, 11, 17, 0.86)';
      ctx.fillRect(labelX, labelY, width, 12);
      ctx.fillStyle = color;
      ctx.textAlign = 'left';
      ctx.textBaseline = 'top';
      ctx.fillText(text, labelX + 3, labelY + 1);
    }
  }
  ctx.globalAlpha = 1;
  ctx.textAlign = 'start';
  ctx.textBaseline = 'alphabetic';
}

function nearestSpawnObject(screenXValue, screenYValue, maxDistance = 9) {
  if (!['map', 'level', 'ai'].includes(state.view) || !state.style.showSpawnObjects) return null;
  let best = null;
  let bestDistance = maxDistance;
  for (const item of state.spawnObjects) {
    if (item.category === 'smart_terrain' || item.category === 'respawner') continue;
    if (!spawnLayerEnabled(item.category)) continue;
    if (hiddenIndoorLevel(item.level)) continue;
    const pos = vertexScreenPosition({ level: item.level, local: item.pos });
    if (!pos.visible) continue;
    const distance = Math.hypot(pos.x - screenXValue, pos.y - screenYValue);
    if (distance < bestDistance) {
      bestDistance = distance;
      best = item;
    }
  }
  return best;
}

function drawSimulationLinks() {
  if (!state.style.showSimLinks || !state.style.showSmartTerrains) return;
  const links = state.simulation?.links || [];
  if (!links.length) return;
  const mapView = state.view === 'map';
  ctx.save();
  ctx.lineCap = 'round';
  for (const link of links) {
    if (link.missing) continue;
    const from = state.smartByName.get(link.source);
    const to = state.smartByName.get(link.target);
    if (!from || !to) continue;
    if (!mapView && from.level !== to.level) continue;
    const start = smartTerrainScreen(from);
    const end = smartTerrainScreen(to);
    if (!start.visible || !end.visible) continue;
    const active = state.selectedSmart === link.source
      || state.selectedSmart === link.target;
    const color = active ? 'rgba(255, 226, 130, 0.92)' : 'rgba(255, 202, 92, 0.30)';
    ctx.strokeStyle = color;
    ctx.fillStyle = color;
    ctx.lineWidth = Math.max(1, state.style.edgeWidth * (active ? 1.6 : 0.9));
    ctx.beginPath();
    ctx.moveTo(start.x, start.y);
    ctx.lineTo(end.x, end.y);
    ctx.stroke();
    const dx = end.x - start.x;
    const dy = end.y - start.y;
    const length = Math.hypot(dx, dy) || 1;
    const ux = dx / length;
    const uy = dy / length;
    const size = active ? 6 : 4;
    ctx.beginPath();
    ctx.moveTo(end.x, end.y);
    ctx.lineTo(end.x - ux * size - uy * size * 0.55,
      end.y - uy * size + ux * size * 0.55);
    ctx.lineTo(end.x - ux * size + uy * size * 0.55,
      end.y - uy * size - ux * size * 0.55);
    ctx.closePath();
    ctx.fill();
  }
  ctx.restore();
}

function drawSmartTerrains() {
  if (!state.style.showSmartTerrains || !state.smartTerrains.length) return;
  const zoom = state.view === 'map'
    ? (state.mapView?.scale || 0)
    : state.transform.scale;
  const base = (state.view === 'map'
    ? clamp(3 + zoom * 1.2, 3, 6.5)
    : clamp(2.4 + Math.log10(zoom + 1) * 1.8, 2.4, 6.5))
    * state.style.smartScale;
  const showLabels = !!state.style.showSmartLabels;
  const routeFrom = state.smartRoute ? state.smartByName.get(state.smartRoute.from) : null;
  const routeTo = state.smartRoute ? state.smartByName.get(state.smartRoute.to) : null;
  for (const item of state.smartTerrains) {
    const pos = smartTerrainScreen(item);
    if (!pos.visible) continue;
    const color = smartTerrainColor(item.type);
    const radius = item.type === 'general_lair' ? base * 0.9 : base;
    ctx.beginPath();
    if (item.type === 'general_lair') {
      ctx.moveTo(pos.x, pos.y - radius);
      ctx.lineTo(pos.x + radius, pos.y);
      ctx.lineTo(pos.x, pos.y + radius);
      ctx.lineTo(pos.x - radius, pos.y);
      ctx.closePath();
    } else {
      ctx.arc(pos.x, pos.y, radius, 0, Math.PI * 2);
    }
    ctx.fillStyle = color;
    ctx.globalAlpha = 0.82;
    ctx.fill();
    ctx.globalAlpha = 1;
    ctx.strokeStyle = 'rgba(7, 12, 18, 0.9)';
    ctx.lineWidth = 1;
    ctx.stroke();
    if (item === routeFrom || item === routeTo) {
      ctx.strokeStyle = item === routeFrom ? COLORS.start : COLORS.target;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(pos.x, pos.y, radius + 4, 0, Math.PI * 2);
      ctx.stroke();
    }
    if (state.selectedSmart === item.name) {
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 1.8;
      ctx.beginPath();
      ctx.arc(pos.x, pos.y, radius + 5, 0, Math.PI * 2);
      ctx.stroke();
    }
    if (showLabels || state.hoverSmart === item.name || item === routeFrom || item === routeTo) {
      const text = item.name;
      ctx.font = `${Math.max(8, state.style.labelSize - 1)}px Segoe UI, Arial`;
      const width = ctx.measureText(text).width + 6;
      const labelX = pos.x + radius + 4;
      const labelY = pos.y - radius - 2;
      ctx.fillStyle = 'rgba(6, 11, 17, 0.82)';
      ctx.fillRect(labelX, labelY, width, 12);
      ctx.fillStyle = color;
      ctx.textAlign = 'left';
      ctx.textBaseline = 'top';
      ctx.fillText(text, labelX + 3, labelY + 1);
    }
  }
  ctx.textAlign = 'start';
  ctx.textBaseline = 'alphabetic';
}

function smartTerrainColor(type) {
  if (type === 'general_lager') return '#63d8ff';
  if (type === 'general_lair') return '#ff9d5c';
  if (!type || ['default', 'territory', 'resource', 'base'].includes(type)) {
    return '#8fa8bf';
  }
  return '#d29cff';
}

function drawRespawners() {
  if (!state.style.showRespawners || !state.respawners.length) return;
  const zoom = state.view === 'map'
    ? (state.mapView?.scale || 0)
    : state.transform.scale;
  const size = (state.view === 'map'
    ? clamp(2.4 + zoom * 0.9, 2.4, 7)
    : clamp(2.2 + Math.log10(zoom + 1) * 1.6, 2.2, 7))
    * state.style.respawnScale;
  const showLabels = !!state.style.showRespawnLabels;
  for (const item of state.respawners) {
    const pos = smartTerrainScreen(item);
    if (!pos.visible) continue;
    ctx.fillStyle = 'rgba(255, 180, 84, 0.92)';
    ctx.fillRect(pos.x - size / 2, pos.y - size / 2, size, size);
    ctx.strokeStyle = 'rgba(6, 11, 17, 0.95)';
    ctx.lineWidth = Math.max(1, size * 0.15);
    ctx.strokeRect(pos.x - size / 2, pos.y - size / 2, size, size);
    ctx.beginPath();
    ctx.moveTo(pos.x - size * 0.24, pos.y);
    ctx.lineTo(pos.x + size * 0.24, pos.y);
    ctx.moveTo(pos.x, pos.y - size * 0.24);
    ctx.lineTo(pos.x, pos.y + size * 0.24);
    ctx.strokeStyle = 'rgba(70, 38, 8, 0.85)';
    ctx.lineWidth = 1;
    ctx.stroke();
    if (state.selectedRespawner === item.name) {
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 1.8;
      ctx.strokeRect(pos.x - size / 2 - 3, pos.y - size / 2 - 3, size + 6, size + 6);
    }
    if (showLabels || state.hoverSmart === item.name) {
      const text = item.name;
      ctx.font = `${Math.max(8, state.style.labelSize - 1)}px Segoe UI, Arial`;
      const width = ctx.measureText(text).width + 6;
      const labelX = pos.x + size / 2 + 3;
      const labelY = pos.y - size / 2 - 2;
      ctx.fillStyle = 'rgba(6, 11, 17, 0.85)';
      ctx.fillRect(labelX, labelY, width, 12);
      ctx.fillStyle = '#ffd08a';
      ctx.textAlign = 'left';
      ctx.textBaseline = 'top';
      ctx.fillText(text, labelX + 3, labelY + 1);
    }
  }
  ctx.textAlign = 'start';
  ctx.textBaseline = 'alphabetic';
}

function drawMapLabels(indoorCells) {
  state.mapLevelLabels = [];
  const drawLabel = (level, x, y, width, text) => {
    ctx.font = `${Math.max(8, state.style.labelSize - 0.5)}px Segoe UI, Arial`;
    const measured = Math.min(width - 6, ctx.measureText(text).width + 8);
    if (state.style.showLevelLabels) {
      ctx.fillStyle = 'rgba(8, 13, 19, 0.86)';
      ctx.fillRect(x, y, measured, 14);
      ctx.fillStyle = level.id === state.levelId ? COLORS.text : COLORS.muted;
      ctx.textAlign = 'left';
      ctx.textBaseline = 'middle';
      ctx.fillText(text, x + 4, y + 7);
    }
    state.mapLevelLabels.push({ levelId: level.id, x, y, w: measured, h: 14 });
  };

  for (const level of state.levels) {
    const placement = mapPlacement(level.id);
    if (!placement || !placement.placed) continue;
    const rect = mapRectScreen(placement.global_rect);
    if (rect.w < 24 || rect.h < 12) continue;
    const stats = state.levelStats.get(level.id) || {};
    const text = `${level.name} · ${stats.vertices ?? 0}v`;
    drawLabel(level, rect.x + 2, Math.max(2, rect.y + 1), rect.w - 4, text);
  }
  for (const [levelId, cell] of indoorCells) {
    if (!state.style.showUnderground) continue;
    const level = state.levelById.get(levelId);
    if (!level) continue;
    const stats = state.levelStats.get(levelId) || {};
    drawLabel(level, cell.x + 4, cell.y + 2, cell.w - 8,
      `${level.name} · ${stats.vertices ?? 0}v`);
  }
  ctx.textAlign = 'start';
  ctx.textBaseline = 'alphabetic';
}

function drawMapView() {
  if (!state.maps) {
    drawAll();
    return;
  }
  if (!state.mapView) {
    fitMap();
    return;
  }
  const global = mapGlobalRect();
  const x0 = mapScreenX(global[0]);
  const y0 = mapScreenY(global[1]);
  const x1 = mapScreenX(global[2]);
  const y1 = mapScreenY(global[3]);
  const mapW = x1 - x0;
  const mapH = y1 - y0;
  ctx.fillStyle = '#05080c';
  ctx.fillRect(x0, y0, mapW, mapH);
  if (state.style.showGlobalMap) {
    if (state.worldMapImage) {
      ctx.globalAlpha = 0.92;
      ctx.drawImage(state.worldMapImage, x0, y0, mapW, mapH);
      ctx.globalAlpha = 1;
    } else {
      ctx.font = '12px Segoe UI, Arial';
      ctx.fillStyle = COLORS.muted;
      ctx.textAlign = 'left';
      ctx.fillText('Глобальная карта загружается…', x0 + 10, y0 + 20);
    }
  }
  drawPlacedLevelMinimaps();

  const indoorCells = computeIndoorCells();
  state.mapIndoorCells = indoorCells;
  if (state.style.showUnderground) {
    drawIndoorCells(indoorCells);
  }

  const filter = state.filterMasks && state.masks.length > 0;
  const showRestricted = state.style.showRestricted;
  const showTransitions = state.style.showTransitions;
  const showOneWay = state.style.showOneWay;
  const showEdges = state.style.showEdges;
  const showVertices = state.style.showVertices;
  const showGraph = state.style.showGameGraph;

  // Level rectangles.
  for (const level of state.levels) {
    const placement = mapPlacement(level.id);
    if (!placement || !placement.placed) continue;
    const rect = mapRectScreen(placement.global_rect);
    const active = level.id === state.levelId;
    ctx.fillStyle = active ? 'rgba(32, 86, 112, 0.16)' : 'rgba(12, 20, 28, 0.08)';
    ctx.fillRect(rect.x, rect.y, rect.w, rect.h);
    ctx.strokeStyle = active ? levelColor(level.id) : 'rgba(94, 140, 180, 0.3)';
    ctx.lineWidth = active ? 1.8 : 0.8;
    ctx.strokeRect(rect.x, rect.y, rect.w, rect.h);
  }

  // Edges.
  if (showGraph && (showEdges || showOneWay)) {
    for (const vertex of state.vertices) {
      const a = vertexScreenPosition(vertex);
      if (!a.visible) continue;
      const dim = filter && !maskMatch(vertex, state.masks);
      for (const [target] of vertex.edges) {
        const other = state.vertices[target];
        const b = vertexScreenPosition(other);
        if (!b.visible) continue;
        const oneWay = state.oneWaySet.has(`${vertex.id},${target}`);
        if (!showEdges && !(oneWay && showOneWay)) continue;
        if (vertex.level !== other.level) {
          const dx = b.x - a.x;
          const dy = b.y - a.y;
          const length = Math.hypot(dx, dy) || 1;
          const bend = Math.min(36, length * 0.13);
          const control = {
            x: (a.x + b.x) / 2 - (dy / length) * bend,
            y: (a.y + b.y) / 2 + (dx / length) * bend,
          };
          const color = oneWay && showOneWay
            ? 'rgba(255, 180, 84, 0.5)'
            : 'rgba(94, 200, 255, 0.27)';
          ctx.strokeStyle = color;
          ctx.lineWidth = (oneWay && showOneWay ? 1.2 : 0.8) * state.style.edgeWidth;
          ctx.beginPath();
          ctx.moveTo(a.x, a.y);
          ctx.quadraticCurveTo(control.x, control.y, b.x, b.y);
          ctx.stroke();
          drawCurveArrow(a, control, b, color, edgeArrowSize(3));
        } else {
          ctx.strokeStyle = oneWay && showOneWay
            ? 'rgba(255, 180, 84, 0.58)'
            : (dim ? 'rgba(120, 155, 190, 0.06)' : 'rgba(120, 155, 190, 0.16)');
          ctx.lineWidth = (oneWay && showOneWay ? 1 : 0.6) * state.style.edgeWidth;
          ctx.beginPath();
          ctx.moveTo(a.x, a.y);
          ctx.lineTo(b.x, b.y);
          ctx.stroke();
        }
      }
    }
  }

  if (showGraph) drawMapPath();

  if (showGraph && state.reachable) {
    for (const id of state.reachable.vertices || []) {
      const vertex = state.vertices[id];
      const pos = vertexScreenPosition(vertex);
      if (!pos.visible) continue;
      ctx.fillStyle = 'rgba(105, 227, 154, 0.24)';
      ctx.beginPath();
      ctx.arc(pos.x, pos.y, 2.6, 0, Math.PI * 2);
      ctx.fill();
    }
  }
  if (showGraph && state.fail) {
    for (const vertex of state.fail.frontier || []) {
      const pos = vertexScreenPosition(vertex);
      if (!pos.visible) continue;
      ctx.strokeStyle = COLORS.frontier;
      ctx.lineWidth = 1.2;
      ctx.beginPath();
      ctx.arc(pos.x, pos.y, 3.8, 0, Math.PI * 2);
      ctx.stroke();
    }
    if (state.fail.oneWayCut) {
      ctx.strokeStyle = 'rgba(255, 143, 94, 0.7)';
      ctx.lineWidth = 1.1;
      ctx.setLineDash([4, 3]);
      for (const edge of state.fail.oneWayCut) {
        const from = state.vertices[edge.from];
        const to = state.vertices[edge.to];
        const a = vertexScreenPosition(from);
        const b = vertexScreenPosition(to);
        if (!a.visible || !b.visible) continue;
        ctx.beginPath();
        ctx.moveTo(a.x, a.y);
        ctx.lineTo(b.x, b.y);
        ctx.stroke();
      }
      ctx.setLineDash([]);
    }
  }

  if (showGraph) {
    for (const vertex of state.vertices) {
      const restricted = vertexIsRestricted(vertex);
      const transition = vertexIsTransition(vertex);
      const highlightRestricted = restricted && showRestricted;
      const highlightTransition = transition && showTransitions;
      if (!showVertices && !highlightRestricted && !highlightTransition) continue;
      const pos = vertexScreenPosition(vertex);
      if (!pos.visible) continue;
      const matched = !filter || maskMatch(vertex, state.masks);
      const radius = (highlightRestricted ? 2.3 : highlightTransition ? 2.1 : 1.5)
        * state.style.vertexScale;
      ctx.beginPath();
      ctx.arc(pos.x, pos.y, radius, 0, Math.PI * 2);
      ctx.fillStyle = vertexFillColor(
        matched, highlightRestricted, highlightTransition, 'rgba(220, 235, 250, 0.8)');
      ctx.fill();
    }
  }

  if (showGraph && state.selected != null
      && vertexVisible(state.vertices[state.selected])) {
    const vertex = state.vertices[state.selected];
    const pos = vertexScreenPosition(vertex);
    if (pos.visible) {
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 1.2;
      ctx.beginPath();
      ctx.arc(pos.x, pos.y, 5.5, 0, Math.PI * 2);
      ctx.stroke();
    }
  }

  if (showGraph && state.style.showNames && vertexLabelsPossible()) {
    drawVertexNames(null);
  }
  drawSpawnObjects();
  drawSimulationLinks();
  drawSmartTerrains();
  drawRespawners();
  drawMapLabels(indoorCells);
  if (showGraph) drawMarkers();
  ctx.textAlign = 'start';
  ctx.textBaseline = 'alphabetic';
}

function drawVertexNames(levelId = null) {
  const isMap = state.view === 'map';
  const scale = isMap ? (state.mapView?.scale || 0) : state.transform.scale;
  if (scale < 0.35) return;
  const vertices = levelId == null
    ? state.vertices
    : (state.levelVertices.get(levelId) || []).map((id) => state.vertices[id]);
  const fontSize = Math.max(8, state.style.labelSize - (isMap ? 1 : 0));
  const normalMinScale = state.style.showVertices ? (isMap ? 2.5 : 0.9) : 0;
  ctx.font = `${fontSize}px Segoe UI, Arial`;
  ctx.textBaseline = 'middle';
  ctx.textAlign = 'left';
  for (const vertex of vertices) {
    if (!vertex) continue;
    if (!vertexVisible(vertex)) continue;
    if (isMap && hiddenIndoorLevel(vertex.level)) continue;
    const crossTransition = vertex.edges
      .some(([target]) => state.vertices[target].level !== vertex.level);
    const transition = crossTransition;
    const restrictedHighlight = vertexIsRestricted(vertex) && state.style.showRestricted;
    if (!transition && scale < normalMinScale) continue;
    const pos = vertexScreenPosition(vertex);
    if (!pos.visible) continue;
    if (pos.x < -40 || pos.x > state.width + 40
        || pos.y < -20 || pos.y > state.height + 20) continue;
    const name = nameOf(vertex.id) || `v${vertex.id}`;
    const crossLevels = [...new Set(
      vertex.edges
        .map(([target]) => state.vertices[target])
        .filter((target) => target && target.level !== vertex.level)
        .map((target) => state.levelById.get(target.level)?.name || target.level),
    )];
    const suffix = crossLevels.length ? ` → ${crossLevels.join(', ')}` : '';
    let text = `${name}${suffix}`;
    if (text.length > 46) text = `${text.slice(0, 44)}…`;
    const width = ctx.measureText(text).width + 8;
    let labelX = pos.x + 7;
    if (labelX + width > state.width - 6) {
      labelX = pos.x - width - 7;
    }
    const labelY = pos.y - fontSize * 0.7;
    ctx.fillStyle = 'rgba(8, 12, 18, 0.72)';
    ctx.fillRect(labelX - 2, labelY - fontSize * 0.7, width, fontSize + 4);
    ctx.fillStyle = restrictedHighlight
      ? COLORS.restricted
      : transition ? COLORS.transition : COLORS.muted;
    ctx.fillText(text, labelX + 2, labelY);
  }
  ctx.textBaseline = 'alphabetic';
  ctx.textAlign = 'start';
}

function drawMarkers() {
  const drawPin = (id, color, label) => {
    if (id == null) return;
    const vertex = state.vertices[id];
    if (!vertex) return;
    const pos = vertexScreenPosition(vertex);
    if (!pos.visible) return;
    const x = pos.x;
    const y = pos.y;
    ctx.beginPath();
    ctx.arc(x, y, 9, 0, Math.PI * 2);
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(x, y, 3.5, 0, Math.PI * 2);
    ctx.fillStyle = color;
    ctx.fill();
    ctx.font = 'bold 10px Segoe UI, Arial';
    ctx.fillStyle = color;
    ctx.fillText(label, x + 12, y - 10);
  };
  drawPin(state.start, COLORS.start, 'S');
  drawPin(state.target, COLORS.target, 'T');
}

function drawPathOverlay() {
  if (!state.path || state.path.path.length < 2) return;
  const path = state.path.path;
  ctx.lineWidth = state.style.pathWidth;
  ctx.strokeStyle = 'rgba(105, 227, 154, 0.92)';
  ctx.shadowColor = 'rgba(105, 227, 154, 0.55)';
  ctx.shadowBlur = 7;
  for (let index = 0; index < path.length - 1; index += 1) {
    const from = state.vertices[path[index]];
    const to = state.vertices[path[index + 1]];
    if (!from || !to) continue;
    if (from.level !== state.levelId || to.level !== state.levelId) continue;
    const x1 = screenX(from.local[0]);
    const y1 = screenY(from.local[2]);
    const x2 = screenX(to.local[0]);
    const y2 = screenY(to.local[2]);
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
    ctx.stroke();
    if (state.transform.scale > 0.5) {
      drawArrow(x1, y1, x2, y2, 'rgba(105, 227, 154, 0.9)', 4);
    }
  }
  ctx.shadowBlur = 0;
}

function drawReachableOverlay() {
  if (!state.reachable) return;
  const ids = state.reachable.vertices || [];
  ctx.fillStyle = 'rgba(105, 227, 154, 0.12)';
  for (const id of ids) {
    const vertex = state.vertices[id];
    if (!vertex || vertex.level !== state.levelId) continue;
    const x = screenX(vertex.local[0]);
    const y = screenY(vertex.local[2]);
    ctx.beginPath();
    ctx.arc(x, y, 7, 0, Math.PI * 2);
    ctx.fill();
  }
}

function drawFailOverlay() {
  if (!state.fail) return;
  const levelId = state.levelId;
  if (state.fail.frontier) {
    for (const item of state.fail.frontier) {
      if (item.level !== levelId) continue;
      const x = screenX(item.local[0]);
      const y = screenY(item.local[2]);
      ctx.beginPath();
      ctx.arc(x, y, 8, 0, Math.PI * 2);
      ctx.strokeStyle = COLORS.frontier;
      ctx.lineWidth = 2;
      ctx.stroke();
    }
  }
  if (state.fail.oneWayCut) {
    ctx.strokeStyle = 'rgba(255, 143, 94, 0.9)';
    ctx.lineWidth = 2;
    ctx.setLineDash([5, 3]);
    for (const edge of state.fail.oneWayCut) {
      const from = state.vertices[edge.from];
      const to = state.vertices[edge.to];
      if (!from || !to) continue;
      if (from.level !== levelId && to.level !== levelId) continue;
      const x1 = screenX(from.local[0]);
      const y1 = screenY(from.local[2]);
      const x2 = screenX(to.local[0]);
      const y2 = screenY(to.local[2]);
      ctx.beginPath();
      ctx.moveTo(x1, y1);
      ctx.lineTo(x2, y2);
      ctx.stroke();
    }
    ctx.setLineDash([]);
  }
}

function edgeArrowSize(base) {
  return base * clamp(0.6 + 0.45 * state.style.edgeWidth, 0.7, 2.2);
}

function pathArrowSize(base) {
  return base * clamp(state.style.pathWidth / 2.4, 0.7, 2.6);
}

function drawArrow(x1, y1, x2, y2, color, size) {
  const dx = x2 - x1;
  const dy = y2 - y1;
  const length = Math.hypot(dx, dy);
  if (length < 8) return;
  const ux = dx / length;
  const uy = dy / length;
  const mx = x1 + dx * 0.62;
  const my = y1 + dy * 0.62;
  const px = -uy;
  const py = ux;
  ctx.beginPath();
  ctx.moveTo(mx + ux * size, my + uy * size);
  ctx.lineTo(mx - ux * size * 0.4 + px * size * 0.55, my - uy * size * 0.4 + py * size * 0.55);
  ctx.lineTo(mx - ux * size * 0.4 - px * size * 0.55, my - uy * size * 0.4 - py * size * 0.55);
  ctx.closePath();
  ctx.fillStyle = color;
  ctx.fill();
}

function drawOverlayInfo() {
  if (state.view === 'all') return;
  if (!state.meta) return;
  const lines = [];
  if (state.view === 'world') {
    lines.push('Карта уровней');
    lines.push(`${state.levels.length} уровней · ${state.levelLinks.length} направленных связей`);
    lines.push('Клик по уровню — открыть его карту.');
  } else if (state.view === 'map') {
    lines.push('Общая карта');
    lines.push('уровни размещены по global_rect из game_maps_single.ltx');
    if (state.smartCounts) {
      lines.push(`смарт-террейны ${state.smartCounts.smart_terrains} · респавнеры ${state.smartCounts.respawners}`);
    }
    lines.push('Клик по подписи уровня — открыть; колесо — масштаб; drag — панорама.');
  } else if (state.view === 'all') {
    lines.push('Все графы');
    lines.push(`${state.levels.length} уровней · ${state.vertices.length} вершин · ${state.meta.edge_count} рёбер`);
    lines.push('Переходы между уровнями — стрелками. Клик по заголовку уровня — открыть.');
  } else if (state.view === 'ai' && state.ai) {
    lines.push(`AI-сетка: ${currentLevelName()}`);
    lines.push(`${state.ai.header.count} нод · ${state.ai.header.cell_size.toFixed(2)} м шаг`);
    lines.push('Красные линки — односторонние.');
  } else {
    const level = state.levelById.get(state.levelId);
    const stats = state.levelStats.get(level?.id) || {};
    lines.push(`Уровень: ${level?.name || '?'}`);
    lines.push(`${stats.vertices ?? 0} вершин · ${stats.edges ?? 0} рёбер · restricted ${stats.restricted ?? 0}`);
  }
  ctx.font = '11px Segoe UI, Arial';
  ctx.textAlign = 'right';
  ctx.textBaseline = 'top';
  ctx.fillStyle = COLORS.text;
  let y = 12;
  for (const line of lines) {
    ctx.fillText(line, state.width - 14, y);
    y += 15;
  }
  if (state.view !== 'all' && state.view !== 'world') {
    drawMapLegend(y + 8);
  }
  ctx.textAlign = 'start';
  ctx.textBaseline = 'alphabetic';
}

function drawMapLegend(startY) {
  const items = [];
  if (state.view === 'ai' && state.ai) {
    if (state.style.aiRegions && state.ai.regions.length) {
      items.push({ kind: 'square', color: '#8fb4d8', label: 'регион = graph point' });
    }
    if (state.style.aiLinks) {
      items.push({ kind: 'line', color: 'rgba(170, 205, 235, 0.7)', label: 'линк AI-сетки' });
    }
    if (state.style.aiOneWay) {
      items.push({ kind: 'line', color: '#ff6b6b', label: 'one-way линк' });
    }
    if (state.style.aiNodes) {
      items.push({ kind: 'circle', color: '#e1f0fc', label: 'нода AI' });
    }
  }
  if (state.style.showGameGraph) {
    if (state.style.showVertices) {
      items.push({ kind: 'circle', color: '#c3d2e3', label: 'вершина гейм-графа' });
    }
    if (state.style.showRestricted) {
      items.push({ kind: 'circle', color: '#ff6b6b', label: 'restricted' });
    }
    if (state.style.showTransitions) {
      items.push({ kind: 'circle', color: '#57d6d2', label: 'переход' });
    }
    if (state.style.showOneWay) {
      items.push({ kind: 'line', color: '#ffb454', label: 'one-way' });
    }
    if (state.path) {
      items.push({ kind: 'line', color: '#69e39a', label: 'путь' });
    }
    if (state.start != null) {
      items.push({ kind: 'circle', color: '#7cf0b2', label: 'старт' });
    }
    if (state.target != null) {
      items.push({ kind: 'circle', color: '#ffb454', label: 'цель' });
    }
  }
  if (state.style.showSmartTerrains) {
    const types = new Set(state.smartTerrains.map((item) => item.type || 'default'));
    const generic = ['default', 'territory', 'resource', 'base'];
    const special = [...types].some((type) => !generic.includes(type)
      && type !== 'general_lager' && type !== 'general_lair');
    if (types.has('general_lager')) {
      items.push({ kind: 'circle', color: '#63d8ff', label: 'лагерь людей' });
    }
    if (types.has('general_lair')) {
      items.push({ kind: 'diamond', color: '#ff9d5c', label: 'логово монстров' });
    }
    if (generic.some((type) => types.has(type))) {
      items.push({ kind: 'circle', color: '#8fa8bf', label: 'смарт-террейн' });
    }
    if (special) {
      items.push({ kind: 'circle', color: '#d29cff', label: 'особый смарт-террейн' });
    }
    if (state.style.showSimLinks && state.simulation?.links?.length) {
      items.push({ kind: 'line', color: '#ffca5c', label: 'цели ST' });
    }
  }
  if (state.style.showRespawners) {
    items.push({ kind: 'square', color: '#ffb454', label: 'респавнер' });
  }
  if (state.style.showSpawnObjects) {
    for (const category of state.spawnCategories?.categories || []) {
      if (!spawnLayerEnabled(category.id)) continue;
      if (!(state.spawnCounts?.[category.id] > 0)) continue;
      items.push({
        kind: spawnCategoryShape(category.id),
        color: spawnCategoryColor(category.id),
        label: `спавн: ${spawnCategoryLabel(category.id)}`,
      });
    }
  }
  if (!items.length) return;

  ctx.font = '11px Segoe UI, Arial';
  const title = 'ЛЕГЕНДА';
  const titleWidth = ctx.measureText(title).width;
  const itemWidth = Math.max(...items.map((item) => ctx.measureText(item.label).width));
  const width = Math.max(titleWidth, itemWidth) + 42;
  const left = Math.max(8, state.width - 14 - width);
  const top = startY;
  const height = 20 + items.length * 16 + 6;
  ctx.fillStyle = 'rgba(8, 13, 19, 0.84)';
  ctx.strokeStyle = 'rgba(53, 80, 106, 0.85)';
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.rect(left, top, width, height);
  ctx.fill();
  ctx.stroke();

  ctx.textAlign = 'left';
  ctx.textBaseline = 'middle';
  ctx.fillStyle = COLORS.muted;
  ctx.fillText(title, left + 10, top + 10);
  let y = top + 30;
  for (const item of items) {
    const markerX = left + 15;
    if (item.kind === 'line') {
      ctx.strokeStyle = item.color;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(markerX - 5, y);
      ctx.lineTo(markerX + 5, y);
      ctx.stroke();
    } else {
      ctx.beginPath();
      if (item.kind === 'diamond') {
        const radius = 4.5;
        ctx.moveTo(markerX, y - radius);
        ctx.lineTo(markerX + radius, y);
        ctx.lineTo(markerX, y + radius);
        ctx.lineTo(markerX - radius, y);
        ctx.closePath();
      } else if (item.kind === 'square') {
        const size = 6;
        ctx.rect(markerX - size / 2, y - size / 2, size, size);
      } else if (item.kind === 'triangle') {
        ctx.moveTo(markerX, y - 5);
        ctx.lineTo(markerX + 5, y + 4);
        ctx.lineTo(markerX - 5, y + 4);
        ctx.closePath();
      } else if (item.kind === 'ring') {
        ctx.arc(markerX, y, 4.5, 0, Math.PI * 2);
      } else {
        ctx.arc(markerX, y, 4, 0, Math.PI * 2);
      }
      if (item.kind === 'ring') {
        ctx.strokeStyle = item.color;
        ctx.lineWidth = 2;
        ctx.stroke();
      } else {
        ctx.fillStyle = item.color;
        ctx.globalAlpha = 0.9;
        ctx.fill();
        ctx.globalAlpha = 1;
        ctx.strokeStyle = 'rgba(6, 11, 17, 0.9)';
        ctx.lineWidth = 1;
        ctx.stroke();
      }
    }
    ctx.fillStyle = item.color;
    ctx.fillText(item.label, left + 26, y + 0.5);
    y += 16;
  }
  ctx.textAlign = 'start';
  ctx.textBaseline = 'alphabetic';
}

/* ========================================================================== */
/*  AI map                                                                    */
/* ========================================================================== */

async function loadAIMap() {
  if (!state.levelId) return;
  const level = state.levelById.get(state.levelId);
  if (!level) return;
  showLoading(`Загрузка AI-сетки ${level.name}…`);
  try {
    const aiBuffer = await fetchBuffer(`/api/level/${encodeURIComponent(level.name)}/ai`);
    const levelMeta = (state.meta.levels || [])
      .find((item) => item.id === state.levelId);
    let gctBuffer = null;
    if (!levelMeta || levelMeta.gct) {
      try {
        gctBuffer = await fetchBuffer(`/api/level/${encodeURIComponent(level.name)}/gct`);
      } catch (error) {
        console.warn('AI GCT:', error);
      }
    }
    state.ai = parseAIMap(aiBuffer, gctBuffer, state.levelId);
    const hasGct = !!gctBuffer;
    state.ai.gctAvailable = hasGct;
    buildAIRaster(state.ai);
    const regionBox = $('ai-region');
    if (regionBox) regionBox.disabled = !hasGct;
    $('ai-status').textContent = `${state.ai.header.count} нод`
      + (hasGct ? '' : ' · GCT нет');
    if (state.view === 'ai') fit();
    draw();
    toast(`AI-сетка ${level.name}: ${state.ai.header.count} нод`
      + (hasGct ? '' : ' (регионы недоступны: нет level.gct)'));
  } catch (error) {
    console.error(error);
    $('ai-status').textContent = 'ошибка';
    toast(`AI-сетка: ${error.message}`);
  } finally {
    hideLoading();
  }
}

function parseAIMap(aiBuffer, gctBuffer, levelId) {
  const dv = new DataView(aiBuffer);
  const version = dv.getUint32(0, true);
  const count = dv.getUint32(4, true);
  const cellSize = dv.getFloat32(8, true);
  const sizeY = dv.getFloat32(12, true);
  const min = [
    dv.getFloat32(16, true), dv.getFloat32(20, true), dv.getFloat32(24, true),
  ];
  const max = [
    dv.getFloat32(28, true), dv.getFloat32(32, true), dv.getFloat32(36, true),
  ];
  const rowLength = Math.floor((max[2] - min[2]) / cellSize + 1.5);
  const columnLength = Math.floor((max[0] - min[0]) / cellSize + 1.5);
  const bytes = new Uint8Array(aiBuffer);
  const links = new Int32Array(count * 4);
  const xIndex = new Uint16Array(count);
  const zIndex = new Uint16Array(count);
  const nodeSize = version >= 10 ? 23 : 21;
  const xzOffset = version >= 10 ? 18 : 16;
  for (let i = 0; i < count; i += 1) {
    const offset = 56 + i * nodeSize;
    const u0 = dv.getUint32(offset, true);
    const u1 = dv.getUint32(offset + 2, true);
    const u2 = dv.getUint32(offset + 5, true);
    const u3 = dv.getUint32(offset + 8, true);
    links[i * 4 + 0] = u0 & 0x7fffff;
    links[i * 4 + 1] = (u1 >>> 7) & 0x7fffff;
    links[i * 4 + 2] = (u2 >>> 6) & 0x7fffff;
    links[i * 4 + 3] = (u3 >>> 5) & 0x7fffff;
    const xz = bytes[offset + xzOffset]
      | (bytes[offset + xzOffset + 1] << 8)
      | (bytes[offset + xzOffset + 2] << 16);
    xIndex[i] = Math.floor(xz / rowLength);
    zIndex[i] = xz % rowLength;
  }

  let regions = new Uint16Array(0);
  if (gctBuffer && gctBuffer.byteLength >= 60) {
    const gdv = new DataView(gctBuffer);
    const gctCount = gdv.getUint32(12, true);
    regions = new Uint16Array(gctCount);
    const dataOffset = 60;
    for (let i = 0; i < gctCount; i += 1) {
      regions[i] = gdv.getUint16(dataOffset + i * 6, true);
    }
  }

  const oneWayLinks = [];
  for (let i = 0; i < count; i += 1) {
    for (let k = 0; k < 4; k += 1) {
      const target = links[i * 4 + k];
      if (target >= count) continue;
      let reverse = false;
      for (let r = 0; r < 4; r += 1) {
        if (links[target * 4 + r] === i) {
          reverse = true;
          break;
        }
      }
      if (!reverse) oneWayLinks.push([i, target]);
    }
  }

  return {
    levelId,
    header: {
      version, count, cell_size: cellSize, size_y: sizeY, min, max,
      row_length: rowLength, column_length: columnLength,
    },
    links,
    xIndex,
    zIndex,
    regions,
    oneWayLinks,
    raster: null,
  };
}

function buildAIRaster(ai) {
  const header = ai.header;
  const count = header.count;
  const columnLength = header.column_length;
  const rowLength = header.row_length;
  const raster = document.createElement('canvas');
  raster.width = columnLength;
  raster.height = rowLength;
  const rasterCtx = raster.getContext('2d');
  const image = rasterCtx.createImageData(columnLength, rowLength);
  const data = image.data;
  const regionMode = state.style.aiRegions && ai.regions.length >= count;
  for (let i = 0; i < count; i += 1) {
    const x = ai.xIndex[i];
    const z = rowLength - 1 - ai.zIndex[i];
    if (x < 0 || x >= columnLength || z < 0 || z >= rowLength) continue;
    const pixel = (z * columnLength + x) * 4;
    let rgb;
    if (regionMode) {
      const region = ai.regions[i] || 0;
      const hue = (region * 137.508) % 360;
      rgb = hslToRgb(hue, 0.42, 0.28);
    } else {
      let linkCount = 0;
      for (let k = 0; k < 4; k += 1) {
        if (ai.links[i * 4 + k] < count) linkCount += 1;
      }
      const value = 22 + linkCount * 11;
      rgb = [value, value + 4, value + 8];
    }
    data[pixel] = rgb[0];
    data[pixel + 1] = rgb[1];
    data[pixel + 2] = rgb[2];
    data[pixel + 3] = 255;
  }
  rasterCtx.putImageData(image, 0, 0);
  ai.raster = raster;
  return ai;
}

function drawAIMap() {
  const showGraph = state.style.aiGraph && state.style.showGameGraph;
  if (!state.ai || state.ai.levelId !== state.levelId) {
    if (showGraph) drawLevel();
    drawMarkers();
    ctx.font = '12px Segoe UI, Arial';
    ctx.fillStyle = COLORS.muted;
    ctx.textAlign = 'center';
    ctx.fillText('AI-сетка не загружена — нажмите «Загрузить AI-сетку»', state.width / 2, state.height - 28);
    ctx.textAlign = 'start';
    return;
  }
  const ai = state.ai;
  const header = ai.header;
  const count = header.count;
  const scale = state.transform.scale;
  const cell = header.cell_size;
  drawLevelBackdrop();
  const x0 = screenX(header.min[0]);
  const y0 = screenY(header.max[2]);
  const width = header.column_length * cell * scale;
  const height = header.row_length * cell * scale;
  ctx.imageSmoothingEnabled = scale <= 3;
  ctx.globalAlpha = 0.68;
  ctx.drawImage(ai.raster, x0, y0, width, height);
  ctx.globalAlpha = 1;
  ctx.imageSmoothingEnabled = false;

  if (state.style.aiNodes && scale > 3.5 && count <= AI_NODE_DRAW_LIMIT) {
    const left = world(0, 0);
    const right = world(state.width, state.height);
    const minX = Math.min(left.x, right.x);
    const maxX = Math.max(left.x, right.x);
    const minZ = Math.min(left.z, right.z);
    const maxZ = Math.max(left.z, right.z);
    const atlas = state.aiAtlasGlyphs || state.aiAtlasDark || state.aiAtlas;
    const tileSize = Math.max(2.2, cell * state.style.aiNodeScale * scale);
    const step = scale > 12 ? 1 : (scale > 6 ? 2 : 3);
    ctx.globalAlpha = 0.9;
    for (let i = 0; i < count; i += step) {
      const x = header.min[0] + ai.xIndex[i] * cell;
      const z = header.min[2] + ai.zIndex[i] * cell;
      if (x < minX || x > maxX || z < minZ || z > maxZ) continue;
      let k = 0;
      for (let linkIndex = 0; linkIndex < 4; linkIndex += 1) {
        if (ai.links[i * 4 + linkIndex] < count) k |= 1 << linkIndex;
      }
      const sx = screenX(x) - tileSize / 2;
      const sy = screenY(z) - tileSize / 2;
      if (atlas) {
        const tile = atlas.width / 4;
        ctx.drawImage(
          atlas,
          (k % 4) * tile,
          Math.floor(k / 4) * tile,
          tile, tile,
          sx, sy, tileSize, tileSize,
        );
        if (k === 0) {
          ctx.fillStyle = 'rgba(225, 240, 252, 0.55)';
          ctx.fillRect(sx + tileSize / 2 - 0.7, sy + tileSize / 2 - 0.7, 1.4, 1.4);
        }
      } else {
        ctx.fillStyle = 'rgba(225, 240, 252, 0.4)';
        ctx.fillRect(sx, sy, 1.4, 1.4);
      }
    }
    ctx.globalAlpha = 1;
  }

  const showAiLinks = state.style.aiLinks;
  const showAiOneWay = state.style.aiOneWay;
  if (showAiLinks || showAiOneWay) {
    const left = world(0, 0);
    const right = world(state.width, state.height);
    const minX = Math.min(left.x, right.x);
    const maxX = Math.max(left.x, right.x);
    const minZ = Math.min(left.z, right.z);
    const maxZ = Math.max(left.z, right.z);

    if (showAiLinks) {
      let step = 1;
      if (scale < 3) step = Math.max(1, Math.round(count / 4000));
      else if (scale < 6) step = Math.max(1, Math.round(count / 8000));
      else if (scale < 10) step = Math.max(1, Math.round(count / 20000));
      const alpha = scale < 2 ? 0.10 : scale < 6 ? 0.18 : scale < 12 ? 0.28 : 0.38;
      ctx.strokeStyle = `rgba(170, 205, 235, ${alpha})`;
      ctx.lineWidth = Math.max(0.35, 0.7 * state.style.edgeWidth)
        * (scale < 1 ? 0.75 : 1);
      for (let i = 0; i < count; i += step) {
        const x = header.min[0] + ai.xIndex[i] * cell;
        const z = header.min[2] + ai.zIndex[i] * cell;
        if (x < minX || x > maxX || z < minZ || z > maxZ) continue;
        const sx = screenX(x);
        const sy = screenY(z);
        for (let k = 0; k < 4; k += 1) {
          const target = ai.links[i * 4 + k];
          if (target >= count) continue;
          const reverse = hasAILink(ai, target, i);
          if (showAiOneWay && !reverse) continue;
          if (step === 1 && reverse && target < i) continue;
          const tx = header.min[0] + ai.xIndex[target] * cell;
          const tz = header.min[2] + ai.zIndex[target] * cell;
          ctx.beginPath();
          ctx.moveTo(sx, sy);
          ctx.lineTo(screenX(tx), screenY(tz));
          ctx.stroke();
        }
      }
    }

    if (showAiOneWay && ai.oneWayLinks.length) {
      const alpha = scale < 1 ? 0.55 : scale < 4 ? 0.72 : 0.9;
      ctx.strokeStyle = `rgba(255, 107, 107, ${alpha})`;
      ctx.lineWidth = Math.max(0.55, 1.2 * state.style.edgeWidth)
        * (scale < 1 ? 0.8 : 1);
      for (const [i, target] of ai.oneWayLinks) {
        const x = header.min[0] + ai.xIndex[i] * cell;
        const z = header.min[2] + ai.zIndex[i] * cell;
        if (x < minX || x > maxX || z < minZ || z > maxZ) continue;
        const tx = header.min[0] + ai.xIndex[target] * cell;
        const tz = header.min[2] + ai.zIndex[target] * cell;
        const sx = screenX(x);
        const sy = screenY(z);
        const tsx = screenX(tx);
        const tsy = screenY(tz);
        ctx.beginPath();
        ctx.moveTo(sx, sy);
        ctx.lineTo(tsx, tsy);
        ctx.stroke();
        if (scale > 1.2) {
          drawArrow(sx, sy, tsx, tsy, 'rgba(255, 107, 107, 0.95)', edgeArrowSize(3));
        }
      }
    }
  }

  if (showGraph) {
    if (state.style.showEdges || state.style.showOneWay) drawLevelEdgesOnly();
    drawLevelVerticesOnly();
    drawMarkers();
    if (state.style.showNames && vertexLabelsPossible() && scale > 0.45) {
      drawVertexNames(state.levelId);
    }
  }
  drawSpawnObjects();
  drawSimulationLinks();
  drawSmartTerrains();
  drawRespawners();
}

function hasAILink(ai, from, target) {
  for (let k = 0; k < 4; k += 1) {
    if (ai.links[from * 4 + k] === target) return true;
  }
  return false;
}

function drawLevelEdgesOnly() {
  const ids = state.levelVertices.get(state.levelId) || [];
  const showOneWay = state.style.showOneWay;
  const showEdges = state.style.showEdges;
  ctx.lineWidth = 0.7 * state.style.edgeWidth;
  for (const id of ids) {
    const vertex = state.vertices[id];
    for (const [target] of vertex.edges) {
      const other = state.vertices[target];
      if (!other || other.level !== state.levelId) continue;
      const oneWay = state.oneWaySet.has(`${id},${target}`);
      if (!showEdges && !(oneWay && showOneWay)) continue;
      ctx.strokeStyle = oneWay && showOneWay
        ? 'rgba(255, 180, 84, 0.45)'
        : 'rgba(190, 215, 235, 0.18)';
      const x1 = screenX(vertex.local[0]);
      const y1 = screenY(vertex.local[2]);
      const x2 = screenX(other.local[0]);
      const y2 = screenY(other.local[2]);
      ctx.beginPath();
      ctx.moveTo(x1, y1);
      ctx.lineTo(x2, y2);
      ctx.stroke();
      if (oneWay && showOneWay && state.transform.scale > 0.8) {
        drawArrow(x1, y1, x2, y2, 'rgba(255, 180, 84, 0.7)', edgeArrowSize(3));
      }
    }
  }
  ctx.lineWidth = 1;
}

function drawLevelVerticesOnly() {
  const ids = state.levelVertices.get(state.levelId) || [];
  const filter = state.filterMasks && state.masks.length > 0;
  const showRestricted = state.style.showRestricted;
  const showTransitions = state.style.showTransitions;
  for (const id of ids) {
    const vertex = state.vertices[id];
    const restricted = vertex.types[1] !== 0;
    const transition = hasCrossEdge(vertex, state.levelId);
    const highlightRestricted = restricted && showRestricted;
    const highlightTransition = transition && showTransitions;
    if (!state.style.showVertices && !highlightRestricted && !highlightTransition) continue;
    const matched = !filter || maskMatch(vertex, state.masks);
    const x = screenX(vertex.local[0]);
    const y = screenY(vertex.local[2]);
    if (x < -20 || x > state.width + 20 || y < -20 || y > state.height + 20) continue;
    ctx.beginPath();
    ctx.arc(x, y, 4.2 * state.style.vertexScale, 0, Math.PI * 2);
    ctx.fillStyle = vertexFillColor(
      matched, highlightRestricted, highlightTransition, '#eaf2fb');
    ctx.fill();
    ctx.strokeStyle = 'rgba(10, 15, 22, 0.85)';
    ctx.lineWidth = 1;
    ctx.stroke();
  }
}

/* ========================================================================== */
/*  Names                                                                     */
/* ========================================================================== */

async function loadNames(levelId, redraw = true) {
  if (state.namesLoaded.has(levelId)) return;
  const level = state.levelById.get(levelId);
  if (!level) return;
  try {
    const payload = await fetchJson(`/api/spawn/${encodeURIComponent(level.name)}`);
    for (const point of payload.points || []) {
      if (point.vertex != null && !state.names.has(point.vertex)) {
        state.names.set(point.vertex, point.name);
      }
    }
    state.namesLoaded.add(levelId);
    if (redraw && ['map', 'level', 'ai'].includes(state.view)) draw();
  } catch (error) {
    console.warn('names:', error);
  }
}

async function loadAllNames() {
  const pending = state.levels.filter((level) => !state.namesLoaded.has(level.id));
  if (!pending.length) return;
  await Promise.all(pending.map((level) => loadNames(level.id, false)));
  if (['map', 'level', 'ai'].includes(state.view)) draw();
}

function nameOf(vertexId) {
  return state.names.get(vertexId) || '';
}

/* ========================================================================== */
/*  Simulation                                                                */
/* ========================================================================== */

function vertexAccessible(vertex, masks) {
  return maskMatch(vertex, masks);
}

function dijkstra(startId, targetId, masks, engineMode) {
  const count = state.vertices.length;
  const dist = new Float64Array(count);
  dist.fill(Number.POSITIVE_INFINITY);
  const prev = new Int32Array(count);
  prev.fill(-1);
  const visited = new Uint8Array(count);
  const startAccessible = maskMatch(state.vertices[startId], masks);
  const filter = engineMode ? startAccessible : true;
  dist[startId] = 0;

  // Small binary heap.
  const heap = [];
  const push = (node) => {
    heap.push(node);
    let index = heap.length - 1;
    while (index > 0) {
      const parent = (index - 1) >> 1;
      if (dist[heap[parent]] <= dist[heap[index]]) break;
      [heap[parent], heap[index]] = [heap[index], heap[parent]];
      index = parent;
    }
  };
  const pop = () => {
    const first = heap[0];
    const last = heap.pop();
    if (heap.length) {
      heap[0] = last;
      let index = 0;
      while (true) {
        const left = index * 2 + 1;
        const right = left + 1;
        let smallest = index;
        if (left < heap.length && dist[heap[left]] < dist[heap[smallest]]) smallest = left;
        if (right < heap.length && dist[heap[right]] < dist[heap[smallest]]) smallest = right;
        if (smallest === index) break;
        [heap[index], heap[smallest]] = [heap[smallest], heap[index]];
        index = smallest;
      }
    }
    return first;
  };

  push(startId);
  while (heap.length) {
    const current = pop();
    if (visited[current]) continue;
    visited[current] = 1;
    if (current === targetId) break;
    for (const [next, distance] of state.adjacency[current]) {
      if (visited[next]) continue;
      const vertex = state.vertices[next];
      if (!filter && next !== startId) {
        // engine mode: masks disabled entirely
      } else if (filter && !vertexAccessible(vertex, masks)) {
        continue;
      }
      const candidate = dist[current] + (Number.isFinite(distance) ? distance : 1);
      if (candidate < dist[next]) {
        dist[next] = candidate;
        prev[next] = current;
        push(next);
      }
    }
  }
  if (!Number.isFinite(dist[targetId])) return null;
  const path = [];
  let node = targetId;
  while (node !== -1) {
    path.push(node);
    node = prev[node];
  }
  path.reverse();
  return { path, distance: dist[targetId] };
}

function reachableFrom(startId, masks, engineMode) {
  const startAccessible = maskMatch(state.vertices[startId], masks);
  const filter = engineMode ? startAccessible : true;
  const seen = new Uint8Array(state.vertices.length);
  const queue = [startId];
  seen[startId] = 1;
  while (queue.length) {
    const current = queue.pop();
    for (const [next] of state.adjacency[current]) {
      if (seen[next]) continue;
      if (filter && !maskMatch(state.vertices[next], masks)) continue;
      seen[next] = 1;
      queue.push(next);
    }
  }
  const vertices = [];
  for (let index = 0; index < seen.length; index += 1) {
    if (seen[index]) vertices.push(index);
  }
  return { vertices, seen };
}

function pathDetails(path) {
  const levels = [];
  let previousLevel = null;
  let restricted = 0;
  let oneWay = 0;
  for (let index = 0; index < path.length; index += 1) {
    const vertex = state.vertices[path[index]];
    if (vertex.level !== previousLevel) {
      levels.push(vertex.level);
      previousLevel = vertex.level;
    }
    if (vertex.types[1] !== 0) restricted += 1;
    if (index > 0) {
      const previous = path[index - 1];
      if (state.oneWaySet.has(`${previous},${path[index]}`)) oneWay += 1;
    }
  }
  return { levels, restricted, oneWay };
}

function smartRouteSummary() {
  if (!state.smartRoute) return '';
  const from = state.smartByName.get(state.smartRoute.from);
  const to = state.smartByName.get(state.smartRoute.to);
  if (!from || !to) return '';
  return `ST: ${from.name} [${from.type || '?'}] → ${to.name} [${to.type || '?'}]`;
}

function runPath() {
  if (state.start == null || state.target == null) {
    updateResult('Сначала выберите старт и цель (кнопки «Старт»/«Цель»).', 'fail');
    return;
  }
  ensureGraphVisible();
  const result = dijkstra(state.start, state.target, state.masks, state.engineMode);
  state.reachable = null;
  state.fail = null;
  state.anim = null;
  $('btn-animate').disabled = true;
  if (!result) {
    state.path = null;
    analyzeFailure();
    draw();
    return;
  }
  state.path = result;
  $('btn-animate').disabled = false;
  const details = pathDetails(result.path);
  const levelsText = details.levels
    .map((levelId) => state.levelById.get(levelId)?.name || levelId)
    .join(' → ');
  updateResult(
    `Путь: ${result.path.length} вершин · ${fmt(result.distance)} м\n` +
    `Уровни: ${levelsText}\n` +
    `restricted на пути: ${details.restricted} · one-way рёбер: ${details.oneWay}\n` +
    `маска: ${state.masks.map((mask) => mask.join(',')).join(' ; ')}` +
    (smartRouteSummary() ? `\n${smartRouteSummary()}` : ''),
    'ok',
  );
  draw();
}

function analyzeFailure() {
  if (state.start == null || state.target == null) return;
  const reachable = reachableFrom(state.start, state.masks, state.engineMode);
  const reachableSet = new Set(reachable.vertices);
  const frontierMap = new Map();
  for (const id of reachable.vertices) {
    for (const [next] of state.adjacency[id]) {
      if (reachableSet.has(next)) continue;
      const vertex = state.vertices[next];
      if (maskMatch(vertex, state.masks)) continue;
      if (!frontierMap.has(next)) {
        frontierMap.set(next, vertex);
      }
    }
  }
  const frontier = [...frontierMap.values()];

  // One-way edges crossing the reachable boundary in either direction.
  const oneWayCut = [];
  for (const id of reachable.vertices) {
    for (const [next] of state.adjacency[id]) {
      if (reachableSet.has(next)) continue;
      if (state.oneWaySet.has(`${id},${next}`)) {
        oneWayCut.push({ from: id, to: next });
      }
    }
  }
  for (let id = 0; id < state.vertices.length; id += 1) {
    if (reachableSet.has(id)) continue;
    for (const [next] of state.adjacency[id]) {
      if (!reachableSet.has(next)) continue;
      if (state.oneWaySet.has(`${id},${next}`)) {
        oneWayCut.push({ from: id, to: next });
      }
    }
  }

  const levels = [...new Set(reachable.vertices.map((id) => state.vertices[id].level))]
    .map((levelId) => state.levelById.get(levelId)?.name || levelId);
  state.fail = { frontier, oneWayCut, reachableCount: reachable.vertices.length };
  state.reachable = { vertices: reachable.vertices };

  const targetReachable = reachableSet.has(state.target);
  const lines = [];
  lines.push(`Пути нет. Достижимо вершин: ${reachable.vertices.length}`);
  lines.push(`Достижимые уровни: ${levels.join(', ') || '—'}`);
  lines.push(`Цель достижима: ${targetReachable ? 'да' : 'нет'}`);
  if (frontier.length) {
    lines.push('');
    lines.push(`Restricted-фронт (${frontier.length}):`);
    for (const vertex of frontier.slice(0, 12)) {
      const name = nameOf(vertex.id);
      lines.push(
        `  v${vertex.id} [${vertex.types.join(',')}] ` +
        `${name ? name + ' ' : ''}(${fmt(vertex.local[0])}, ${fmt(vertex.local[2])}) ` +
        `[${state.levelById.get(vertex.level)?.name || vertex.level}]`,
      );
    }
    if (frontier.length > 12) lines.push(`  … ещё ${frontier.length - 12}`);
  }
  if (oneWayCut.length) {
    lines.push('');
    lines.push(`Односторонний разрыв (${oneWayCut.length} рёбер):`);
    for (const edge of oneWayCut.slice(0, 12)) {
      const from = state.vertices[edge.from];
      const to = state.vertices[edge.to];
      lines.push(
        `  v${edge.from} → v${edge.to} ` +
        `(${state.levelById.get(from.level)?.name || from.level} → ` +
        `${state.levelById.get(to.level)?.name || to.level})`,
      );
    }
    if (oneWayCut.length > 12) lines.push(`  … ещё ${oneWayCut.length - 12}`);
  }
  if (!frontier.length && !oneWayCut.length) {
    lines.push('Фронт пуст: вероятно, цель отрезана топологией графа.');
  }
  if (smartRouteSummary()) {
    lines.push('');
    lines.push(smartRouteSummary());
  }
  updateResult(lines.join('\n'), 'fail');
}

function runReachability() {
  if (state.start == null) {
    updateResult('Сначала выберите старт.', 'fail');
    return;
  }
  ensureGraphVisible();
  const reachable = reachableFrom(state.start, state.masks, state.engineMode);
  const levels = [...new Set(reachable.vertices.map((id) => state.vertices[id].level))]
    .map((levelId) => state.levelById.get(levelId)?.name || levelId);
  state.reachable = { vertices: reachable.vertices };
  state.path = null;
  state.fail = null;
  $('btn-animate').disabled = true;
  updateResult(
    `Достижимо вершин: ${reachable.vertices.length}\n` +
    `Уровни: ${levels.join(', ') || '—'}\n` +
    `Маска: ${state.masks.map((mask) => mask.join(',')).join(' ; ')}`,
    'ok',
  );
  draw();
}

function clearSimulation() {
  state.path = null;
  state.reachable = null;
  state.fail = null;
  state.anim = null;
  $('btn-animate').disabled = true;
  updateResult('Симуляция сброшена.', 'muted');
  draw();
}

function updateResult(text, className) {
  const node = $('result');
  node.textContent = text;
  node.className = `result ${className || ''}`.trim();
}

/* ========================================================================== */
/*  Animation                                                                 */
/* ========================================================================== */

function startAnimation() {
  if (!state.path || state.path.path.length < 2) return;
  if (state.anim) {
    state.anim = null;
    $('btn-animate').textContent = 'Анимация';
    draw();
    return;
  }
  state.anim = {
    index: 0,
    t: 0,
    speed: Number($('anim-speed').value),
    last: performance.now(),
  };
  $('btn-animate').textContent = 'Стоп';
  requestAnimationFrame(animationTick);
}

function animationTick(now) {
  if (!state.anim || !state.path) return;
  const anim = state.anim;
  const path = state.path.path;
  anim.speed = Number($('anim-speed').value) || anim.speed;
  const dt = Math.min(0.1, (now - anim.last) / 1000);
  anim.last = now;
  let travel = anim.speed * dt;
  while (travel > 0 && anim.index < path.length - 1) {
    const fromId = path[anim.index];
    const toId = path[anim.index + 1];
    const from = state.vertices[fromId];
    const to = state.vertices[toId];
    let distance = 1;
    for (const [target, edgeDistance] of state.adjacency[fromId]) {
      if (target === toId) {
        distance = Math.max(0.1, edgeDistance);
        break;
      }
    }
    const remaining = distance * (1 - anim.t);
    if (travel < remaining) {
      anim.t += travel / distance;
      travel = 0;
    } else {
      travel -= remaining;
      anim.index += 1;
      anim.t = 0;
      if (anim.index < path.length - 1) {
        const next = state.vertices[path[anim.index]];
        if (next.level !== state.levelId) {
          state.levelId = next.level;
          $('level-select').value = String(next.level);
          loadNames(next.level);
          if (state.view === 'level') loadLevelTexture(next.level);
          if (state.view === 'level' || state.view === 'ai') {
            fit();
          }
          toast(`Переход: ${state.levelById.get(next.level)?.name || next.level}`);
        }
      }
    }
  }
  if (anim.index >= path.length - 1) {
    state.anim = null;
    $('btn-animate').textContent = 'Анимация';
    draw();
    return;
  }
  draw();
  drawAnimationMarker();
  requestAnimationFrame(animationTick);
}

function drawAnimationMarker() {
  if (!state.anim || !state.path) return;
  const anim = state.anim;
  const path = state.path.path;
  const fromId = path[anim.index];
  const toId = path[Math.min(anim.index + 1, path.length - 1)];
  const from = state.vertices[fromId];
  const to = state.vertices[toId];
  if (!from || !to) return;

  let x;
  let y;
  if (state.view === 'all') {
    const a = allScreen(from, state.allCells);
    const b = allScreen(to, state.allCells);
    if (!a.visible || !b.visible) return;
    x = a.x + (b.x - a.x) * anim.t;
    y = a.y + (b.y - a.y) * anim.t;
  } else if (state.view === 'map') {
    const a = vertexScreenPosition(from);
    const b = vertexScreenPosition(to);
    if (!a.visible || !b.visible) return;
    x = a.x + (b.x - a.x) * anim.t;
    y = a.y + (b.y - a.y) * anim.t;
  } else if (state.view === 'level' || state.view === 'ai') {
    if (from.level !== state.levelId || to.level !== state.levelId) return;
    x = screenX(from.local[0] + (to.local[0] - from.local[0]) * anim.t);
    y = screenY(from.local[2] + (to.local[2] - from.local[2]) * anim.t);
  } else {
    return;
  }

  ctx.beginPath();
  ctx.arc(x, y, 6, 0, Math.PI * 2);
  ctx.fillStyle = '#ffffff';
  ctx.fill();
  ctx.beginPath();
  ctx.arc(x, y, 10, 0, Math.PI * 2);
  ctx.strokeStyle = 'rgba(105, 227, 154, 0.9)';
  ctx.lineWidth = 2;
  ctx.stroke();
}

/* ========================================================================== */
/*  Interaction                                                               */
/* ========================================================================== */

function setLevel(levelId) {
  state.levelId = levelId;
  state.ai = state.ai && state.ai.levelId === levelId ? state.ai : null;
  $('level-select').value = String(levelId);
  if (state.ai) {
    $('ai-status').textContent = `${state.ai.header.count} нод`;
  } else {
    $('ai-status').textContent = 'не загружена';
  }
  state.selected = null;
  clearObjectSelection();
  state.hover = null;
  state.path = null;
  state.reachable = null;
  state.fail = null;
  state.anim = null;
  $('btn-animate').disabled = true;
  loadLevelTexture(levelId);
  updateLevelTextureSelect(levelId);
  loadNames(levelId);
  fit();
  draw();
  updateInspector(null);
}

function nearestVertex(screenXValue, screenYValue, maxDistance = 14) {
  if (state.view === 'world') return null;
  if (['map', 'level', 'ai'].includes(state.view) && !state.style.showGameGraph) {
    return null;
  }
  let best = null;
  let bestDistance = maxDistance;
  if (state.view === 'all') {
    const cells = state.allCells || allLayout();
    state.allCells = cells;
    for (const vertex of state.vertices) {
      if (!vertexVisible(vertex)) continue;
      const pos = allScreen(vertex, cells);
      if (!pos.visible) continue;
      const distance = Math.hypot(pos.x - screenXValue, pos.y - screenYValue);
      if (distance < bestDistance) {
        bestDistance = distance;
        best = vertex;
      }
    }
    return best;
  }
  if (state.view === 'map') {
    for (const vertex of state.vertices) {
      if (!vertexVisible(vertex)) continue;
      const pos = vertexScreenPosition(vertex);
      if (!pos.visible) continue;
      const distance = Math.hypot(pos.x - screenXValue, pos.y - screenYValue);
      if (distance < bestDistance) {
        bestDistance = distance;
        best = vertex;
      }
    }
    return best;
  }
  const candidates = (state.levelVertices.get(state.levelId) || [])
    .map((id) => state.vertices[id]);
  for (const vertex of candidates) {
    if (!vertex) continue;
    if (!vertexVisible(vertex)) continue;
    const x = screenX(vertex.local[0]);
    const y = screenY(vertex.local[2]);
    const distance = Math.hypot(x - screenXValue, y - screenYValue);
    if (distance < bestDistance) {
      bestDistance = distance;
      best = vertex;
    }
  }
  return best;
}

function nearestLevel(screenXValue, screenYValue, maxDistance = 24) {
  let best = null;
  let bestDistance = maxDistance;
  const positions = state.levelMapPositions || new Map();
  for (const level of state.levels) {
    const pos = positions.get(level.id);
    if (!pos) continue;
    const distance = Math.hypot(pos.x - screenXValue, pos.y - screenYValue);
    if (distance < bestDistance) {
      bestDistance = distance;
      best = level;
    }
  }
  return best;
}

function clearObjectSelection() {
  state.selectedSmart = null;
  state.selectedRespawner = null;
  state.selectedSpawn = null;
}

function selectVertex(vertex) {
  clearObjectSelection();
  state.selected = vertex ? vertex.id : null;
  updateInspector(vertex);
  draw();
}

function setInspector(title, lines) {
  const node = $('inspector');
  node.className = 'inspector';
  node.innerHTML = `<b>${esc(title)}</b>${lines.length ? `<br>${lines.join('<br>')}` : ''}`;
}

function normalizeConfigPath(path) {
  let clean = String(path || '').trim().replace(/\\/g, '/').replace(/^\/+/, '');
  while (/^(gamedata\/)?configs?\//i.test(clean)) {
    clean = clean.replace(/^(gamedata\/)?configs?\//i, '');
  }
  return clean;
}

function configSlotHtml(path) {
  const clean = normalizeConfigPath(path);
  if (!clean) return '';
  return `<div id="inspector-cfg" data-cfg="${esc(clean)}" `
    + `class="cfg-loading">Читаю config/${esc(clean)}…</div>`;
}

function customCfgPath(custom) {
  if (!custom) return '';
  const match = /(?:^|\r?\n)\s*cfg\s*=\s*([^\r\n;]+)/i.exec(custom);
  if (!match) return '';
  let path = match[1].trim();
  if ((path.startsWith('"') && path.endsWith('"'))
      || (path.startsWith("'") && path.endsWith("'"))) {
    path = path.slice(1, -1).trim();
  }
  return normalizeConfigPath(path);
}

async function fillInspectorConfig(relative) {
  const clean = normalizeConfigPath(relative);
  const slot = document.getElementById('inspector-cfg');
  if (!slot || slot.dataset.cfg !== clean) return;
  try {
    const payload = await fetchJson(
      `/api/config_text?path=${encodeURIComponent(clean)}`);
    if (slot.dataset.cfg !== clean) return;
    slot.className = 'cfg-file';
    slot.innerHTML = `<div class="cfg-title">${esc(payload.name || clean)}</div>`
      + `<pre class="cfg-text">${esc(payload.text || '')}</pre>`
      + (payload.truncated
        ? '<div class="hint">Файл показан не полностью (слишком большой).</div>'
        : '');
  } catch (error) {
    if (slot.dataset.cfg !== clean) return;
    slot.className = 'cfg-loading';
    slot.textContent = `Не удалось прочитать config/${clean}: ${error.message}`;
  }
}

function inspectSmartTerrain(item) {
  state.selected = null;
  state.selectedSmart = item.name;
  state.selectedRespawner = null;
  state.selectedSpawn = null;
  const cfgPath = normalizeConfigPath(item.config || '');
  const sim = item.sim || {};
  const lines = [
    `тип: ${esc(smartTerrainTypeLabel(item.type))}`,
    `уровень: <b>${esc(item.level_name)}</b>`,
    `вместимость: ${item.capacity == null ? '?' : fmt(item.capacity, 0)}`,
    `сообщества: ${esc(item.communities.join(', ') || 'не ограничены')}`,
    `пребывание: ${esc(item.stay || 'по умолчанию')}`,
    `конфиг: ${esc(item.config || '—')}`,
    `ближайшая вершина: v${item.vertex} (${fmt(item.distance ?? 0)} м)`,
  ];
  if (sim.sim_type) lines.push(`sim_type: <b>${esc(sim.sim_type)}</b>`);
  if (sim.squad_id) lines.push(`squad_id: ${esc(sim.squad_id)}`);
  if (sim.respawn_sector) {
    lines.push(`respawn_sector: ${esc(sim.respawn_sector)}`
      + (sim.respawn_radius ? ` · радиус ${esc(sim.respawn_radius)}` : ''));
  }
  if (sim.max_population) lines.push(`max_population: ${esc(sim.max_population)}`);
  const flags = [];
  for (const [key, label] of [
    ['important_point', 'important'],
    ['mutant_lair', 'lair'],
    ['no_mutant', 'no_mutant'],
    ['forbidden_point', 'forbidden'],
  ]) {
    if (String(sim[key] || '').toLowerCase() === 'true') flags.push(label);
  }
  if (flags.length) lines.push(`флаги: ${esc(flags.join(', '))}`);
  const restrictors = [];
  for (const [key, label] of [
    ['def_restr', 'def'], ['att_restr', 'att'], ['safe_restr', 'safe'],
  ]) {
    if (sim[key]) restrictors.push(`${label}: ${sim[key]}`);
  }
  if (restrictors.length) lines.push(`рестрикторы: ${esc(restrictors.join(' · '))}`);
  if (sim.spawn_point) lines.push(`spawn_point: ${esc(sim.spawn_point)}`);
  if (sim.sim_avail) lines.push(`sim_avail: ${esc(sim.sim_avail)}`);
  const cluster = state.simulation?.level_clusters?.[item.level_name];
  if (cluster != null) lines.push(`кластер уровня: ${esc(cluster)}`);
  if (item.targets?.length) {
    lines.push(`цели: ${esc(item.targets.join(', '))}`);
  }
  const starts = state.simulation?.start_positions?.[item.name] || [];
  if (starts.length) {
    const groups = new Map();
    for (const entry of starts) {
      const group = groups.get(entry.squad)
        || { ...entry, count: 0 };
      group.count += 1;
      groups.set(entry.squad, group);
    }
    const summary = [...groups.values()].map((entry) =>
      `${entry.squad}${entry.count > 1 ? ` ×${entry.count}` : ''}`
      + (entry.faction ? ` [${entry.faction}]` : '')).join(', ');
    lines.push(`стартовые отряды (${starts.length}): ${esc(summary)}`);
  }
  const props = state.simulation?.smart_props?.[item.name.toLowerCase()];
  if (props) {
    const parts = ['base', 'resource', 'surge', 'lair', 'territory', 'actor', 'squad']
      .filter((key) => props[key] != null)
      .map((key) => `${key} ${props[key]}`);
    if (parts.length) lines.push(`приоритеты: ${esc(parts.join(' · '))}`);
  }
  if (cfgPath) lines.push(configSlotHtml(cfgPath));
  setInspector(`Смарт-террейн: ${item.name}`, lines);
  if (cfgPath) fillInspectorConfig(cfgPath);
}

function inspectRespawner(item) {
  state.selected = null;
  state.selectedSmart = null;
  state.selectedRespawner = item.name;
  state.selectedSpawn = null;
  const cfgPath = normalizeConfigPath(item.config || '');
  const spawns = item.spawns
    .map((spawn) => `${spawn.section} (${fmt(spawn.prob, 0)}%)`)
    .join(', ') || 'не указаны';
  const lines = [
    `уровень: <b>${esc(item.level_name)}</b>`,
    `спавнит: ${esc(spawns)}`,
    `максимум: ${fmt(item.max_count ?? 0, 0)} · за тик: ${fmt(item.max_spawn ?? 0, 0)}`,
    `пауза: ${esc(respawnIdleLabel(item))}`,
    `конфиг: ${esc(item.config || '—')}`,
    `ближайшая вершина: v${item.vertex} (${fmt(item.distance ?? 0)} м)`,
  ];
  if (cfgPath) lines.push(configSlotHtml(cfgPath));
  setInspector(`Респавнер: ${item.name}`, lines);
  if (cfgPath) fillInspectorConfig(cfgPath);
}

function inspectSpawnObject(item) {
  state.selected = null;
  state.selectedSmart = null;
  state.selectedRespawner = null;
  state.selectedSpawn = spawnObjectKey(item);
  const cfgPath = customCfgPath(item.custom);
  const lines = [
    `категория: ${esc(spawnCategoryLabel(item.category))}`,
    `секция: ${esc(item.section)}`,
    `уровень: <b>${esc(item.level_name)}</b>`,
    `позиция: x=${fmt(item.pos[0])}, z=${fmt(item.pos[2])}`,
  ];
  if (item.graph_id != null) lines.push(`graph id: ${item.graph_id}`);
  if (item.spawn_id != null) lines.push(`spawn id: ${item.spawn_id}`);
  if (item.state_flags != null) lines.push(spawnStateFlagsHtml(item.state_flags));
  if (item.story_id != null && item.story_id !== 0xFFFFFFFF) {
    lines.push(`story id: ${item.story_id}`);
  }
  if (item.spawn_story_id != null && item.spawn_story_id !== 0xFFFFFFFF) {
    lines.push(`spawn story id: ${item.spawn_story_id}`);
  }
  if (cfgPath) {
    lines.push(`<div id="inspector-cfg" data-cfg="${esc(cfgPath)}" `
      + `class="cfg-loading">Читаю config/${esc(cfgPath)}…</div>`);
  }
  if (item.custom) {
    lines.push('<div class="cfg-title">custom data</div>'
      + `<pre class="custom-data">${esc(item.custom)}</pre>`);
  }
  setInspector(`Спавн-объект: ${item.name}`, lines);
  if (cfgPath) fillInspectorConfig(cfgPath);
}

function updateInspector(vertex) {
  const node = $('inspector');
  if (!vertex) {
    node.className = 'inspector muted';
    node.textContent = 'Кликните по вершине или объекту на карте.';
    return;
  }
  node.className = 'inspector';
  const oneWayOut = vertex.edges.filter(([target]) => !state.edgeSet.has(`${target},${vertex.id}`));
  const oneWayIn = [];
  for (const other of state.vertices) {
    if (other.id === vertex.id) continue;
    for (const [target] of other.edges) {
      if (target === vertex.id && !state.edgeSet.has(`${vertex.id},${other.id}`)) {
        oneWayIn.push(other.id);
      }
    }
  }
  const cross = vertex.edges
    .filter(([target]) => state.vertices[target].level !== vertex.level)
    .map(([target]) => `v${target} → ${state.levelById.get(state.vertices[target].level)?.name || '?'}`);
  const incoming = state.vertices
    .filter((other) => other.edges.some(([target]) => target === vertex.id))
    .length;
  const matched = maskMatch(vertex, state.masks);
  const name = nameOf(vertex.id);
  const lines = [];
  lines.push(`<b>v${vertex.id}</b>${name ? ` · ${esc(name)}` : ''}`);
  lines.push(`уровень: <b>${state.levelById.get(vertex.level)?.name || vertex.level}</b> · node ${vertex.node}`);
  lines.push(`local: ${vertex.local.map((value) => fmt(value, 2)).join(', ')}`);
  lines.push(`types: ${vertex.types.map((value, index) => `<span class="tag${index === 1 && value !== 0 ? ' danger' : ''}">${value}</span>`).join('')}`);
  lines.push(`рёбра: out ${vertex.edges.length} · in ${incoming}`);
  if (oneWayOut.length) {
    lines.push(`one-way out: ${oneWayOut.map(([target]) => `v${target}`).join(', ')}`);
  }
  if (oneWayIn.length) {
    lines.push(`one-way in: ${oneWayIn.map((id) => `v${id}`).join(', ')}`);
  }
  if (cross.length) {
    lines.push(`переходы: ${cross.join(', ')}`);
  }
  lines.push(`маска: ${matched ? '<span class="tag">match</span>' : '<span class="tag danger">blocked</span>'}`);
  if (state.start === vertex.id) lines.push('<span class="tag">start</span>');
  if (state.target === vertex.id) lines.push('<span class="tag warn">target</span>');
  node.innerHTML = lines.join('<br>');
}

function smartTerrainTypeLabel(type) {
  if (type === 'general_lager') return 'лагерь людей';
  if (type === 'general_lair') return 'логово монстров';
  if (type === 'territory') return 'территория';
  if (type === 'resource') return 'ресурсный смарт-террейн';
  if (type === 'base') return 'база';
  if (!type || type === 'default') return 'смарт-террейн';
  return 'особый смарт-террейн';
}

function spawnCategoryConfig(category) {
  return (state.spawnCategories?.categories || [])
    .find((item) => item.id === category) || null;
}

function spawnCategoryLabel(category) {
  const config = spawnCategoryConfig(category);
  if (config?.label) return config.label;
  return {
    graph_point: 'граф-поинты',
    smart_terrain: 'смарт-террейны',
    respawner: 'респавнеры',
  }[category] || category || 'предметы';
}

function spawnLayerEnabled(category) {
  return !!state.style.spawnVisibility?.[category];
}

function spawnCategoryColor(category) {
  return spawnCategoryConfig(category)?.color || '#8fa8bf';
}

function spawnCategoryShape(category) {
  return spawnCategoryConfig(category)?.shape || 'circle';
}

const SPAWN_STATE_FLAGS = [
  { bit: 1, code: 'flUseSwitches',
    on: 'использует ALife switches; в редакторе открывает Can switch online/offline; в рантайме доступен как IsUsingSwitches()',
    off: 'ALife switches не используются' },
  { bit: 2, code: 'flSwitchOnline',
    on: 'разрешён переход в онлайн (can_switch_online)',
    off: 'переход в онлайн запрещён' },
  { bit: 4, code: 'flSwitchOffline',
    on: 'разрешён переход в оффлайн (can_switch_offline)',
    off: 'переход в оффлайн запрещён' },
  { bit: 8, code: 'flInteractive',
    on: 'помечен интерактивным; серверный interactive() также требует visible_for_ai + useful_for_ai',
    off: 'не интерактивен' },
  { bit: 16, code: 'flVisibleForAI',
    on: 'виден AI (spatial type VISIBLEFORAI)',
    off: 'не виден AI' },
  { bit: 32, code: 'flUsefulForAI',
    on: 'полезен для NPC: предмет можно подобрать/использовать',
    off: 'не считается полезным для NPC' },
  { bit: 64, code: 'flOfflineNoMove',
    on: 'не перемещается в оффлайне (move_offline = false)',
    off: 'перемещается в оффлайне (move_offline = true)' },
  { bit: 128, code: 'flUsedAI_Locations',
    on: 'участвует в AI-графе локаций (привязка к вершине level graph)',
    off: 'не привязывается к AI-локациям' },
  { bit: 256, code: 'flGroupBehaviour',
    on: 'включено групповое поведение (реакции группы/сталкера)',
    off: 'групповое поведение выключено' },
  { bit: 512, code: 'flCanSave',
    on: 'сохраняется в сейв и учитывается в реестрах',
    off: 'не сохраняется: не попадает в сейв и реестры сохранения' },
  { bit: 1024, code: 'flVisibleForMap',
    on: 'объект показывается на PDA-карте',
    off: 'объект скрыт с PDA-карты' },
  { bit: 2048, code: 'flUseSmartTerrains',
    on: 'помечен для задач смарт-террейнов (редактор/API; базовый AI флаг напрямую не проверяет)',
    off: 'задачи смарт-террейнов не помечены' },
  { bit: 4096, code: 'flCheckForSeparator',
    on: 'space restrictor участвует в проверке separator (валидация связности AI-графа)',
    off: 'в проверке separator не участвует' },
];

function spawnStateFlagsHtml(value) {
  if (value == null || (Number(value) >>> 0) === 0xFFFFFFFF) {
    return 'Флаги состояния: <span class="muted">не определены</span>';
  }
  const flags = Number(value) >>> 0;
  let active = 0;
  const rows = SPAWN_STATE_FLAGS.map((flag) => {
    const on = (flags & flag.bit) !== 0;
    if (on) active += 1;
    return `<div class="flag-row ${on ? 'on' : 'off'}">`
      + `<span class="flag-mark">${on ? '✓' : '✗'}</span>`
      + `<code>${flag.code}</code>`
      + `<span>${on ? 'true' : 'false'} — ${esc(on ? flag.on : flag.off)}</span>`
      + '</div>';
  }).join('');
  return `<details class="flag-details"><summary>Флаги состояния: `
    + `${active} / ${SPAWN_STATE_FLAGS.length} активно</summary>`
    + `<div class="flag-list">${rows}</div></details>`;
}

function respawnIdleLabel(item) {
  const seconds = item.idle_seconds;
  if (seconds) {
    const days = seconds / 86400;
    return `${item.idle_spawn} (${fmt(days, 0)} дн.)`;
  }
  return item.idle_spawn || 'не задана';
}

function nearestMapLabel(screenXValue, screenYValue) {
  if (state.view !== 'map') return null;
  for (const label of state.mapLevelLabels) {
    if (screenXValue >= label.x && screenXValue <= label.x + label.w
      && screenYValue >= label.y && screenYValue <= label.y + label.h) {
      return state.levelById.get(label.levelId) || null;
    }
  }
  return null;
}

function showTooltip(event) {
  if (state.drag) return;
  const rect = canvas.getBoundingClientRect();
  const x = event.clientX - rect.left;
  const y = event.clientY - rect.top;
  const tooltip = $('tooltip');

  const mapLabel = nearestMapLabel(x, y);
  if (mapLabel) {
    const stats = state.levelStats.get(mapLabel.id) || {};
    tooltip.textContent = [
      'УРОВЕНЬ НА КАРТЕ МИРА',
      `Название: ${mapLabel.name}`,
      `Вершин гейм-графа: ${stats.vertices ?? '?'}`,
      `Рёбер: ${stats.edges ?? '?'}`,
      'Клик по подписи — открыть подробную карту уровня.',
    ].join('\n');
    tooltip.style.left = `${event.clientX}px`;
    tooltip.style.top = `${event.clientY}px`;
    tooltip.classList.add('visible');
    return;
  }

  const respawner = nearestRespawner(x, y, 11);
  if (respawner) {
    if (state.hoverSmart !== respawner.name) {
      state.hoverSmart = respawner.name;
      draw();
    }
    tooltip.textContent = [
      'РЕСПАВНЕР',
      `Имя: ${respawner.name}`,
      `Уровень: ${respawner.level_name}`,
    ].join('\n');
    tooltip.style.left = `${event.clientX}px`;
    tooltip.style.top = `${event.clientY}px`;
    tooltip.classList.add('visible');
    return;
  }

  const smart = nearestSmartTerrain(x, y, 11);
  if (smart) {
    if (state.hoverSmart !== smart.name) {
      state.hoverSmart = smart.name;
      draw();
    }
    tooltip.textContent = [
      'СМАРТ-ТЕРРЕЙН',
      `Имя: ${smart.name}`,
      `Тип: ${smartTerrainTypeLabel(smart.type)}`,
      `Уровень: ${smart.level_name}`,
    ].join('\n');
    tooltip.style.left = `${event.clientX}px`;
    tooltip.style.top = `${event.clientY}px`;
    tooltip.classList.add('visible');
    return;
  }

  const spawnObject = nearestSpawnObject(x, y, 9);
  if (spawnObject) {
    const key = spawnObjectKey(spawnObject);
    if (state.hoverSpawn !== key) {
      state.hoverSpawn = key;
      draw();
    }
    tooltip.textContent = [
      'СПАВН-ОБЪЕКТ',
      `Категория: ${spawnCategoryLabel(spawnObject.category)}`,
      `Секция: ${spawnObject.section}`,
      `Имя объекта: ${spawnObject.name}`,
    ].join('\n');
    tooltip.style.left = `${event.clientX}px`;
    tooltip.style.top = `${event.clientY}px`;
    tooltip.classList.add('visible');
    return;
  }
  if (state.hoverSpawn) {
    state.hoverSpawn = null;
    draw();
  }

  if (state.hoverSmart) {
    state.hoverSmart = null;
    draw();
  }

  if (state.view === 'world') {
    const level = nearestLevel(x, y, 22);
    if (level) {
      const stats = state.levelStats.get(level.id) || {};
      tooltip.textContent = [
        'УРОВЕНЬ (КАРТА УРОВНЕЙ)',
        `Название: ${level.name}`,
        `Вершин гейм-графа: ${stats.vertices ?? '?'}`,
        `Рёбер: ${stats.edges ?? '?'}`,
        'Клик — открыть подробную карту уровня.',
      ].join('\n');
      tooltip.style.left = `${event.clientX}px`;
      tooltip.style.top = `${event.clientY}px`;
      tooltip.classList.add('visible');
      return;
    }
  }

  const vertex = state.view === 'world' ? null : nearestVertex(x, y, 10);
  if (!vertex) {
    tooltip.classList.remove('visible');
    state.hover = null;
    return;
  }
  state.hover = vertex.id;
  const name = nameOf(vertex.id);
  const oneWayOut = vertex.edges.filter(
    ([target]) => !state.edgeSet.has(`${target},${vertex.id}`)).length;
  const matched = maskMatch(vertex, state.masks);
  const lines = [
    'ВЕРШИНА ГЕЙМ-ГРАФА',
    `ID: v${vertex.id}`,
    `Имя граф-поинта: ${name || `v${vertex.id}`}`,
    `Уровень: ${state.levelById.get(vertex.level)?.name || vertex.level}`,
    `Тип локаций: [${vertex.types.join(', ')}]`,
    `Координаты: x=${fmt(vertex.local[0])}, y=${fmt(vertex.local[1])}, z=${fmt(vertex.local[2])}`,
    `Исходящих рёбер: ${vertex.edges.length}`,
    `Односторонних исходящих: ${oneWayOut}`,
    `Маска: ${matched ? 'проходит' : 'не проходит'}`,
  ];
  tooltip.textContent = lines.join('\n');
  tooltip.style.left = `${event.clientX}px`;
  tooltip.style.top = `${event.clientY}px`;
  tooltip.classList.add('visible');
}

function hideTooltip() {
  $('tooltip').classList.remove('visible');
  if (state.hoverSmart) {
    state.hoverSmart = null;
    draw();
  }
  if (state.hoverSpawn) {
    state.hoverSpawn = null;
    draw();
  }
}

canvas.addEventListener('mousedown', (event) => {
  if (event.button !== 0) return;
  const isMap = state.view === 'map' && state.mapView;
  state.drag = {
    x: event.clientX,
    y: event.clientY,
    mode: isMap ? 'map' : 'world',
    cx: isMap ? state.mapView.cx : state.transform.cx,
    cz: isMap ? state.mapView.cy : state.transform.cz,
    moved: false,
  };
  canvas.classList.add('dragging');
});

window.addEventListener('mousemove', (event) => {
  if (!state.drag) {
    showTooltip(event);
    return;
  }
  const dx = event.clientX - state.drag.x;
  const dy = event.clientY - state.drag.y;
  if (Math.abs(dx) + Math.abs(dy) > 3) state.drag.moved = true;
  if (state.drag.mode === 'map' && state.mapView) {
    state.mapView.cx = state.drag.cx - dx / state.mapView.scale;
    state.mapView.cy = state.drag.cz - dy / state.mapView.scale;
  } else {
    state.transform.cx = state.drag.cx - dx / state.transform.scale;
    state.transform.cz = state.drag.cz + dy / state.transform.scale;
  }
  hideTooltip();
  draw();
});

window.addEventListener('mouseup', (event) => {
  if (!state.drag) return;
  const drag = state.drag;
  state.drag = null;
  canvas.classList.remove('dragging');
  if (drag.moved) return;
  const rect = canvas.getBoundingClientRect();
  const x = event.clientX - rect.left;
  const y = event.clientY - rect.top;
  if (state.view === 'world') {
    const level = nearestLevel(x, y, 22);
    if (level) {
      setLevel(level.id);
      setView('level');
    }
    return;
  }
  if (state.view === 'all') {
    const cells = state.allCells || allLayout();
    for (const level of state.levels) {
      const cell = cells.get(level.id);
      if (!cell) continue;
      if (x >= cell.x && x <= cell.x + cell.w
          && y >= cell.y && y <= cell.y + cell.header) {
        setLevel(level.id);
        setView('level');
        return;
      }
    }
  }
  if (state.view === 'map') {
    for (const label of state.mapLevelLabels) {
      if (x >= label.x && x <= label.x + label.w
          && y >= label.y && y <= label.y + label.h) {
        setLevel(label.levelId);
        setView('level');
        return;
      }
    }
  }
  if (!state.pickMode) {
    const respawner = nearestRespawner(x, y, 13);
    if (respawner) {
      state.selected = null;
      inspectRespawner(respawner);
      draw();
      return;
    }
    const smart = nearestSmartTerrain(x, y, 13);
    if (smart) {
      state.selected = null;
      inspectSmartTerrain(smart);
      draw();
      return;
    }
    const spawnObject = nearestSpawnObject(x, y, 10);
    if (spawnObject) {
      state.selected = null;
      inspectSpawnObject(spawnObject);
      draw();
      return;
    }
  }
  const vertex = nearestVertex(x, y, 16);
  if (!vertex) {
    if (state.pickMode) state.pickMode = null;
    selectVertex(null);
    return;
  }
  if (state.pickMode === 'start') {
    state.start = vertex.id;
    state.smartRoute = null;
    state.pickMode = null;
    $('start-label').textContent = `v${vertex.id}${nameOf(vertex.id) ? ` · ${nameOf(vertex.id)}` : ''}`;
  } else if (state.pickMode === 'target') {
    state.target = vertex.id;
    state.smartRoute = null;
    state.pickMode = null;
    $('target-label').textContent = `v${vertex.id}${nameOf(vertex.id) ? ` · ${nameOf(vertex.id)}` : ''}`;
  }
  selectVertex(vertex);
});

canvas.addEventListener('wheel', (event) => {
  event.preventDefault();
  const rect = canvas.getBoundingClientRect();
  const x = event.clientX - rect.left;
  const y = event.clientY - rect.top;
  const factor = event.deltaY < 0 ? 1.18 : 1 / 1.18;
  if (state.view === 'map' && state.mapView) {
    const before = mapInverse(x, y);
    state.mapView.scale = clamp(state.mapView.scale * factor, 0.05, 30);
    const after = mapInverse(x, y);
    state.mapView.cx += before.mx - after.mx;
    state.mapView.cy += before.my - after.my;
    hideTooltip();
    draw();
    return;
  }
  const before = world(x, y);
  state.transform.scale = clamp(state.transform.scale * factor, 0.02, 200);
  const after = world(x, y);
  state.transform.cx += before.x - after.x;
  state.transform.cz += before.z - after.z;
  hideTooltip();
  draw();
}, { passive: false });

canvas.addEventListener('mouseleave', hideTooltip);

/* ========================================================================== */
/*  UI wiring                                                                 */
/* ========================================================================== */

$('gamedata-apply').addEventListener('click', applyGamedata);
$('gamedata-input').addEventListener('keydown', (event) => {
  if (event.key === 'Enter') applyGamedata();
});
$('textures-input').addEventListener('keydown', (event) => {
  if (event.key === 'Enter') applyGamedata();
});
$('gamedata-browse').addEventListener('click', () => {
  browseFolder('gamedata-input', 'gamedata-status', 'Папка игры или gamedata');
});
$('textures-browse').addEventListener('click', () => {
  browseFolder('textures-input', 'textures-status', 'Папка текстур');
});
$('view-all').addEventListener('click', () => setView('all'));
$('view-map').addEventListener('click', () => setView('map'));
$('view-level').addEventListener('click', () => setView('level'));
$('view-world').addEventListener('click', () => setView('world'));
$('show-ai-layer').addEventListener('change', () => {
  if (!$('show-ai-layer').checked) {
    updateLayerBadges();
    if (state.view === 'ai') setView('level');
    return;
  }
  if (state.levelId == null) {
    toast('Сначала выберите уровень');
    $('show-ai-layer').checked = false;
    updateLayerBadges();
    return;
  }
  if (!state.ai || state.ai.levelId !== state.levelId) {
    loadAIMap().then(() => {
      if ($('show-ai-layer').checked) setView('ai');
      updateLayerBadges();
    });
    return;
  }
  setView('ai');
  updateLayerBadges();
});
$('fit').addEventListener('click', fit);
$('level-texture-select').addEventListener('change', () => {
  if (state.levelId == null) return;
  loadLevelTexture(state.levelId, $('level-texture-select').value);
});
for (const id of ['show-vertices', 'show-edges', 'show-restricted',
  'show-transitions', 'show-oneway', 'show-names',
  'ai-region', 'ai-nodes', 'ai-links', 'ai-oneway', 'ai-graph']) {
  $(id).addEventListener('change', () => {
    if (id === 'ai-region' && state.ai) {
      buildAIRaster(state.ai);
      draw();
      return;
    }
    if (id === 'ai-nodes' && $(id).checked) {
      if (state.view !== 'ai') setView('ai');
      if (!state.ai || state.ai.levelId !== state.levelId) {
        toast('Загружаю AI-сетку…');
        loadAIMap().then(() => {
          if (state.ai) {
            state.transform.scale = Math.max(22, state.transform.scale);
            draw();
            toast('Ноды AI: масштаб 22×');
          }
        });
        return;
      }
      if (state.transform.scale < 6) {
        state.transform.scale = 22;
        draw();
        toast('Ноды AI: масштаб 22×');
        return;
      }
    }
    draw();
  });
}

$('apply-mask').addEventListener('click', applyMaskInput);
$('mask-input').addEventListener('keydown', (event) => {
  if (event.key === 'Enter') applyMaskInput();
});

$('btn-start').addEventListener('click', () => {
  ensureGraphVisible();
  state.pickMode = 'start';
  toast('Кликните стартовую вершину');
});
$('btn-target').addEventListener('click', () => {
  ensureGraphVisible();
  state.pickMode = 'target';
  toast('Кликните целевую вершину');
});
$('btn-goto').addEventListener('click', () => {
  const id = Number($('vertex-input').value.trim());
  if (!Number.isInteger(id) || !state.vertices[id]) {
    toast('Нет такой вершины');
    return;
  }
  ensureGraphVisible();
  const vertex = state.vertices[id];
  if (vertex.level !== state.levelId) setLevel(vertex.level);
  if (state.view === 'world') setView('level');
  state.selected = id;
  updateInspector(vertex);
  state.transform.cx = vertex.local[0];
  state.transform.cz = vertex.local[2];
  state.transform.scale = Math.max(10, state.transform.scale);
  draw();
});
$('btn-set-start-id').addEventListener('click', () => {
  const id = Number($('vertex-input').value.trim());
  if (!Number.isInteger(id) || !state.vertices[id]) {
    toast('Нет такой вершины');
    return;
  }
  state.start = id;
  state.smartRoute = null;
  $('start-label').textContent = `v${id}${nameOf(id) ? ` · ${nameOf(id)}` : ''}`;
  toast(`Старт: v${id}`);
});
$('btn-set-target-id').addEventListener('click', () => {
  const id = Number($('vertex-input').value.trim());
  if (!Number.isInteger(id) || !state.vertices[id]) {
    toast('Нет такой вершины');
    return;
  }
  state.target = id;
  state.smartRoute = null;
  $('target-label').textContent = `v${id}${nameOf(id) ? ` · ${nameOf(id)}` : ''}`;
  toast(`Цель: v${id}`);
});
$('btn-run').addEventListener('click', runPath);
$('btn-reach').addEventListener('click', runReachability);
$('btn-clear').addEventListener('click', clearSimulation);
$('st-start').addEventListener('change', updateSmartLabels);
$('st-target').addEventListener('change', updateSmartLabels);
$('st-route').addEventListener('click', buildSmartRoute);
$('st-clear').addEventListener('click', clearSmartRoute);
$('engine-mode').addEventListener('change', () => {
  state.engineMode = $('engine-mode').checked;
  toast(state.engineMode
    ? 'engine-режим: маска старта может отключить фильтрацию'
    : 'строгая проверка масок');
});
$('btn-animate').addEventListener('click', startAnimation);
$('anim-speed').addEventListener('input', () => {
  $('anim-speed-value').textContent = $('anim-speed').value;
});
$('ai-load').addEventListener('click', async () => {
  await loadAIMap();
  if ($('show-ai-layer').checked) setView('ai');
});
$('spawn-select').addEventListener('change', async () => {
  const name = $('spawn-select').value;
  if (!name) return;
  try {
    await selectSpawn(name);
  } catch (error) {
    toast(`Спавн не выбран: ${error.message}`);
  }
});
$('spawn-refresh').addEventListener('click', async () => {
  try {
    await loadSpawnList();
    await loadSmartTerrains();
    await loadSimulation();
    await loadSpawnObjects();
    draw();
  } catch (error) {
    toast(`Спавны не обновлены: ${error.message}`);
  }
});

for (const id of ['show-level-bg', 'show-global-map', 'show-map-minimaps',
  'show-underground', 'show-game-graph', 'show-level-labels', 'show-smart-labels',
  'show-respawn-labels', 'show-spawn-labels', 'show-smart-terrains', 'show-sim-links', 'show-respawners',
  'show-spawn-objects', 'show-vertices', 'show-edges', 'show-restricted',
  'show-transitions', 'show-oneway', 'show-names',
  'ai-region', 'ai-nodes', 'ai-links', 'ai-oneway', 'ai-graph',
  'bg-opacity', 'edge-width',
  'vertex-size', 'path-width', 'label-size', 'ai-node-size', 'smart-size',
  'respawn-size', 'spawn-size']) {
  const element = $(id);
  if (!element) continue;
  element.addEventListener('input', () => {
    readStyleControls();
    saveStyle();
    if (id === 'show-map-minimaps' && element.checked) loadAllLevelTextures();
    if (id === 'show-underground' && state.view === 'map') {
      state.mapView = null;
      fitMap();
      return;
    }
    draw();
  });
  element.addEventListener('change', () => {
    readStyleControls();
    saveStyle();
    if (id === 'show-map-minimaps' && element.checked) loadAllLevelTextures();
    if (id === 'show-underground' && state.view === 'map') {
      state.mapView = null;
      fitMap();
      return;
    }
    draw();
  });
}
$('reset-style').addEventListener('click', resetStyle);
loadStyle();

const TOOLTIPS = {
  'view-all': 'Сетка всех уровней: внутри ячейки — гейм-граф уровня, между уровнями — переходы стрелками',
  'view-map': 'Общая карта: уровни, переходы, ST, респавнеры и спавн-объекты',
  'view-level': 'Подробный просмотр одного уровня: граф, spawn-объекты, миникарта и AI-сетка',
  'view-world': 'Топология: только уровни и направленные связи между ними',
  'level-select': 'Выбор уровня для подробного просмотра',
  fit: 'Вписать текущий вид в экран',
  'show-vertices': 'Показывать вершины гейм-графа',
  'show-edges': 'Показывать рёбра гейм-графа',
  'show-restricted': 'Показывать вершины с Limited/Forbidden access (location_1 != 0)',
  'show-transitions': 'Показывать переходные вершины и вершины с межлевельными связями',
  'show-oneway': 'Подсвечивать односторонние рёбра оранжевым',
  'show-names': 'Показывать имена граф-поинтов и подписи переходов',
  'show-game-graph': 'Показывать гейм-граф в режимах общей карты и подробного просмотра',
  'show-level-labels': 'Показывать подписи уровней на общей карте',
  'show-smart-labels': 'Показывать названия смарт-террейнов; тип определяется цветом',
  'show-respawn-labels': 'Показывать названия респавнеров',
  'show-spawn-labels': 'Показывать названия спавн-объектов',
  'show-ai-layer': 'Показывать AI-сетку выбранного уровня',
  'ai-status': 'Состояние AI-сетки выбранного уровня',
  'preset-select': 'Пресеты terrain-масок из config/creatures/*.ltx',
  'mask-input': 'Маски через ; . 255 = wildcard, 0 = конкретное значение',
  'apply-mask': 'Применить маску: неподходящие вершины тускнеют',
  'btn-start': 'Выбрать стартовую вершину кликом по карте',
  'btn-target': 'Выбрать целевую вершину кликом по карте',
  'vertex-input': 'ID вершины для перехода/назначения старта или цели',
  'btn-goto': 'Перейти к вершине по ID и приблизить',
  'btn-set-start-id': 'Сделать вершину из поля ID стартом',
  'btn-set-target-id': 'Сделать вершину из поля ID целью',
  'btn-run': 'Построить путь по гейм-графу с текущей маской',
  'btn-reach': 'Показать всё, что достижимо из старта с текущей маской',
  'btn-clear': 'Сбросить путь, достижимость и разбор ошибки',
  'st-start': 'Стартовый смарт-террейн для модели перехода NPC',
  'st-target': 'Целевой смарт-террейн для модели перехода NPC',
  'st-route': 'Построить путь от ближайшего граф-поинта стартового ST к ближайшему граф-поинту цели',
  'st-clear': 'Сбросить выбранный маршрут смарт-террейнов',
  'engine-mode': 'Если старт не проходит по маске, движок отключает фильтрацию (m_start_is_accessible). Выкл. = строгая проверка',
  'btn-animate': 'Анимировать маркер по найденному пути',
  'anim-speed': 'Скорость анимации в м/с (20…3000)',
  'ai-load': 'Загрузить level.ai + level.gct для выбранного уровня',
  'ai-region': 'Регион = ближайший graph point из level.gct; один цвет — один graph point',
  'ai-nodes': 'Показать ноды AI-сетки стрелками как в SDK; при малом масштабе приближает',
  'ai-links': 'Показывать все локальные связи AI-нод; на мелком масштабе прореживаются',
  'ai-oneway': 'Показывать только односторонние связи красным; работают независимо от «всех линков»',
  'ai-graph': 'Показывать гейм-граф поверх AI-сетки',
  'show-level-bg': 'Показывать миникарту уровня под графом (можно отключить для лучшей видимости графа)',
  'show-global-map': 'Показывать глобальную карту мира под графами на вкладке «Общая карта»',
  'show-map-minimaps': 'Показывать подробные текстуры карт локаций поверх глобальной карты',
  'show-underground': 'Показывать подземные/indoor-уровни отдельной колонкой',
  'show-smart-terrains': 'Показывать точки смарт-террейнов на карте и в просмотре уровня',
  'show-respawners': 'Показывать точки респавнеров на карте и в просмотре уровня',
  'bg-opacity': 'Прозрачность миникарты уровня',
  'edge-width': 'Толщина линий рёбер графа и AI-линков',
  'vertex-size': 'Масштаб точек вершин графа',
  'path-width': 'Толщина линии найденного пути',
  'label-size': 'Размер шрифта всех подписей',
  'ai-node-size': 'Размер стрелок-нод AI-сетки',
  'smart-size': 'Размер маркеров смарт-террейнов',
  'respawn-size': 'Размер маркеров респавнеров',
  'show-spawn-objects': 'Показывать объекты из выбранного глобального спавна',
  'spawn-size': 'Размер маркеров спавн-объектов',
  'spawn-select': 'Выбор файла глобального спавна из gamedata/spawns',
  'spawn-refresh': 'Перечитать список файлов спавна',
  'gamedata-input': 'Путь к папке игры с fsgame.ltx, к gamedata или папке с gamedata',
  'gamedata-browse': 'Выбрать папку игры или gamedata в проводнике',
  'gamedata-apply': 'Проверить путь, перечитать game.graph, конфиги и текстуры, сохранить settings.json',
  'textures-input': 'Дополнительная папка текстур (DDS), если их нет внутри gamedata',
  'textures-browse': 'Выбрать папку текстур в проводнике',
  'reset-style': 'Сбросить размеры и фон к значениям по умолчанию',
};

for (const [id, text] of Object.entries(TOOLTIPS)) {
  const element = $(id);
  if (element) element.title = text;
}

window.addEventListener('resize', resizeCanvas);
resizeCanvas();
boot();

