/**
 * Smart Home Theater — 共享 JavaScript 模块
 * API 客户端 / 工具函数 / 收藏夹管理
 */

const API = {
  /**
   * 获取电影列表（支持过滤、排序、分页）
   * @param {Object} params - { genre, country, year_min, year_max, rating_min, rating_max, sort_by, order, page, per_page }
   */
  async fetchMovies(params = {}) {
    const qs = new URLSearchParams(params).toString();
    const resp = await fetch(`/api/movies${qs ? '?' + qs : ''}`);
    if (!resp.ok) throw new Error(`API error: ${resp.status}`);
    return resp.json();
  },

  /** 获取单部电影详情 */
  async fetchMovie(id) {
    const resp = await fetch(`/api/movies/${id}`);
    if (!resp.ok) throw new Error(`Movie not found: ${id}`);
    return resp.json();
  },

  /** 随机推荐 */
  async randomMovie(params = {}) {
    const qs = new URLSearchParams(params).toString();
    const resp = await fetch(`/api/movies/random${qs ? '?' + qs : ''}`);
    if (!resp.ok) throw new Error(`Random failed: ${resp.status}`);
    return resp.json();
  },

  /** 批量随机推荐（去重，单次请求） */
  async randomMovies(params = {}) {
    const qs = new URLSearchParams(params).toString();
    const resp = await fetch(`/api/movies/random/batch${qs ? '?' + qs : ''}`);
    if (!resp.ok) throw new Error(`Batch random failed: ${resp.status}`);
    return resp.json();
  },

  /** 全文搜索 */
  async search(query) {
    const resp = await fetch(`/api/search?q=${encodeURIComponent(query)}`);
    if (!resp.ok) throw new Error(`Search failed: ${resp.status}`);
    return resp.json();
  },

  // ---- 收藏夹 ----

  async getWatchlist() {
    const resp = await fetch('/api/watchlist');
    if (!resp.ok) throw new Error(`Watchlist error: ${resp.status}`);
    return resp.json();
  },

  async addToWatchlist(movie) {
    const resp = await fetch('/api/watchlist', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        movie_title: movie.片名 || movie.title,
        movie_url: movie.详情URL || movie.url || '',
      }),
    });
    if (!resp.ok) throw new Error(`Add failed: ${resp.status}`);
    return resp.json();
  },

  async removeFromWatchlist(id) {
    const resp = await fetch(`/api/watchlist/${id}`, { method: 'DELETE' });
    if (!resp.ok) throw new Error(`Remove failed: ${resp.status}`);
    return resp.json();
  },

  // ---- AI ----

  async getAIRecommendation(prefs = {}) {
    const resp = await fetch('/api/recommend', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(prefs),
    });
    if (!resp.ok) throw new Error(`AI recommend failed: ${resp.status}`);
    return resp;
  },

  async smartRecommend(query, topK = 5) {
    const resp = await fetch('/api/smart-recommend', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query, top_k: topK }),
    });
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}));
      const error = new Error(err.error || `Smart recommend failed: ${resp.status}`);
      error.status = resp.status;
      error.data = err;
      throw error;
    }
    return resp;
  },

  /** 预览 TMDB 搜索结果（不入库） */
  async searchOnlinePreview(title, year = '') {
    const body = { title, year };
    const headers = { 'Content-Type': 'application/json' };
    const token = AIAssistant.getAdminToken();
    if (token) headers['X-Admin-Token'] = token;
    const tmdbKey = AIAssistant.getTmdbKey();
    const proxy = AIAssistant.getHttpProxy();
    if (tmdbKey) body.tmdb_api_key = tmdbKey;
    if (proxy) body.http_proxy = proxy;
    const resp = await fetch('/api/admin/search-preview', {
      method: 'POST',
      headers,
      body: JSON.stringify(body),
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.error || `Search preview failed: ${resp.status}`);
    return data;
  },

  /** 搜索 TMDB 并加入本地片库 */
  async searchAndAdd(title, year = '', tmdbId = null) {
    const body = { title, year };
    if (tmdbId) body.tmdb_id = tmdbId;
    const headers = { 'Content-Type': 'application/json' };
    const token = AIAssistant.getAdminToken();
    if (token) headers['X-Admin-Token'] = token;
    const tmdbKey = AIAssistant.getTmdbKey();
    const proxy = AIAssistant.getHttpProxy();
    if (tmdbKey) body.tmdb_api_key = tmdbKey;
    if (proxy) body.http_proxy = proxy;
    const resp = await fetch('/api/admin/search-and-add', {
      method: 'POST',
      headers,
      body: JSON.stringify(body),
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      const err = new Error(data.error || `Search and add failed: ${resp.status}`);
      err.status = resp.status;
      err.data = data;
      throw err;
    }
    return data;
  },

  // ---- 用户画像 ----

  async getUserProfile() {
    const resp = await fetch('/api/user-profile');
    if (!resp.ok) throw new Error(`Profile load failed: ${resp.status}`);
    return resp.json();
  },

  async updateUserProfile(profile) {
    const resp = await fetch('/api/user-profile', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(profile),
    });
    if (!resp.ok) throw new Error(`Profile update failed: ${resp.status}`);
    return resp.json();
  },

  // ---- 统计 ----
  async getSummary() {
    return cachedFetch('/api/summary', { ttlMs: 5 * 60 * 1000 });
  },

  /** 加载分析数据集 */
  async getDataset(name) {
    return cachedFetch(`/api/${name}`, { ttlMs: 5 * 60 * 1000, emptyOnError: true });
  },

  /** 清除后端与前端缓存 */
  async clearCache(scope = 'all') {
    const resp = await fetch('/api/cache/clear', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ scope }),
    });
    clearApiCache();
    if (!resp.ok) throw new Error(`Clear cache failed: ${resp.status}`);
    return resp.json();
  },
};

// ============================================================
// 前端请求缓存（localStorage）
// ============================================================
function cachedFetch(url, options = {}) {
  const { ttlMs = 5 * 60 * 1000, emptyOnError = false } = options;
  const key = `api_cache:${url}`;
  try {
    const raw = localStorage.getItem(key);
    if (raw) {
      const { ts, data } = JSON.parse(raw);
      if (Date.now() - ts < ttlMs) return Promise.resolve(data);
    }
  } catch (e) {
    // 忽略 localStorage 异常，降级为直接请求
  }

  return fetch(url)
    .then(async (resp) => {
      if (!resp.ok) throw new Error(`API error: ${resp.status}`);
      const data = await resp.json();
      try {
        localStorage.setItem(key, JSON.stringify({ ts: Date.now(), data }));
      } catch (e) {
        // 存储失败（如空间满）不影响本次返回
      }
      return data;
    })
    .catch((err) => {
      if (emptyOnError) return [];
      throw err;
    });
}

function clearApiCache(prefix = 'api_cache:') {
  try {
    for (let i = localStorage.length - 1; i >= 0; i--) {
      const key = localStorage.key(i);
      if (key && key.startsWith(prefix)) localStorage.removeItem(key);
    }
  } catch (e) {
    console.error('clearApiCache failed', e);
  }
}

