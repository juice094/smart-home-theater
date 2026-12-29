/**
 * 一键观影支持
 * 提供自动加载默认源、片名搜索并跳转播放的能力。
 */

(function(root) {
  'use strict';

  const DEFAULT_SOURCE_URL = 'https://dxawi.github.io/0/0.json';
  let sourceLoading = false;
  let sourceLoaded = false;

  /**
   * 简单的全局 toast 提示。
   * 优先使用页面已有的 #tv-source-status / #source-status，否则动态创建一个。
   */
  function status(msg) {
    const el = document.getElementById('tv-source-status') || document.getElementById('source-status');
    if (el) {
      el.textContent = msg;
      return;
    }
    let toast = document.getElementById('playhub-toast');
    if (!toast) {
      toast = document.createElement('div');
      toast.id = 'playhub-toast';
      toast.style.cssText = (
        'position:fixed;bottom:24px;left:50%;transform:translateX(-50%);' +
        'background:rgba(0,0,0,0.8);color:#fff;padding:10px 20px;border-radius:8px;' +
        'font-size:14px;z-index:9999;transition:opacity 0.3s;pointer-events:none;'
      );
      document.body.appendChild(toast);
    }
    toast.textContent = msg;
    toast.style.opacity = '1';
    // 3 秒后淡出（除非被新的消息覆盖）
    if (toast._hideTimer) clearTimeout(toast._hideTimer);
    toast._hideTimer = setTimeout(() => { toast.style.opacity = '0'; }, 3000);
  }

  async function ensureSourceLoaded() {
    if (sourceLoaded) return true;
    if (sourceLoading) {
      while (sourceLoading) await new Promise(r => setTimeout(r, 200));
      return sourceLoaded;
    }
    sourceLoading = true;
    try {
      const r = await fetch('/api/tvbox/config');
      const j = await r.json();
      if (j.loaded && j.cms_searchable > 0) {
        sourceLoaded = true;
        return true;
      }
      status('正在加载默认源…');
      const load = await fetch('/api/tvbox/config', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({url: DEFAULT_SOURCE_URL})
      });
      const loadJ = await load.json();
      if (load.ok && loadJ.loaded) {
        sourceLoaded = true;
        status(`已加载 ${loadJ.source_count} 个源`);
        return true;
      }
      status('默认源加载失败');
      return false;
    } catch (e) {
      status('源加载出错');
      return false;
    } finally {
      sourceLoading = false;
    }
  }

  async function searchAndPlay(title, options = {}) {
    if (!title) return;
    status('正在准备播放源…');
    const ok = await ensureSourceLoaded();
    if (!ok) {
      alert('播放源加载失败，请检查网络或手动配置 TVBox 源。');
      return;
    }
    status(`正在搜索「${title}」…`);
    try {
      const r = await fetch(`/api/tvbox/search?q=${encodeURIComponent(title)}`);
      const j = await r.json();
      if (!r.ok || !j.results || !j.results.length) {
        status(`未找到「${title}」`);
        alert(`未找到「${title}」的播放源，可尝试换源或手动搜索。`);
        return;
      }
      const first = j.results[0];
      status(`找到 ${j.results.length} 条结果，跳转播放`);
      const url = `/play?source=${encodeURIComponent(first._source_key)}&vod_id=${encodeURIComponent(first.vod_id || '')}&title=${encodeURIComponent(title)}`;
      if (options.sameTab) {
        location.href = url;
      } else {
        window.open(url, '_blank');
      }
    } catch (e) {
      status('搜索失败');
      alert('搜索失败：' + e.message);
    }
  }

  function playMovie(title, sameTab) {
    if (!title) return;
    searchAndPlay(title, {sameTab});
  }

  // 非播放页预加载默认源，让首次点击更快
  function shouldPreload() {
    // 只在有 player.js 的常规浏览页预加载，不在 /play 自身预加载
    return !location.pathname.startsWith('/play');
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
      if (shouldPreload()) {
        // 延迟 1s，避免阻塞页面关键资源
        setTimeout(() => ensureSourceLoaded().catch(() => {}), 1000);
      }
    });
  } else if (shouldPreload()) {
    setTimeout(() => ensureSourceLoaded().catch(() => {}), 1000);
  }

  // 暴露到全局
  root.PlayHub = {
    ensureSourceLoaded,
    searchAndPlay,
    playMovie,
  };
})(window);
