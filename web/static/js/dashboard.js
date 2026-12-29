/**
 * 数据探索大屏 — Dashboard JavaScript
 * 负责图表渲染、筛选联动、类型标签导航、AI 解读与生命周期管理。
 */

(function () {
  'use strict';

  // ============================================================
  // 常量与状态
  // ============================================================

  const COLORS = ['#d4a853', '#e67e22', '#c0392b', '#4a9eff', '#a29bfe', '#51cf66', '#ffd700', '#ff8787', '#7bc8ff', '#fd79a8'];
  const TAGS_PER_GROUP = 5;

  const state = {
    rawData: null,
    chartInstances: [],
    resizeObservers: [],
    loading: false,
    insightBusy: false,
    topGenrePage: 0,
    tagGroupPage: 0,
    genreData: [],
  };

  // ============================================================
  // 工具函数
  // ============================================================

  function escapeHtml(text) {
    if (text == null) return '';
    const div = document.createElement('div');
    div.textContent = String(text);
    return div.innerHTML;
  }

  function animateValue(el, target, isFloat = false) {
    if (!el) return;
    const duration = 800;
    const start = 0;
    const startTime = performance.now();
    function step(now) {
      const p = Math.min((now - startTime) / duration, 1);
      const val = start + (target - start) * p;
      el.textContent = isFloat ? val.toFixed(2) : Math.round(val).toLocaleString('zh-CN');
      if (p < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  }

  function commonGrid(left, right, top, bottom) {
    return { left, right, top, bottom, containLabel: true };
  }

  function setLoading(loading) {
    state.loading = loading;
    const el = document.getElementById('dashboard-loading');
    if (el) el.style.display = loading ? 'inline-block' : 'none';
    const btn = document.getElementById('btn-apply-filters');
    if (btn) btn.disabled = loading;
  }

  function showError(message) {
    const main = document.querySelector('.dashboard-main');
    if (!main) return;
    if (document.getElementById('dashboard-error')) return;
    const msg = document.createElement('div');
    msg.id = 'dashboard-error';
    msg.className = 'alert alert-warning';
    msg.style.marginBottom = '20px';
    msg.textContent = message;
    main.insertBefore(msg, main.children[1]);
  }

  function clearError() {
    const el = document.getElementById('dashboard-error');
    if (el) el.remove();
  }

  // ============================================================
  // 图表生命周期
  // ============================================================

  function getOrCreateChart(domId) {
    const dom = document.getElementById(domId);
    if (!dom || typeof echarts === 'undefined') return null;
    let chart = echarts.getInstanceByDom(dom);
    if (!chart) {
      chart = echarts.init(dom, 'dark', { renderer: 'svg' });
      const ro = new ResizeObserver(() => chart.resize());
      ro.observe(dom);
      state.chartInstances.push(chart);
      state.resizeObservers.push(ro);
    }
    return chart;
  }

  function disposeAllCharts() {
    state.chartInstances.forEach(c => {
      try { c.dispose(); } catch (e) { /* ignore */ }
    });
    state.chartInstances.length = 0;
    state.resizeObservers.forEach(ro => {
      try { ro.disconnect(); } catch (e) { /* ignore */ }
    });
    state.resizeObservers.length = 0;
  }

  // ============================================================
  // 图表渲染
  // ============================================================

  function renderRatings(data) {
    const chart = getOrCreateChart('chart-ratings');
    if (!chart) return;
    chart.setOption({
      backgroundColor: 'transparent',
      tooltip: { trigger: 'item', formatter: '{b}: {c} 部 ({d}%)' },
      legend: { bottom: 0, textStyle: { color: '#b8a898', fontSize: 11 } },
      series: [{
        type: 'pie',
        radius: ['40%', '70%'],
        center: ['50%', '45%'],
        roseType: 'area',
        itemStyle: { borderRadius: 5 },
        label: { color: '#e8d5c4', fontSize: 11 },
        data: data.map(d => ({ name: d.name, value: d.value })),
        color: COLORS,
      }]
    }, true);
  }

  function renderYears(data) {
    const chart = getOrCreateChart('chart-years');
    if (!chart) return;
    const filtered = data.filter(d => +d.name >= 1930 && +d.name <= 2025);
    chart.setOption({
      backgroundColor: 'transparent',
      tooltip: { trigger: 'axis' },
      legend: { data: ['数量', '平均评分'], textStyle: { color: '#b8a898' }, top: 0 },
      grid: commonGrid(55, 55, 40, 35),
      xAxis: {
        type: 'category',
        data: filtered.map(d => d.name),
        axisLabel: { color: '#7a6e62', rotate: 45, fontSize: 10 }
      },
      yAxis: [
        {
          type: 'value',
          name: '部',
          axisLabel: { color: '#7a6e62' },
          splitLine: { lineStyle: { color: 'rgba(255,255,255,0.04)' } }
        },
        {
          type: 'value',
          name: '分',
          min: 8,
          max: 10,
          axisLabel: { color: '#7a6e62' },
          splitLine: { show: false }
        },
      ],
      series: [
        {
          name: '数量',
          type: 'bar',
          data: filtered.map(d => d.count),
          itemStyle: {
            borderRadius: [4, 4, 0, 0],
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: '#d4a853' },
              { offset: 1, color: 'rgba(212,168,83,0.2)' }
            ])
          },
          barWidth: '55%'
        },
        {
          name: '平均评分',
          type: 'line',
          yAxisIndex: 1,
          data: filtered.map(d => d.avg),
          smooth: true,
          lineStyle: { color: '#e74c3c', width: 2 },
          itemStyle: { color: '#e74c3c' },
          symbol: 'circle',
          symbolSize: 4
        },
      ]
    }, true);

    chart.off('click');
    chart.on('click', (params) => {
      if (params && params.name) {
        window.open(`/browse?year_min=${params.name}&year_max=${params.name}`, '_blank');
      }
    });
  }

  function renderBar(domId, items, limit = 10, valueKey = 'count', drillParam = '') {
    const chart = getOrCreateChart(domId);
    if (!chart || !items || !items.length) return;
    const top = items.slice(0, limit);
    chart.setOption({
      backgroundColor: 'transparent',
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        formatter: p => `${p[0].name}<br/>${valueKey === 'avg' ? '均分' : '数量'}: ${p[0].value}`
      },
      grid: { left: 50, right: 50, top: 40, bottom: 120, containLabel: true },
      xAxis: {
        type: 'category',
        data: top.map(d => d.name),
        axisLabel: { color: '#e8d5c4', fontSize: 10, rotate: 30 },
        axisLine: { lineStyle: { color: 'rgba(255,255,255,0.1)' } },
        axisTick: { show: false }
      },
      yAxis: {
        type: 'value',
        axisLabel: { color: '#7a6e62' },
        splitLine: { lineStyle: { color: 'rgba(255,255,255,0.04)' } }
      },
      series: [{
        type: 'bar',
        data: top.map(d => d[valueKey]),
        itemStyle: {
          borderRadius: [4, 4, 0, 0],
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: '#e67e22' },
            { offset: 1, color: '#d4a853' }
          ])
        },
        barWidth: 24,
        label: { show: true, position: 'top', color: '#b8a898', fontSize: 10 }
      }]
    }, true);

    if (drillParam) {
      chart.off('click');
      chart.on('click', (params) => {
        if (params && params.name) {
          window.open(`/browse?${drillParam}=${encodeURIComponent(params.name)}`, '_blank');
        }
      });
    }
  }

  function renderTopMovies(items) {
    const tbody = document.querySelector('#top-movies-table tbody');
    if (!tbody) return;
    tbody.innerHTML = items.slice(0, 10).map((m, i) => `
      <tr>
        <td class="rank">${i + 1}</td>
        <td><a href="/movie?id=${m.id}" target="_blank">${escapeHtml(m.title)}</a></td>
        <td class="rating">${m.rating.toFixed(1)}</td>
      </tr>
    `).join('');
  }

  // ============================================================
  // 数据渲染总控
  // ============================================================

  function renderKPIs(data) {
    animateValue(document.getElementById('kpi-total'), data.total_movies);
    animateValue(document.getElementById('kpi-avg'), data.avg_rating, true);
    animateValue(document.getElementById('kpi-high'), data.high_rated_count);
    animateValue(document.getElementById('kpi-countries'), data.total_countries);
    animateValue(document.getElementById('kpi-directors'), data.total_directors);
    animateValue(document.getElementById('kpi-actors'), data.total_actors);
  }

  function renderDashboard(data) {
    renderKPIs(data);
    renderRatings(data.rating_distribution);
    renderYears(data.year_rating);
    renderBar('chart-genres', data.genre_counts, 12, 'count', 'genre');
    renderBar('chart-countries', data.country_counts, 10, 'count', 'country');
    renderBar('chart-directors', data.director_counts, 10, 'count');
    renderBar('chart-actors', data.actor_counts, 10, 'count');
    refreshTopSection();
  }

  // ============================================================
  // 筛选器
  // ============================================================

  function populateFilters(data) {
    const years = data.year_distribution.map(d => +d.name).filter(y => y >= 1900);
    const minYear = years.length ? Math.min(...years) : 1900;
    const maxYear = years.length ? Math.max(...years) : new Date().getFullYear();
    const startSel = document.getElementById('year-start');
    const endSel = document.getElementById('year-end');
    if (!startSel || !endSel) return;

    startSel.innerHTML = '';
    for (let y = minYear; y <= maxYear; y++) {
      startSel.add(new Option(y, y));
    }
    startSel.value = minYear;
    startSel.onchange = () => updateEndYearOptions(years);
    updateEndYearOptions(years);
  }

  function updateEndYearOptions(years) {
    const startVal = +document.getElementById('year-start').value;
    const endSel = document.getElementById('year-end');
    const currentEnd = endSel.value ? +endSel.value : 0;
    endSel.innerHTML = '';
    for (const y of years) {
      if (y >= startVal) endSel.add(new Option(y, y));
    }
    endSel.value = currentEnd >= startVal ? currentEnd : Math.max(...years);
  }

  function getFilterValues() {
    const startEl = document.getElementById('year-start');
    const endEl = document.getElementById('year-end');
    return {
      year_min: startEl ? parseInt(startEl.value, 10) : null,
      year_max: endEl ? parseInt(endEl.value, 10) : null,
    };
  }

  function updateFilterTags() {
    const container = document.getElementById('filter-tags');
    if (!container) return;
    const { year_min, year_max } = getFilterValues();
    const tags = [];
    if (year_min != null && year_max != null) {
      tags.push(`<span class="filter-tag">年份: ${year_min}-${year_max}</span>`);
    }
    container.innerHTML = tags.join('');
  }

  function buildDashboardUrl() {
    const { year_min, year_max } = getFilterValues();
    const params = new URLSearchParams();
    if (year_min != null) params.append('year_min', year_min);
    if (year_max != null) params.append('year_max', year_max);
    return `/api/dashboard-data${params.toString() ? '?' + params.toString() : ''}`;
  }

  // ============================================================
  // 类型标签导航
  // ============================================================

  function populateGenreTags(data) {
    const group = document.getElementById('genre-tag-group');
    const dots = document.getElementById('tag-group-dots');
    if (!group || !dots) return;

    const availableGenres = data.top_rated_by_genre
      ? Object.keys(data.top_rated_by_genre).filter(g => (data.top_rated_by_genre[g] || []).length > 0)
      : [];
    const genres = (data.genre_counts || [])
      .map(g => g.name)
      .filter(name => availableGenres.length === 0 || availableGenres.includes(name));

    state.genreData = genres;
    state.tagGroupPage = 0;
    renderTagGroup();

    const totalGroups = Math.ceil(genres.length / TAGS_PER_GROUP);
    let dotsHtml = '';
    for (let i = 0; i < totalGroups; i++) {
      dotsHtml += `<span class="tag-dot${i === 0 ? ' active' : ''}" data-group="${i}" onclick="jumpTagGroup(${i})"></span>`;
    }
    dots.innerHTML = dotsHtml;
  }

  function renderTagGroup() {
    const group = document.getElementById('genre-tag-group');
    if (!group || !state.genreData) return;
    const genres = state.genreData;
    const gp = state.tagGroupPage || 0;
    const start = gp * TAGS_PER_GROUP;
    const pageGenres = genres.slice(start, start + TAGS_PER_GROUP);

    group.innerHTML = pageGenres.map((name, j) => {
      const idx = start + j;
      return `<button class="genre-btn" data-page="${idx + 1}" data-genre="${escapeHtml(name)}" onclick="selectGenreTag(${idx + 1})">${escapeHtml(name)}</button>`;
    }).join('');

    const totalGroups = Math.ceil(genres.length / TAGS_PER_GROUP);
    const la = document.getElementById('tag-arrow-left');
    const ra = document.getElementById('tag-arrow-right');
    if (la) la.style.visibility = gp === 0 ? 'hidden' : '';
    if (ra) ra.style.visibility = gp >= totalGroups - 1 ? 'hidden' : '';

    document.querySelectorAll('#tag-group-dots .tag-dot').forEach(d => {
      d.classList.toggle('active', +d.dataset.group === gp);
    });
  }

  function pageTagGroup(delta) {
    if (!state.genreData.length) return;
    const totalGroups = Math.ceil(state.genreData.length / TAGS_PER_GROUP);
    state.tagGroupPage += delta;
    if (state.tagGroupPage < 0) state.tagGroupPage = 0;
    if (state.tagGroupPage >= totalGroups) state.tagGroupPage = totalGroups - 1;
    renderTagGroup();
  }

  function jumpTagGroup(idx) {
    state.tagGroupPage = idx;
    renderTagGroup();
  }

  function selectGenreTag(page) {
    state.topGenrePage = page;
    refreshTopSection();
  }

  function refreshTopSection() {
    if (!state.rawData) return;
    const tableTitle = document.getElementById('genre-table-title');
    const chartTop = document.getElementById('chart-top-movies');
    if (!chartTop) return;

    chartTop.style.display = '';
    if (state.topGenrePage === 0) {
      if (tableTitle) tableTitle.textContent = '🏆 高分电影 TOP 10';
      renderTopMovies(state.rawData.top_rated);
    } else {
      const genreList = state.rawData.genre_counts.map(g => g.name);
      const g = genreList[state.topGenrePage - 1];
      if (tableTitle) tableTitle.textContent = g ? `🏆 ${g} TOP 10` : '🏆 高分电影 TOP 10';
      renderGenreTable(state.topGenrePage);
    }

    const allBtn = document.getElementById('genre-btn-all');
    if (allBtn) allBtn.classList.toggle('active', state.topGenrePage === 0);
    document.querySelectorAll('#genre-tag-group .genre-btn').forEach(btn => {
      btn.classList.toggle('active', +btn.dataset.page === state.topGenrePage);
    });
    updateArrowState();
  }

  function renderGenreTable(page) {
    const tbody = document.querySelector('#top-movies-table tbody');
    if (!tbody || !state.rawData || !state.rawData.top_rated_by_genre) return;
    const genreList = state.rawData.genre_counts.map(g => g.name);
    if (page < 1 || page > genreList.length) return;
    const g = genreList[page - 1];
    const movies = (state.rawData.top_rated_by_genre[g] || []).slice(0, 10);
    tbody.innerHTML = movies.map((m, i) => `
      <tr>
        <td class="rank">${i + 1}</td>
        <td><a href="/movie?id=${m.id}" target="_blank">${escapeHtml(m.title)}</a></td>
        <td class="rating">${m.rating.toFixed(1)}</td>
      </tr>
    `).join('');
  }

  function updateArrowState() {
    const left = document.getElementById('content-nav-left');
    const right = document.getElementById('content-nav-right');
    if (!left || !right || !state.rawData) return;
    const total = (state.rawData.genre_counts || []).length;
    left.style.visibility = total > 0 ? '' : 'hidden';
    right.style.visibility = total > 0 ? '' : 'hidden';
  }

  function navContentGenre(delta) {
    if (!state.rawData) return;
    const total = (state.rawData.genre_counts || []).length;
    let newPage = state.topGenrePage + delta;
    if (newPage < 0) newPage = total;
    if (newPage > total) newPage = 0;
    state.topGenrePage = newPage;
    refreshTopSection();
  }

  // ============================================================
  // 数据加载
  // ============================================================

  async function fetchDashboardData() {
    setLoading(true);
    clearError();
    try {
      const url = buildDashboardUrl();
      const data = await cachedFetch(url, { ttlMs: 0 });
      state.rawData = data;
      state.topGenrePage = 0;
      populateGenreTags(data);
      updateFilterTags();
      renderDashboard(data);
      return data;
    } catch (e) {
      console.error('fetchDashboardData:', e);
      showError('数据加载失败：' + e.message);
      throw e;
    } finally {
      setLoading(false);
    }
  }

  function applyFilters() {
    fetchDashboardData();
  }

  function resetFilters() {
    state.topGenrePage = 0;
    if (state.rawData) {
      populateFilters(state.rawData);
    }
    fetchDashboardData();
  }

  function exportDashboard() {
    if (!state.rawData) return;
    const blob = new Blob([JSON.stringify(state.rawData, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'dashboard-data.json';
    a.click();
    URL.revokeObjectURL(url);
  }

  // ============================================================
  // AI 解读
  // ============================================================

  function setInsightStatus(stateName, text) {
    const dot = document.getElementById('insight-status-dot');
    const label = document.getElementById('insight-status-text');
    const btn = document.getElementById('btn-ai-insight');
    if (dot) {
      dot.className = 'status-dot';
      if (stateName) dot.classList.add(stateName);
    }
    if (label && text) label.textContent = text;
    if (btn) btn.disabled = stateName === 'loading';
  }

  function renderInsightMarkdown(text) {
    const content = document.getElementById('insight-content');
    if (!content) return;
    let html = escapeHtml(text)
      .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
      .replace(/^### (.*$)/gim, '<h3>$1</h3>')
      .replace(/^## (.*$)/gim, '<h2>$1</h2>')
      .replace(/^# (.*$)/gim, '<h1>$1</h1>')
      .replace(/^- (.*$)/gim, '<li>$1</li>')
      .replace(/(<li>.*<\/li>)/s, '<ul>$1</ul>')
      .replace(/\n/g, '<br>');
    content.innerHTML = html;
  }

  function setInsightStreamText(text) {
    const content = document.getElementById('insight-content');
    if (!content) return;
    let span = content.querySelector('.insight-stream-text');
    if (!span) {
      content.innerHTML = '<span class="insight-stream-text"></span>';
      span = content.querySelector('.insight-stream-text');
    }
    span.textContent = text;
    content.scrollTop = content.scrollHeight;
  }

  function finalizeInsight(text) {
    renderInsightMarkdown(text);
    setInsightStatus('done', 'AI 解读完成');
  }

  async function generateInsight() {
    if (state.insightBusy) return;
    state.insightBusy = true;

    const panel = document.getElementById('dashboard-insight-panel');
    const content = document.getElementById('insight-content');
    if (panel) panel.classList.add('open');
    if (content) content.innerHTML = '';
    setInsightStatus('loading', 'AI 正在分析当前筛选数据…');

    const { year_min, year_max } = getFilterValues();
    const payload = { year_min, year_max };

    try {
      const resp = await fetch('/api/dashboard-insight', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}));
        throw new Error(err.error || `请求失败: ${resp.status}`);
      }

      const reader = resp.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      let fullMarkdown = '';
      let finalized = false;

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';
        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const data = JSON.parse(line.slice(6));
              if (data.error) throw new Error(data.error);
              if (data.done) {
                fullMarkdown = data.full || fullMarkdown;
                finalizeInsight(fullMarkdown);
                finalized = true;
              } else if (data.full) {
                fullMarkdown = data.full;
                setInsightStreamText(fullMarkdown);
              }
            } catch (e) {
              // 忽略非 JSON 行
            }
          }
        }
      }
      if (!finalized && fullMarkdown) {
        finalizeInsight(fullMarkdown);
      }
    } catch (err) {
      console.error('generateInsight:', err);
      if (content) content.innerHTML = `<p style="color:#ff6b6b;">❌ ${escapeHtml(err.message)}</p>`;
      setInsightStatus('error', 'AI 解读失败');
    } finally {
      state.insightBusy = false;
    }
  }

  function closeInsightPanel() {
    const panel = document.getElementById('dashboard-insight-panel');
    if (panel) panel.classList.remove('open');
  }

  // ============================================================
  // 初始化
  // ============================================================

  function bindEvents() {
    const applyBtn = document.getElementById('btn-apply-filters');
    const resetBtn = document.getElementById('btn-reset-filters');
    const exportBtn = document.getElementById('btn-export-dashboard');
    const insightBtn = document.getElementById('btn-ai-insight');
    const closeInsightBtn = document.getElementById('btn-close-insight');

    if (applyBtn) applyBtn.addEventListener('click', applyFilters);
    if (resetBtn) resetBtn.addEventListener('click', resetFilters);
    if (exportBtn) exportBtn.addEventListener('click', exportDashboard);
    if (insightBtn) insightBtn.addEventListener('click', generateInsight);
    if (closeInsightBtn) closeInsightBtn.addEventListener('click', closeInsightPanel);

    window.addEventListener('beforeunload', disposeAllCharts);
  }

  async function initDashboard() {
    bindEvents();
    try {
      const data = await cachedFetch('/api/dashboard-data', { ttlMs: 5 * 60 * 1000 });
      state.rawData = data;
      populateFilters(data);
      populateGenreTags(data);
      updateFilterTags();
      renderDashboard(data);
    } catch (e) {
      console.error('initDashboard:', e);
      showError('数据加载失败：' + e.message);
    }
  }

  window.applyFilters = applyFilters;
  window.resetFilters = resetFilters;
  window.exportDashboard = exportDashboard;
  window.generateInsight = generateInsight;
  window.closeInsightPanel = closeInsightPanel;
  window.selectGenreTag = selectGenreTag;
  window.pageTagGroup = pageTagGroup;
  window.jumpTagGroup = jumpTagGroup;
  window.navContentGenre = navContentGenre;

  if (typeof echarts !== 'undefined') {
    initDashboard();
  } else {
    window.initDashboard = initDashboard;
  }
})();