// ============================================================
// 工具函数
// ============================================================

const Util = {
  /** HTML 转义 */
  escape(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  },

  /** JS 字符串转义（用于拼入 onclick 等属性） */
  escapeJs(text) {
    if (!text) return '';
    return String(text)
      .replace(/\\/g, '\\\\')
      .replace(/'/g, "\\'")
      .replace(/"/g, '\\"')
      .replace(/\n/g, '\\n')
      .replace(/\r/g, '\\r');
  },

  /**
   * 将 kebab-case / snake_case 图标名转为 Lucide 的 PascalCase 键名。
   */
  _pascalIconName(name) {
    return String(name)
      .replace(/[-_]+(.)?/g, (_, c) => (c ? c.toUpperCase() : ''))
      .replace(/^[a-z]/, c => c.toUpperCase());
  },

  /**
   * 渲染 Lucide 图标为内联 SVG；库未加载时返回空字符串，避免页面报错。
   * @param {string} name - 图标名（支持 kebab-case，如 refresh-cw）
   * @param {number} size - 宽高像素
   * @param {Object} extra - 额外 SVG 属性（如 class、stroke-width）
   */
  icon(name, size = 16, extra = {}) {
    if (!window.lucide || !lucide.icons || !lucide.createElement) return '';
    const key = this._pascalIconName(name);
    const icon = lucide.icons[key];
    if (!icon) return '';
    try {
      const svg = lucide.createElement(icon);
      svg.setAttribute('width', String(size));
      svg.setAttribute('height', String(size));
      svg.setAttribute('stroke-width', '1.5');
      Object.entries(extra).forEach(([k, v]) => svg.setAttribute(k, String(v)));
      return svg.outerHTML;
    } catch (e) {
      console.warn('lucide icon render failed', name, e);
      return '';
    }
  },

  /** 海报图片加载失败时显示占位符 */
  onPosterError(img) {
    img.style.display = 'none';
    const placeholder = img.parentElement.querySelector('.poster-icon, .tv-poster-placeholder');
    if (placeholder) placeholder.style.display = 'flex';
  },

  /** 海报加载失败时：先尝试豆瓣直链，再显示占位符 */
  handlePosterError(img) {
    if (img.dataset.direct && !img.src.includes(img.dataset.direct)) {
      img.src = img.dataset.direct;
      img.referrerPolicy = 'no-referrer';
    } else {
      this.onPosterError(img);
    }
  },

  /** 返回不同尺寸的豆瓣海报 URL */
  posterUrl(url, size = 'm') {
    if (!url) return '';
    // 豆瓣海报尺寸: s_ratio_poster(小) / m/public(中) / l/public(大)
    if (size === 's') return url.replace('/s_ratio_poster/public/', '/s/public/');
    if (size === 'm') return url.replace('/s_ratio_poster/public/', '/m/public/');
    if (size === 'l') return url.replace('/s_ratio_poster/public/', '/l/public/');
    return url;
  },

  /** 截断文本 */
  truncate(text, maxLen = 80) {
    if (!text || text.length <= maxLen) return text || '';
    return text.slice(0, maxLen) + '…';
  },

  /** 格式化数字 */
  formatNumber(n) {
    if (!n) return '0';
    if (n >= 1000000) return (n / 1000000).toFixed(1) + 'M';
    if (n >= 10000) return (n / 10000).toFixed(1) + '万';
    return Number(n).toLocaleString();
  },

  /** 生成唯一 ID */
  uid() {
    return Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
  },

  /** 防抖 */
  debounce(fn, delay = 300) {
    let timer;
    return (...args) => {
      clearTimeout(timer);
      timer = setTimeout(() => fn(...args), delay);
    };
  },

  /** 从 URL 读取查询参数 */
  getQueryParam(key) {
    const params = new URLSearchParams(window.location.search);
    return params.get(key);
  },

  /** 星级显示 */
  renderStars(rating) {
    const r = parseFloat(rating) || 0;
    const full = Math.floor(r / 2);
    const half = (r / 2 - full) >= 0.5 ? 1 : 0;
    const empty = 5 - full - half;
    return '★'.repeat(full) + (half ? '⯪' : '') + '☆'.repeat(empty);
  },
};

// ============================================================
// Markdown 渲染配置
// ============================================================
if (window.marked && typeof marked.parse === 'function') {
  try {
    marked.setOptions({
      breaks: true,
      gfm: true,
      headerIds: false,
      mangle: false,
    });
    // 禁止原始 HTML，避免潜在 XSS
    const safeRenderer = new marked.Renderer();
    safeRenderer.html = (text) => Util.escape(text || '');
    marked.use({ renderer: safeRenderer });
  } catch (e) {
    console.warn('marked configuration failed', e);
  }
}

// ============================================================
// 收藏夹 Store (内存缓存 + 后端同步)
// ============================================================

const WatchlistStore = {
  _items: [],
  _urlSet: new Set(),
  _loaded: false,

  async _ensureLoaded() {
    if (this._loaded) return;
    try {
      const data = await API.getWatchlist();
      this._items = data.watchlist || data || [];
      this._urlSet = new Set(this._items.map(item => item.movie_url).filter(Boolean));
      this._loaded = true;
    } catch (e) {
      console.warn('Watchlist load failed:', e);
      this._items = [];
      this._urlSet = new Set();
    }
  },

  /** 检查电影是否在收藏夹 */
  async isSaved(movieUrl) {
    await this._ensureLoaded();
    return this._urlSet.has(movieUrl);
  },

  /** 添加（幂等：已存在则跳过 API 调用） */
  async add(movie) {
    const url = movie.详情URL || movie.url || '';
    // 本地去重检测，避免重复 API 调用
    await this._ensureLoaded();
    if (this._urlSet.has(url)) return true;
    try {
      const result = await API.addToWatchlist(movie);
      this._urlSet.add(url);
      // 后端返回已有记录时（INSERT OR IGNORE 冲突），result 无 id 字段
      // 此时不重复压入 _items，从服务端重拉以保持一致性
      if (result && result.id != null) {
        this._items.unshift(result);
      } else {
        // 刷新列表以确保 _items 与服务端一致
        this._loaded = false;
      }
      return true;
    } catch (e) {
      console.error('Add to watchlist failed:', e);
      return false;
    }
  },

  /** 移除（通过 movie_url） */
  async removeByUrl(movieUrl) {
    await this._ensureLoaded();
    const item = this._items.find(i => i.movie_url === movieUrl);
    if (item) {
      try {
        await API.removeFromWatchlist(item.id);
        this._items = this._items.filter(i => i.id !== item.id);
        this._urlSet.delete(movieUrl);
        return true;
      } catch (e) {
        console.error('Remove failed:', e);
      }
    }
    return false;
  },

  /** 获取收藏列表 */
  async getAll() {
    await this._ensureLoaded();
    return [...this._items];
  },

  /** 获取收藏数量 */
  async count() {
    await this._ensureLoaded();
    return this._items.length;
  },
};

// ============================================================
// 全局搜索
// ============================================================
function globalSearch(form) {
  const q = form.querySelector('input[name="q"]').value.trim();
  if (q) {
    window.location.href = `/browse?q=${encodeURIComponent(q)}`;
  }
  return false;
}

// ============================================================
// 导出（全局变量）
// ============================================================
window.API = API;
window.Util = Util;
window.WatchlistStore = WatchlistStore;
window.globalSearch = globalSearch;

// ============================================================
// Shared header behavior
// ============================================================
(function initHeader() {
  const header = document.getElementById('site-header');
  if (!header) return;

  // Add scrolled class on scroll
  let ticking = false;
  function onScroll() {
    if (!ticking) {
      window.requestAnimationFrame(() => {
        header.classList.toggle('scrolled', window.scrollY > 10);
        ticking = false;
      });
      ticking = true;
    }
  }
  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();

  // Close dropdown menus when clicking outside
  const moreBtn = document.getElementById('site-more-btn');
  const moreMenu = document.getElementById('site-more-menu');
  const settingsBtn = document.getElementById('header-settings-btn');
  const settingsMenu = document.getElementById('site-settings-menu');
  document.addEventListener('click', (e) => {
    if (moreBtn && moreMenu && !moreBtn.contains(e.target) && !moreMenu.contains(e.target)) {
      moreMenu.classList.remove('open');
      moreBtn.classList.remove('active');
    }
    if (settingsBtn && settingsMenu && !settingsBtn.contains(e.target) && !settingsMenu.contains(e.target)) {
      settingsMenu.classList.remove('open');
      settingsBtn.classList.remove('active');
    }
  });

  // Header clock
  const clockEl = document.getElementById('header-clock');
  if (clockEl) {
    function updateClock() {
      const now = new Date();
      clockEl.textContent = now.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' });
    }
    updateClock();
    setInterval(updateClock, 30000);
  }

  // Load family mode state for header settings toggle
  const familyToggle = document.getElementById('header-family-mode');
  if (familyToggle) {
    fetch('/api/preferences')
      .then(r => r.json())
      .then(prefs => {
        familyToggle.checked = prefs.family_mode === 'true';
      })
      .catch(() => {});
  }

  // Update watchlist badge with visibility toggle
  window.updateNavBadge = async function() {
    try {
      const count = await WatchlistStore.count();
      const badge = document.getElementById('nav-wl-count');
      if (!badge) return;
      badge.textContent = count;
      badge.style.display = count > 0 ? 'inline-flex' : 'none';
      badge.setAttribute('data-count', count);
    } catch (e) { /* ignore */ }
  };
  updateNavBadge();
})();

function toggleMoreMenu() {
  const menu = document.getElementById('site-more-menu');
  const btn = document.getElementById('site-more-btn');
  if (!menu || !btn) return;
  menu.classList.toggle('open');
  btn.classList.toggle('active');
}
window.toggleMoreMenu = toggleMoreMenu;

function toggleSettingsMenu() {
  const menu = document.getElementById('site-settings-menu');
  const btn = document.getElementById('header-settings-btn');
  if (!menu || !btn) return;
  menu.classList.toggle('open');
  btn.classList.toggle('active');
}
window.toggleSettingsMenu = toggleSettingsMenu;

async function toggleFamilyModeGlobal(checkbox) {
  const enabled = checkbox.checked;
  try {
    const resp = await fetch('/api/preferences', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ family_mode: enabled ? 'true' : 'false' }),
    });
    if (!resp.ok) throw new Error('更新失败');
    // Sync other family-mode toggles on the same page
    document.querySelectorAll('#family-mode-toggle').forEach(el => {
      el.checked = enabled;
    });
  } catch (e) {
    checkbox.checked = !enabled;
    alert('家庭模式更新失败：' + e.message);
  }
}
window.toggleFamilyModeGlobal = toggleFamilyModeGlobal;

// ============================================================
// Global AI Assistant — 悬浮球 + 底部/右侧面板
// ============================================================
const AIAssistant = {
  _busy: false,
  _open: false,
  _movieTitles: [],
  _position: 'right',
  _historyKey: 'ezclass_ai_history',
  _positionKey: 'ezclass_ai_position',
  _openKey: 'ezclass_ai_open',
  _prefsKey: 'ezclass_ai_prefs',

  // ---- 生命周期 ----

  async init() {
    await this._loadMovieTitles();
    this._loadPosition();
    await this._restoreHistory();
    this._bindEvents();
    this.loadProviders();
    this._updateStatus(true);

    // 渲染静态 Lucide 图标
    if (window.lucide && lucide.createIcons) {
      try {
        lucide.createIcons({ attrs: { 'stroke-width': 1.5 } });
      } catch (e) { console.warn('lucide.createIcons failed', e); }
    }

    // 如果上次是打开状态，则恢复（但移动端避免自动展开）
    if (window.innerWidth > 768 && localStorage.getItem(this._openKey) === 'true') {
      this.open();
    }
  },

  _bindEvents() {
    const input = document.getElementById('ai-input');
    if (input) {
      input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') this.sendFromInput();
      });
    }

    // 点击面板外部关闭（仅桌面端）
    document.addEventListener('click', (e) => {
      const panel = document.getElementById('ai-panel');
      const fab = document.getElementById('ai-fab');
      if (!panel || !fab) return;
      if (this._open && window.innerWidth > 768 &&
          !panel.contains(e.target) && !fab.contains(e.target)) {
        this.close();
      }
    });
  },

  // ---- 聊天记录：本地缓存 + 云端同步 ----

  async _saveHistory() {
    try {
      const container = document.getElementById('ai-messages');
      if (!container) return;
      const messages = Array.from(container.children).map(el => ({
        className: el.className.replace('ai-message', '').trim(),
        html: el.innerHTML,
      })).slice(-100); // 最多保存 100 条
      const payload = JSON.stringify(messages);
      localStorage.setItem(this._historyKey, payload);
      // 云端同步（失败静默回退）
      this._syncToCloud(messages);
    } catch (e) { console.warn('AI history save failed', e); }
  },

  async _syncToCloud(messages) {
    try {
      const resp = await fetch('/api/ai/chat-history', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ messages }),
      });
      this._setSyncStatus(resp.ok ? '已同步' : '同步失败');
    } catch (e) {
      this._setSyncStatus('离线');
    }
  },

  async _loadHistoryFromCloud() {
    try {
      const resp = await fetch('/api/ai/chat-history');
      if (!resp.ok) return null;
      const data = await resp.json();
      if (Array.isArray(data.messages)) return data.messages;
    } catch (e) { console.warn('AI history cloud load failed', e); }
    return null;
  },

  async _restoreHistory() {
    try {
      const container = document.getElementById('ai-messages');
      if (!container) return;
      let messages = await this._loadHistoryFromCloud();
      let source = 'cloud';
      if (!messages) {
        try {
          const raw = localStorage.getItem(this._historyKey);
          if (raw) {
            messages = JSON.parse(raw);
            source = 'local';
          }
        } catch (e) { console.warn('AI history local load failed', e); }
      }
      if (!messages || !messages.length) {
        this._renderEmpty();
        this._setSyncStatus(source === 'cloud' ? '已同步' : '');
        return;
      }
      container.innerHTML = '';
      messages.forEach(m => {
        const el = document.createElement('div');
        el.className = 'ai-message ' + m.className;
        el.innerHTML = m.html;
        container.appendChild(el);
      });
      container.scrollTop = container.scrollHeight;
      this._setSyncStatus(source === 'cloud' ? '已同步' : '本地');
    } catch (e) {
      console.warn('AI history restore failed', e);
      this._renderEmpty();
    }
  },

  _renderEmpty() {
    const container = document.getElementById('ai-messages');
    if (!container) return;
    container.innerHTML = `
      <div class="ai-empty">
        <p>✦ 我是你的 AI 选片助手</p>
        <p>可以问我“适合雨天看的治愈电影”，或点击上方快捷标签</p>
      </div>
    `;
  },

  _loadPosition() {
    try {
      const saved = localStorage.getItem(this._positionKey);
      if (saved === 'bottom' || saved === 'right') this._position = saved;
    } catch (e) {}
    this._applyPosition();
  },

  _applyPosition() {
    const panel = document.getElementById('ai-panel');
    if (panel) panel.setAttribute('data-position', this._position);
  },

  togglePosition(e) {
    if (e) e.stopPropagation();
    this._position = this._position === 'right' ? 'bottom' : 'right';
    this._applyPosition();
    try { localStorage.setItem(this._positionKey, this._position); } catch (e) {}
  },

  getLocalPrefs() {
    try {
      return JSON.parse(localStorage.getItem(this._prefsKey) || '{}');
    } catch (e) { return {}; }
  },

  setLocalPrefs(prefs) {
    try {
      const current = this.getLocalPrefs();
      localStorage.setItem(this._prefsKey, JSON.stringify({ ...current, ...prefs }));
    } catch (e) {}
  },

  // ---- AI 服务商设置 ----

  _providerKey: 'ezclass_ai_provider',
  _providers: [],

  async loadProviders() {
    try {
      const resp = await fetch('/api/ai/providers');
      if (!resp.ok) return;
      const data = await resp.json();
      this._providers = (data.providers || []).filter(p => p.enabled);
      this.renderProviderSelect(data.default_provider);
      this._loadAdminToken();
      this._loadTmdbKey();
      this._loadHttpProxy();
    } catch (e) { console.warn('load providers failed', e); }
  },

  _loadAdminToken() {
    try {
      const input = document.getElementById('ai-admin-token');
      const saved = localStorage.getItem(this._adminTokenKey) || '';
      if (input && saved) input.value = saved;
    } catch (e) {}
  },

  _loadTmdbKey() {
    try {
      const input = document.getElementById('ai-tmdb-key');
      const saved = localStorage.getItem(this._tmdbKeyKey) || '';
      if (input && saved) input.value = saved;
    } catch (e) {}
  },

  _loadHttpProxy() {
    try {
      const input = document.getElementById('ai-http-proxy');
      const saved = localStorage.getItem(this._httpProxyKey) || '';
      if (input && saved) input.value = saved;
    } catch (e) {}
  },

  renderProviderSelect(defaultId) {
    const sel = document.getElementById('ai-provider-select');
    if (!sel) return;
    const saved = this.getProviderSetting();
    const currentId = saved.id || defaultId || '';
    sel.innerHTML = this._providers.map(p =>
      `<option value="${Util.escape(p.id)}" ${p.id === currentId ? 'selected' : ''}>${Util.escape(p.name)}</option>`
    ).join('');
    this._applyProviderFields(currentId);
  },

  async onProviderChange(sel) {
    this._applyProviderFields(sel.value);
    await this.loadModels();
  },

  _applyProviderFields(providerId) {
    const p = this._providers.find(x => x.id === providerId) || {};
    const keyRow = document.getElementById('ai-settings-api-key');
    const urlRow = document.getElementById('ai-settings-base-url');
    const modelRow = document.getElementById('ai-settings-model');
    const keyInput = document.getElementById('ai-api-key');
    const urlInput = document.getElementById('ai-base-url');
    const modelSelect = document.getElementById('ai-model');
    const modelCustom = document.getElementById('ai-model-custom');
    const isCustom = p.id === 'openai_compatible';
    if (keyRow) keyRow.style.display = p.requires_api_key ? '' : 'none';
    if (urlRow) urlRow.style.display = isCustom || p.base_url ? '' : 'none';
    if (urlInput) urlInput.readOnly = !isCustom;
    if (modelRow) modelRow.style.display = isCustom || p.model ? '' : 'none';
    const saved = this.getProviderSetting();
    if (urlInput) urlInput.value = isCustom
      ? (saved.id === p.id ? saved.base_url : '') || p.base_url || ''
      : (p.base_url || '');
    if (keyInput && saved.id === p.id) keyInput.value = saved.api_key || '';
    // 模型下拉框由 loadModels 填充，这里只处理自定义输入框显隐
    if (modelSelect && modelCustom && saved.id === p.id && saved.model) {
      if (saved.model && modelSelect.value !== saved.model) {
        modelCustom.value = saved.model;
        modelSelect.value = '__custom__';
      }
    }
    if (modelSelect) this.onModelChange(modelSelect);
  },

  async toggleSettings(e) {
    if (e) e.stopPropagation();
    const panel = document.getElementById('ai-settings');
    if (!panel) return;
    const wasOpen = panel.classList.contains('open');
    panel.classList.toggle('open');
    if (!wasOpen) {
      if (!this._providers.length) await this.loadProviders();
      const sel = document.getElementById('ai-provider-select');
      if (sel) this._applyProviderFields(sel.value);
      await this.loadModels();
      // 确保模型加载后，各设置行可见性与当前 provider 匹配
      if (sel) this._applyProviderFields(sel.value);
    }
  },

  saveSettings() {
    const sel = document.getElementById('ai-provider-select');
    const p = this._providers.find(x => x.id === sel.value) || {};
    const modelSelect = document.getElementById('ai-model');
    const modelCustom = document.getElementById('ai-model-custom');
    let model = '';
    if (modelSelect) {
      model = modelSelect.value === '__custom__' && modelCustom
        ? modelCustom.value.trim()
        : modelSelect.value.trim();
    }
    const settings = {
      id: p.id,
      name: p.name,
      api_key: p.requires_api_key ? (document.getElementById('ai-api-key')?.value || '').trim() : '',
      base_url: p.id === 'openai_compatible'
        ? (document.getElementById('ai-base-url')?.value || '').trim()
        : '',
      model: model.toLowerCase(),
    };
    try {
      localStorage.setItem(this._providerKey, JSON.stringify(settings));
      this._saveAdminToken();
      this._saveTmdbKey();
      this._saveHttpProxy();
      this.setStatus('设置已保存');
    } catch (e) {
      this.setStatus('保存失败');
    }
  },

  getProviderSetting() {
    try {
      return JSON.parse(localStorage.getItem(this._providerKey) || '{}');
    } catch (e) { return {}; }
  },

  getProviderBody() {
    const saved = this.getProviderSetting();
    if (!saved.id) return {};
    const body = { provider: saved.id };
    if (saved.api_key) body.api_key = saved.api_key;
    if (saved.base_url) body.base_url = saved.base_url;
    if (saved.model) body.model = saved.model;
    return body;
  },

  _adminTokenKey: 'ezclass_admin_token',
  _tmdbKeyKey: 'ezclass_tmdb_key',
  _httpProxyKey: 'ezclass_http_proxy',

  getAdminToken() {
    try {
      const input = document.getElementById('ai-admin-token');
      if (input && input.value.trim()) return input.value.trim();
      return localStorage.getItem(this._adminTokenKey) || '';
    } catch (e) { return ''; }
  },

  getTmdbKey() {
    try {
      const input = document.getElementById('ai-tmdb-key');
      if (input && input.value.trim()) return input.value.trim();
      return localStorage.getItem(this._tmdbKeyKey) || '';
    } catch (e) { return ''; }
  },

  getHttpProxy() {
    try {
      const input = document.getElementById('ai-http-proxy');
      if (input && input.value.trim()) return input.value.trim();
      return localStorage.getItem(this._httpProxyKey) || '';
    } catch (e) { return ''; }
  },

  _saveAdminToken() {
    try {
      const input = document.getElementById('ai-admin-token');
      if (input) localStorage.setItem(this._adminTokenKey, input.value.trim());
    } catch (e) {}
  },

  _saveTmdbKey() {
    try {
      const input = document.getElementById('ai-tmdb-key');
      if (input) localStorage.setItem(this._tmdbKeyKey, input.value.trim());
    } catch (e) {}
  },

  _saveHttpProxy() {
    try {
      const input = document.getElementById('ai-http-proxy');
      if (input) localStorage.setItem(this._httpProxyKey, input.value.trim());
    } catch (e) {}
  },

  setStatus(text) {
    const el = document.getElementById('ai-settings-status');
    if (el) {
      el.textContent = text;
      setTimeout(() => { if (el.textContent === text) el.textContent = ''; }, 2000);
    }
  },

  _modelsCacheKey(providerId, baseUrl) {
    return `ezclass_ai_models_${providerId}_${baseUrl || 'default'}`;
  },

  _getCachedModels(providerId, baseUrl) {
    try {
      const raw = localStorage.getItem(this._modelsCacheKey(providerId, baseUrl));
      if (!raw) return null;
      const cache = JSON.parse(raw);
      if (Date.now() - (cache.ts || 0) > 5 * 60 * 1000) return null; // 5 分钟 TTL
      return cache.models || null;
    } catch (e) { return null; }
  },

  _setCachedModels(providerId, baseUrl, models) {
    try {
      localStorage.setItem(this._modelsCacheKey(providerId, baseUrl), JSON.stringify({
        ts: Date.now(),
        models,
      }));
    } catch (e) {}
  },

  _populateModelSelect(p, models) {
    const modelSelect = document.getElementById('ai-model');
    if (!modelSelect) return;
    const saved = this.getProviderSetting();
    const savedModel = saved.id === p.id ? (saved.model || '') : '';
    modelSelect.innerHTML = '<option value="">请选择模型</option>' +
      models.map(m => `<option value="${Util.escape(m)}">${Util.escape(m)}</option>`).join('') +
      '<option value="__custom__">自定义…</option>';
    if (savedModel && models.includes(savedModel)) {
      modelSelect.value = savedModel;
    } else if (models.length) {
      modelSelect.value = models[0];
    }
    this.onModelChange(modelSelect);
  },

  async loadModels() {
    const sel = document.getElementById('ai-provider-select');
    if (!sel) return;

    // 确保 providers 已加载
    if (!this._providers.length) {
      this.setStatus('正在加载服务商…');
      await this.loadProviders();
    }

    const p = this._providers.find(x => x.id === sel.value) || {};
    if (!p.id || p.id === 'mock') {
      this.setStatus('当前服务商无需模型列表');
      return;
    }

    const baseUrlInput = document.getElementById('ai-base-url');
    // 只有 OpenAI 兼容（自定义）服务商才使用用户填写的 base_url；
    // 内置服务商（deepseek / clarity_gateway 等）强制使用服务端配置，
    // 避免旧设置中的自定义 base_url 在新 provider 上泄漏导致请求失败。
    const isCustomProvider = p.id === 'openai_compatible';
    const baseUrl = isCustomProvider && baseUrlInput ? baseUrlInput.value.trim() : '';

    // 优先读缓存，减少重复请求
    const cached = this._getCachedModels(p.id, baseUrl);
    if (cached) {
      this._populateModelSelect(p, cached);
      this.setStatus(`已缓存 ${cached.length} 个模型，后台刷新中…`);
    } else {
      this._setLoadingModels(true);
      this.setStatus('正在拉取模型…');
    }

    try {
      const params = new URLSearchParams({ provider: p.id });
      const modelSelect = document.getElementById('ai-model');
      const apiKeyInput = document.getElementById('ai-api-key');
      if (baseUrl) params.append('base_url', baseUrl);
      if (modelSelect && modelSelect.value.trim()) params.append('model', modelSelect.value.trim());
      if (apiKeyInput && apiKeyInput.value.trim()) params.append('api_key', apiKeyInput.value.trim());

      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 15000);
      const resp = await fetch(`/api/ai/models?${params.toString()}`, { signal: controller.signal });
      clearTimeout(timeoutId);

      const data = await resp.json();
      if (!resp.ok) {
        this.setStatus(data.error || '拉取失败');
        return;
      }
      const models = data.models || [];
      this._populateModelSelect(p, models);
      this._setCachedModels(p.id, baseUrl, models);
      this.setStatus(`找到 ${models.length} 个模型`);
    } catch (e) {
      if (e.name === 'AbortError') {
        this.setStatus('请求超时，请检查网络');
      } else {
        console.warn('loadModels failed', e);
        if (!cached) this.setStatus('拉取失败');
      }
    } finally {
      this._setLoadingModels(false);
    }
  },

  _setLoadingModels(loading) {
    const btn = document.querySelector('#ai-settings-model .ai-action-btn');
    if (!btn) return;
    btn.disabled = loading;
    btn.innerHTML = loading
      ? Util.icon('refresh-cw', 16, { class: 'lucide-spin' })
      : Util.icon('refresh-cw', 16);
  },

  onModelChange(sel) {
    const custom = document.getElementById('ai-model-custom');
    if (!custom) return;
    custom.style.display = sel.value === '__custom__' ? '' : 'none';
    if (sel.value !== '__custom__') custom.value = '';
  },

  async clearHistory() {
    if (!confirm('确定清空 AI 对话记录吗？')) return;
    try { localStorage.removeItem(this._historyKey); } catch (e) {}
    try { await fetch('/api/ai/chat-history', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({messages:[]}) }); } catch (e) {}
    this._renderEmpty();
    this._setSyncStatus('已同步');
  },

  // ---- 面板开关 ----

  toggle() {
    if (this._open) this.close(); else this.open();
  },

  open(prefill = '', endpoint = '/api/smart-recommend') {
    const panel = document.getElementById('ai-panel');
    const input = document.getElementById('ai-input');
    const fab = document.getElementById('ai-fab');
    if (!panel) return;
    panel.classList.add('open');
    panel.setAttribute('aria-hidden', 'false');
    this._open = true;
    try { localStorage.setItem(this._openKey, 'true'); } catch (e) {}
    if (fab) fab.setAttribute('aria-expanded', 'true');
    if (input) {
      input.value = prefill || '';
      setTimeout(() => input.focus(), 100);
    }
    if (prefill) this.send(prefill, endpoint);
  },

  close() {
    const panel = document.getElementById('ai-panel');
    const fab = document.getElementById('ai-fab');
    if (!panel) return;
    panel.classList.remove('open');
    panel.setAttribute('aria-hidden', 'true');
    this._open = false;
    try { localStorage.setItem(this._openKey, 'false'); } catch (e) {}
    if (fab) fab.setAttribute('aria-expanded', 'false');
  },

  // ---- 快捷入口 ----

  quick(text, endpoint = '/api/smart-recommend') {
    this.open(text, endpoint);
  },

  sendFromInput() {
    const input = document.getElementById('ai-input');
    if (!input) return;
    const text = input.value.trim();
    if (!text || this._busy) return;
    input.value = '';
    this.send(text);
  },

  /**
   * 判断用户输入更像「自然语言推荐请求」还是「精确片名/影人检索」。
   * 仅在没有显式指定 endpoint 时使用。
   */
  _isRecommendQuery(text) {
    if (!text) return false;
    const keywords = /推荐|适合|想看|想找|有没有|类似|像|风格|类型|气氛|心情|治愈|悬疑|烧脑|全家|情侣|雨天|晚上|周末|放松|励志|经典|高分|好看|恐怖|喜剧|动作|科幻|爱情|动画|家庭|孩子|小朋友|老人|一个人|独处|氛围|温馨|热血|燃|催泪|轻松|搞笑/i;
    return keywords.test(text);
  },

  /**
   * 判断用户是否明确允许推荐片库外的电影。
   */
  _wantsOutsideLibrary(text) {
    if (!text) return false;
    return /片库(里|中|内)?没有|片库(之|以)?外|不(一定|必须|限于)在片库|可以是片库(里|中|内)?没有|没有(也)?(可以|行|好)|联网|网上|在线|外部|TMDB|豆瓣(上|里)?/.test(text);
  },

  /**
   * 对精确片名/影人先走本地全文搜索；未命中时返回提示信息。
   * 仅展示与查询强相关的结果，避免长自然语言查询中的噪声匹配被渲染出来。
   */
  async _localSearchFirst(text) {
    try {
      const data = await API.search(text);
      const results = data.results || [];
      if (!results.length) {
        return {
          found: false,
          message: `片库中未找到“${Util.escape(text)}”。`,
        };
      }
      // 过滤弱相关结果：分数需达到最高分的 50% 且至少为标题匹配级（3 分）
      const maxScore = results[0]._score || 0;
      const minScore = Math.max(3, maxScore * 0.5);
      const strongResults = results.filter(m => (m._score || 0) >= minScore);
      if (!strongResults.length) {
        return {
          found: false,
          message: `片库中未找到与“${Util.escape(text)}”强相关的影片。`,
        };
      }
      const items = strongResults.slice(0, 5).map(m => {
        const title = m.片名 || m.title || '未知片名';
        const year = m.年份 || m.year || '';
        const rating = m.评分 || m.rating || '';
        const movieId = m._id != null ? m._id : m.id;
        const url = `/movie?id=${movieId}`;
        return `<li><a href="${url}" target="_blank">${Util.escape(title)}</a>${year ? ` (${Util.escape(year)})` : ''}${rating ? ` · ${Util.escape(rating)}` : ''}</li>`;
      }).join('');
      let html = `根据你的描述，在片库中找到以下相关影片：\n<ul class="ai-search-results">${items}</ul>`;
      let afterRender = null;
      if (this._wantsOutsideLibrary(text)) {
        const moreId = 'ai-more-rec-' + Util.uid();
        html += `\n<div class="ai-more-rec-action"><button id="${moreId}" class="ai-chip focusable" type="button">${Util.icon('sparkles', 14)} 让 AI 推荐更多（含片库外）</button><span class="ai-online-search-hint">将基于你的描述调用 AI 补充推荐</span></div>`;
        afterRender = (messageId) => {
          const btn = document.getElementById(moreId);
          if (btn) {
            btn.addEventListener('click', () => {
              btn.disabled = true;
              btn.textContent = 'AI 推荐中…';
              this.send(`请基于描述继续推荐更多相关电影，可以包含片库中没有的：${text}`, '/api/recommend');
            });
          }
        };
      }
      return { found: true, html, afterRender };
    } catch (e) {
      return {
        found: false,
        message: `本地搜索失败：${e.message}`,
      };
    }
  },

  async send(text, endpoint = '/api/smart-recommend', bodyOverride = null) {
    if (this._busy || (!text && !bodyOverride)) return;
    this._busy = true;
    const sendBtn = document.getElementById('ai-send');
    if (sendBtn) sendBtn.disabled = true;

    // 移除空状态提示
    const container = document.getElementById('ai-messages');
    if (container && container.querySelector('.ai-empty')) container.innerHTML = '';

    if (text) this._addMessage(text, 'user');
    const loadingId = this._addMessage('AI 正在思考…', 'assistant loading');

    try {
      let payload;
      if (bodyOverride) {
        payload = { ...bodyOverride };
      } else if (endpoint === '/api/recommend') {
        payload = { extra: text };
      } else if (endpoint === '/api/ai-briefing' || text.includes('简报') || text.includes('总结') || text.includes('数据分析')) {
        endpoint = '/api/ai-briefing';
        payload = {};
      } else if (this._isRecommendQuery(text)) {
        // 自然语言描述也先尝试本地搜索；若找到相关影片直接展示，避免 mock/LLM 瞎推荐
        const searchResults = await this._localSearchFirst(text);
        if (searchResults.found) {
          this._updateMessage(loadingId, searchResults.html);
          this._renderMovieCards(loadingId);
          if (searchResults.afterRender) searchResults.afterRender(loadingId);
          await this._saveHistory();
          return;
        }
        // 本地未命中再走 LLM 推荐
        endpoint = '/api/recommend';
        payload = { extra: text };
      } else {
        // 精确片名/影人检索：先查本地，未命中再提示联网补充
        const searchResults = await this._localSearchFirst(text);
        if (!searchResults.found) {
          this._updateMessage(loadingId, `⚠️ ${searchResults.message || '片库中未找到直接匹配'}`);
          this._showOnlineSearchAction(loadingId, text);
          return;
        }
        this._updateMessage(loadingId, searchResults.html);
        this._renderMovieCards(loadingId);
        if (searchResults.afterRender) searchResults.afterRender(loadingId);
        await this._saveHistory();
        return;
      }
      Object.assign(payload, this.getProviderBody());
      const body = JSON.stringify(payload);

      const response = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body,
      });

      if (!response.ok) {
        const err = await response.json().catch(() => ({}));
        const isSearchMiss = response.status === 404 && err.can_search_online === true;
        if (isSearchMiss) {
          this._updateMessage(loadingId, `⚠️ ${err.error || '片库中未找到直接匹配'}`);
          this._showOnlineSearchAction(loadingId, err.suggested_title || text);
        } else {
          throw new Error(err.error || `请求失败: ${response.status}`);
        }
      } else {
        const contentType = response.headers.get('content-type') || '';
        if (contentType.includes('text/event-stream')) {
          await this._readStream(response, loadingId);
        } else {
          const data = await response.json();
          this._updateMessage(loadingId, data.content || JSON.stringify(data, null, 2));
        }

        // 对话结束后保存历史（本地 + 云端）
        await this._saveHistory();
        // 刷新服务端用户画像显示
        if (window.loadUserProfile) loadUserProfile();
      }
    } catch (err) {
      this._updateMessage(loadingId, `⚠️ ${err.message}`);
    } finally {
      this._busy = false;
      if (sendBtn) sendBtn.disabled = false;
    }
  },

  _activeReader: null,

  // ---- SSE 流式读取（低抖动：流式阶段只更新纯文本，结束后一次性渲染 Markdown） ----

  _startStreamText(messageId, text = '') {
    const el = document.getElementById(messageId);
    if (!el) return;
    el.classList.remove('loading');
    el.innerHTML = `<span class="ai-stream-text">${Util.escape(text)}</span>`;
  },

  _setStreamText(messageId, text) {
    const el = document.getElementById(messageId);
    if (!el) return;
    let span = el.querySelector('.ai-stream-text');
    if (!span) {
      el.classList.remove('loading');
      el.innerHTML = '<span class="ai-stream-text"></span>';
      span = el.querySelector('.ai-stream-text');
    }
    span.textContent = text;
    const container = document.getElementById('ai-messages');
    if (container) container.scrollTop = container.scrollHeight;
  },

  _finalizeStream(messageId, text) {
    const el = document.getElementById(messageId);
    if (!el) return;
    this._updateMessage(messageId, text);
    this._renderMovieCards(messageId);
  },

  async _readStream(response, messageId) {
    const reader = response.body.getReader();
    if (this._activeReader) {
      try { this._activeReader.cancel(); } catch (e) { /* ignore */ }
    }
    this._activeReader = reader;

    const decoder = new TextDecoder();
    let buffer = '';
    let full = '';
    let started = false;
    let finalized = false;

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';
        for (const line of lines) {
          if (!line.startsWith('data: ')) continue;
          try {
            const data = JSON.parse(line.slice(6));
            if (data.error) {
              this._updateMessage(messageId, `⚠️ ${data.error}`);
              continue;
            }
            if (data.done) {
              full = data.full || full;
              this._finalizeStream(messageId, full);
              finalized = true;
            } else {
              if (data.full) full = data.full;
              else if (data.content) full += data.content;
              if (!started) {
                this._startStreamText(messageId, full);
                started = true;
              } else {
                this._setStreamText(messageId, full);
              }
            }
          } catch (e) { /* ignore malformed */ }
        }
      }
      if (full && !finalized) this._finalizeStream(messageId, full);
    } catch (e) {
      if (e.name !== 'AbortError') {
        this._updateMessage(messageId, `⚠️ 连接中断: ${e.message}`);
      }
    } finally {
      this._activeReader = null;
    }
  },

  _addMessage(html, className = 'assistant') {
    const container = document.getElementById('ai-messages');
    if (!container) return '';
    const id = 'ai-msg-' + Util.uid();
    const el = document.createElement('div');
    el.id = id;
    el.className = 'ai-message ' + className;
    el.innerHTML = this._renderText(html, className.includes('user'));
    container.appendChild(el);
    container.scrollTop = container.scrollHeight;
    return id;
  },

  _updateMessage(id, html) {
    const el = document.getElementById(id);
    if (!el) return;
    el.classList.remove('loading');
    el.innerHTML = this._renderText(html, false);
    const container = document.getElementById('ai-messages');
    if (container) container.scrollTop = container.scrollHeight;
  },

  _renderText(text, isUser = false) {
    if (!text) return '';
    let html;
    if (!isUser && window.marked && typeof marked.parse === 'function') {
      try { html = marked.parse(text); } catch (e) { html = Util.escape(text).replace(/\n/g, '<br>'); }
    } else {
      html = Util.escape(text).replace(/\n/g, '<br>');
    }
    if (!isUser) {
      html = this._postProcessAssistantHtml(html);
      html = this._linkMovieTitles(html);
    }
    return html;
  },

  /**
   * 当本地片库未命中时，展示“联网搜索并补充”操作区。
   */
  _showOnlineSearchAction(messageId, title) {
    const el = document.getElementById(messageId);
    if (!el) return;
    const yearMatch = title.match(/(\d{4})/);
    const year = yearMatch ? yearMatch[1] : '';
    const cleanTitle = title.replace(/\s*\(?\d{4}\)?\s*/g, ' ').trim();
    const btnId = 'ai-search-online-' + Util.uid();
    const actionHtml = `
      <div class="ai-online-search-action">
        <button id="${btnId}" class="ai-chip focusable" type="button">
          ${Util.icon('globe', 14)} 从 TMDB 搜索并加入片库
        </button>
        <span class="ai-online-search-hint">将尝试联网搜索“${Util.escape(cleanTitle)}”并补充到本地</span>
      </div>`;
    el.insertAdjacentHTML('beforeend', actionHtml);
    const btn = document.getElementById(btnId);
    if (btn) {
      btn.addEventListener('click', () => this._doOnlineSearchAndAdd(messageId, cleanTitle, year));
    }
    const container = document.getElementById('ai-messages');
    if (container) container.scrollTop = container.scrollHeight;
  },

  async _doOnlineSearchAndAdd(messageId, title, year) {
    const el = document.getElementById(messageId);
    if (!el) return;
    el.querySelector('.ai-online-search-action')?.remove();
    const loadingId = this._addMessage(`正在搜索并添加“${Util.escape(title)}”…`, 'assistant loading');
    try {
      const result = await API.searchAndAdd(title, year);
      // 新片入库后清除前端 API 缓存，避免首页/数据探索显示旧统计
      clearApiCache();
      this._updateMessage(loadingId,
        `✅ 已加入片库：${Util.escape(result.title || title)}（${Util.escape(result.year || year || '未知年份')}）\n` +
        `已同步刷新页面统计缓存，无需手动刷新。`
      );
    } catch (err) {
      let msg = `⚠️ ${err.message}`;
      if (err.status === 401) {
        msg += '\n请在 AI 设置面板填写 Admin Token 后重试。';
      }
      this._updateMessage(loadingId, msg);
    }
  },

  /**
   * 助理消息 HTML 后处理：
   * - 非电影链接统一在新标签页打开；
   * - 表格、代码块添加样式类；
   * - 图片最大宽度限制。
   */
  _postProcessAssistantHtml(html) {
    const wrapper = document.createElement('div');
    wrapper.innerHTML = html;
    wrapper.querySelectorAll('a').forEach(a => {
      if (!a.classList.contains('ai-movie-link')) a.classList.add('ai-md-link');
      if (!a.target) { a.target = '_blank'; a.rel = 'noopener noreferrer'; }
    });
    wrapper.querySelectorAll('table').forEach(t => t.classList.add('ai-md-table'));
    wrapper.querySelectorAll('pre').forEach(pre => pre.classList.add('ai-md-pre'));
    wrapper.querySelectorAll('hr').forEach(hr => hr.classList.add('ai-md-hr'));
    wrapper.querySelectorAll('img').forEach(img => {
      img.style.maxWidth = '100%';
      img.style.height = 'auto';
      img.style.borderRadius = 'var(--radius-sm)';
    });
    return wrapper.innerHTML;
  },

  // ---- 电影名自动链接 ----

  async _loadMovieTitles() {
    try {
      const cached = sessionStorage.getItem('ezclass_movie_titles');
      if (cached) {
        this._movieTitles = JSON.parse(cached);
        return;
      }
      const resp = await fetch('/api/movies/titles');
      if (!resp.ok) return;
      const data = await resp.json();
      if (data.titles) {
        // 按片名长度降序，避免短片名被包含在长片名中误替换
        this._movieTitles = data.titles
          .filter(t => t.title && t.title.length >= 2)
          .sort((a, b) => b.title.length - a.title.length);
        sessionStorage.setItem('ezclass_movie_titles', JSON.stringify(this._movieTitles));
      }
    } catch (e) { console.warn('load movie titles failed', e); }
  },

  _linkMovieTitles(html) {
    if (!this._movieTitles.length) return html;
    // 使用文本节点遍历，避免替换到 HTML 标签属性或链接中
    const wrapper = document.createElement('div');
    wrapper.innerHTML = html;
    this._walkTextNodes(wrapper);
    return wrapper.innerHTML;
  },

  _walkTextNodes(node) {
    if (node.nodeType === Node.TEXT_NODE) {
      const text = node.nodeValue;
      const replaced = this._replaceMovieTitlesInText(text);
      if (replaced !== text) {
        const span = document.createElement('span');
        span.innerHTML = replaced;
        node.parentNode.replaceChild(span, node);
      }
      return;
    }
    // 跳过已存在的链接和代码块内部
    if (node.nodeType === Node.ELEMENT_NODE) {
      const tag = node.tagName.toLowerCase();
      if (tag === 'a' || tag === 'code' || tag === 'pre') return;
      Array.from(node.childNodes).forEach(child => this._walkTextNodes(child));
    }
  },

  _replaceMovieTitlesInText(text) {
    let result = text;
    const seen = new Set();
    for (const { _id, title } of this._movieTitles) {
      if (seen.has(title)) continue;
      // 避免重复处理已被替换的文本
      const idx = result.indexOf(title);
      if (idx === -1) continue;
      // 简单检查：确保片名前后不是另一个中文字符（避免截断词）
      const before = result[idx - 1] || '';
      const after = result[idx + title.length] || '';
      const isChinese = (c) => /[\u4e00-\u9fff]/.test(c);
      if (isChinese(before) || isChinese(after)) continue;
      const link = `<a class="ai-movie-link" href="/movie?id=${_id}" target="_blank" rel="noopener noreferrer" title="查看《${Util.escape(title)}》详情">${Util.icon('film', 14, { class: 'ai-movie-link-icon' })}${Util.escape(title)}</a>`;
      result = result.replace(title, link);
      seen.add(title);
    }
    return result;
  },

  _findMoviesInText(text) {
    const movies = [];
    const seen = new Set();
    for (const m of this._movieTitles) {
      if (seen.has(m.title)) continue;
      const idx = text.indexOf(m.title);
      if (idx === -1) continue;
      const before = text[idx - 1] || '';
      const after = text[idx + m.title.length] || '';
      const isChinese = (c) => /[\u4e00-\u9fff]/.test(c);
      if (isChinese(before) || isChinese(after)) continue;
      movies.push(m);
      seen.add(m.title);
    }
    return movies;
  },

  _renderMovieCards(messageId) {
    const el = document.getElementById(messageId);
    if (!el) return;
    // 移除旧卡片区
    const old = el.querySelector('.ai-movie-cards');
    if (old) old.remove();
    const text = el.textContent || '';
    const movies = this._findMoviesInText(text).slice(0, 6);
    if (!movies.length) return;
    const wrapper = document.createElement('div');
    wrapper.className = 'ai-movie-cards';
    wrapper.innerHTML = movies.map(m => this._movieCardHtml(m)).join('');
    el.appendChild(wrapper);
    const container = document.getElementById('ai-messages');
    if (container) container.scrollTop = container.scrollHeight;
  },

  _movieCardHtml(m) {
    const cover = m.cover_url ? `/api/proxy-image?url=${encodeURIComponent(m.cover_url)}` : '';
    const direct = m.cover_url || '';
    return `
      <a class="ai-movie-card" href="/movie?id=${m._id}" target="_blank" rel="noopener noreferrer" title="查看《${Util.escape(m.title)}》详情">
        <div class="ai-movie-card-poster">
          ${cover
            ? `<img src="${cover}" data-direct="${direct}" alt="${Util.escape(m.title)}" loading="lazy" onerror="if(this.dataset.direct && this.src.indexOf('/api/proxy-image')===0){this.src=this.dataset.direct;this.referrerPolicy='no-referrer';}else{this.style.display='none';}">`
            : `<span class="ai-movie-card-placeholder">${Util.icon('film', 28)}</span>`}
        </div>
        <div class="ai-movie-card-body">
          <div class="ai-movie-card-title">${Util.escape(m.title)}</div>
          <div class="ai-movie-card-meta">${Util.icon('star', 12)} ${m.rating || '?'} · ${m.year || '?'}</div>
        </div>
      </a>
    `;
  },

  _updateStatus(online) {
    const el = document.getElementById('ai-status');
    if (!el) return;
    el.textContent = online ? '在线' : '离线';
    el.className = 'ai-status ' + (online ? 'online' : 'offline');
  },

  _setSyncStatus(text) {
    const el = document.getElementById('ai-sync-status');
    if (!el) return;
    el.textContent = text;
    el.title = text === '已同步' ? '聊天记录已同步到服务端' : '当前使用本地存储';
  },
};

window.AIAssistant = AIAssistant;

// 快捷键：ESC 关闭面板
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    const tvSettings = document.getElementById('tv-settings-overlay');
    if (tvSettings && tvSettings.classList.contains('open')) {
      if (typeof closeTvSettings === 'function') { closeTvSettings(); return; }
    }
    AIAssistant.close();
    return;
  }
});

async function clearAllCaches() {
  try {
    await API.clearCache('all');
    alert('缓存已刷新');
    location.reload();
  } catch (e) {
    alert('刷新缓存失败：' + e.message);
  }
}

// 初始化 AI 助手
document.addEventListener('DOMContentLoaded', () => {
  AIAssistant.init();
});
