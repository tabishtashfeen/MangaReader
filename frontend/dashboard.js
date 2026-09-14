/**
 * dashboard.js - Full-Page Series Library & Dashboard Management
 * Handles series discovery, cover display, chapter progress, and seamless page transitions.
 */

// Initialize Dashboard when DOM is ready
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', initDashboard);
} else {
  initDashboard();
}

function initDashboard() {
  // Top Navbar Add Series button
  const btnTopAdd = document.getElementById('btn-top-add-series');
  const addInput = document.getElementById('dashboard-series-url-input');
  if (btnTopAdd && addInput) {
    btnTopAdd.addEventListener('click', () => {
      addInput.focus();
      addInput.scrollIntoView({ behavior: 'smooth', block: 'center' });
    });
  }

  // Dashboard Hero Quick Add Form
  const addForm = document.getElementById('dashboard-add-form');
  if (addForm) {
    addForm.addEventListener('submit', handleDashboardAddSeries);
  }

  // Reader "Back to Library" button
  const btnBackToLibrary = document.getElementById('btn-back-to-library');
  if (btnBackToLibrary) {
    btnBackToLibrary.addEventListener('click', () => {
      window.navigateToDashboard();
    });
  }

  // Series Resync Modal Events
  const btnCloseResync = document.getElementById('btn-close-series-resync');
  const btnCancelResync = document.getElementById('btn-cancel-series-resync');
  const btnConfirmResync = document.getElementById('btn-confirm-series-resync');
  if (btnCloseResync) btnCloseResync.addEventListener('click', closeSeriesResyncModal);
  if (btnCancelResync) btnCancelResync.addEventListener('click', closeSeriesResyncModal);
  if (btnConfirmResync) btnConfirmResync.addEventListener('click', handleConfirmSeriesResync);

  // Chapter Download Modal Events
  initChapterDownloadModalListeners();

  // Local Comic (.CBZ / .ZIP) Import Modal Events
  initLocalImportModalListeners();

  // Initial dashboard load
  loadDashboard();
}

/**
 * Fetch series collection and render tiles with cover art & details
 */
async function loadDashboard() {
  const grid = document.getElementById('dashboard-series-grid');
  const statSeries = document.getElementById('stat-series-count');
  const statChapters = document.getElementById('stat-chapters-count');

  if (!grid) return;

  grid.innerHTML = `
    <div class="dashboard-loading" style="grid-column: 1 / -1; text-align: center; padding: 60px 20px;">
      <div class="loading-spinner" style="width: 44px; height: 44px; margin: 0 auto 16px; border: 3px solid rgba(255,255,255,0.1); border-top-color: #3b82f6; border-radius: 50%; animation: spin 0.8s linear infinite;"></div>
      <p style="color: var(--text-muted); font-size: 1rem;">Loading your manga & manhwa library…</p>
    </div>
  `;

  try {
    const res = await fetch('/api/series');
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const seriesList = await res.json();

    if (!Array.isArray(seriesList) || seriesList.length === 0) {
      if (statSeries) statSeries.textContent = '0';
      if (statChapters) statChapters.textContent = '0';
      grid.innerHTML = `
        <div class="dashboard-empty-state" style="grid-column: 1 / -1; text-align: center; padding: 80px 20px; background: rgba(255,255,255,0.02); border: 1px dashed var(--border-subtle); border-radius: var(--radius-lg);">
          <div style="font-size: 3rem; margin-bottom: 12px; opacity: 0.6;">📚</div>
          <h3 style="font-size: 1.3rem; margin-bottom: 8px; color: #fff;">No Series Added Yet</h3>
          <p style="color: var(--text-muted); max-width: 480px; margin: 0 auto 20px; line-height: 1.5;">Paste any Manga, Manhwa, or Manhua URL from Mangafreak into the search box above to index chapters and start reading.</p>
        </div>
      `;
      return;
    }

    // Update Live Navbar Stats
    let totalDownloaded = 0;
    seriesList.forEach(s => {
      totalDownloaded += (s.downloaded_count || (s.downloaded_chapters ? s.downloaded_chapters.length : 0));
    });

    if (statSeries) statSeries.textContent = seriesList.length.toString();
    if (statChapters) statChapters.textContent = totalDownloaded.toString();

    // Render Tiles
    grid.innerHTML = '';
    seriesList.forEach((s, index) => {
      const card = createSeriesCard(s, index);
      grid.appendChild(card);
    });

  } catch (err) {
    console.error('Failed to load series for dashboard:', err);
    grid.innerHTML = `
      <div class="dashboard-error-state" style="grid-column: 1 / -1; text-align: center; padding: 60px 20px; color: #ef4444;">
        <p style="font-size: 1.1rem; font-weight: 600;">Failed to load library collection.</p>
        <p style="font-size: 0.85rem; opacity: 0.8; margin-top: 6px;">${err.message || 'Server may be restarting'}</p>
        <button onclick="loadDashboard()" class="btn-primary" style="margin-top: 16px; display: inline-flex; padding: 8px 18px;">Retry</button>
      </div>
    `;
  }
}

/**
 * Generate a single series card DOM element
 */
function createSeriesCard(s, index = 0) {
  const card = document.createElement('div');
  card.style.animationDelay = `${index * 0.05}s`;
  const isActive = !!s.is_active;
  card.className = `series-library-card ${isActive ? 'card-active-series' : ''}`;
  card.dataset.slug = s.slug || '';
  card.dataset.url = s.url || '';

  const title = s.title || extractTitleFromUrl(s.url);
  const typeLabel = (s.type || 'manga').toUpperCase();
  const typeBadgeClass = `type-${(s.type || 'manga').toLowerCase()}`;
  const downloadedCount = s.downloaded_count || (s.downloaded_chapters ? s.downloaded_chapters.length : 0);
  const totalCount = s.total_chapters || (downloadedCount > 0 ? downloadedCount : '?');
  const progressPercent = (typeof totalCount === 'number' && totalCount > 0)
    ? Math.min(100, Math.round((downloadedCount / totalCount) * 100))
    : (downloadedCount > 0 ? 100 : 0);
  const lastReadText = s.last_read_chapter ? `Ch. ${s.last_read_chapter}` : 'Not started';

  // Cover image fallback
  const initials = title.split(' ').slice(0, 2).map(w => w[0]).join('').toUpperCase() || 'M';
  const coverHtml = s.cover_image
    ? `<img src="${s.cover_image}" alt="${title}" class="card-cover-img" loading="lazy" onerror="this.onerror=null; this.style.display='none'; this.nextElementSibling.style.display='flex';" />
       <div class="card-cover-placeholder" style="display: none;"><span class="cover-initials">${initials}</span></div>`
    : `<div class="card-cover-placeholder"><span class="cover-initials">${initials}</span></div>`;

  card.innerHTML = `
    <div class="card-cover-wrapper" title="Open ${title}">
      ${coverHtml}
      <div class="card-cover-gradient"></div>
      <div class="card-badges">
        <span class="type-pill ${typeBadgeClass}">${typeLabel}</span>
        ${isActive ? '<span class="status-pill-active">Active</span>' : ''}
      </div>
    </div>
    <div class="card-body">
      <h3 class="card-series-title" title="${title}">${title}</h3>
      
      <div class="card-details-list">
        <div class="card-detail-item">
          <span class="card-detail-label">Offline Progress</span>
          <span class="card-detail-val highlight">${progressPercent}%</span>
        </div>
        <div class="card-progress-track">
          <div class="card-progress-bar" style="width: ${progressPercent}%;"></div>
        </div>
        <div class="card-detail-item card-detail-clickable" title="Click to select & download chapters">
          <span class="card-detail-label">Chapters Available</span>
          <span class="card-detail-val">${downloadedCount} / ${totalCount} <span class="detail-arrow">➔</span></span>
        </div>
        <div class="card-detail-item">
          <span class="card-detail-label">Last Read</span>
          <span class="card-detail-val">${lastReadText}</span>
        </div>
      </div>

      <div class="card-actions">
        <button class="btn-card-read" title="${isActive ? 'Continue Reading' : 'Start Reading'}">
          <svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor"><path d="M8 5v14l11-7z"/></svg>
          <span>${isActive ? 'Continue Reading' : 'Start Reading'}</span>
        </button>
        <button class="btn-card-download" title="Select & Download Chapters">
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
            <polyline points="7 10 12 15 17 10"/>
            <line x1="12" y1="15" x2="12" y2="3"/>
          </svg>
        </button>
        <button class="btn-card-resync" title="Resync Series Assets (Images, Timeline, Audio)">
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M23 4v6h-6M1 20v-6h6"/>
            <path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/>
          </svg>
        </button>
        <button class="btn-card-delete" title="Remove from Library">&times;</button>
      </div>
    </div>
  `;

  // Attach card event listeners
  const coverWrapper = card.querySelector('.card-cover-wrapper');
  const titleElem = card.querySelector('.card-series-title');
  const btnRead = card.querySelector('.btn-card-read');
  const btnDownload = card.querySelector('.btn-card-download');
  const chaptersItem = card.querySelector('.card-detail-clickable');
  const btnResync = card.querySelector('.btn-card-resync');
  const btnDelete = card.querySelector('.btn-card-delete');

  const onSelect = () => window.navigateToReader(s.url || s.slug);

  if (coverWrapper) coverWrapper.addEventListener('click', onSelect);
  if (titleElem) titleElem.addEventListener('click', onSelect);
  if (btnRead) btnRead.addEventListener('click', onSelect);

  if (chaptersItem) {
    chaptersItem.addEventListener('click', (e) => {
      e.stopPropagation();
      openChapterDownloadModal(s);
    });
  }

  if (btnDownload) {
    btnDownload.addEventListener('click', (e) => {
      e.stopPropagation();
      openChapterDownloadModal(s);
    });
  }

  if (btnResync) {
    btnResync.addEventListener('click', (e) => {
      e.stopPropagation();
      openSeriesResyncModal(s);
    });
  }

  if (btnDelete) {
    btnDelete.addEventListener('click', (e) => {
      e.stopPropagation();
      deleteSeries(s);
    });
  }

  return card;
}

let currentResyncTargetSeries = null;

function openSeriesResyncModal(series) {
  currentResyncTargetSeries = series;
  const modal = document.getElementById('modal-series-resync');
  const desc = document.getElementById('series-resync-modal-desc');
  if (!modal) return;

  const title = series.title || extractTitleFromUrl(series.url);
  if (desc) {
    desc.textContent = `Choose which assets to resynchronize for "${title}".`;
  }
  modal.classList.add('open');
}

function closeSeriesResyncModal() {
  const modal = document.getElementById('modal-series-resync');
  if (modal) modal.classList.remove('open');
  currentResyncTargetSeries = null;
}

async function handleConfirmSeriesResync() {
  if (!currentResyncTargetSeries) return;
  const series = currentResyncTargetSeries;
  const title = series.title || extractTitleFromUrl(series.url);

  const resyncImages = document.getElementById('check-resync-images')?.checked ?? true;
  const resyncTimeline = document.getElementById('check-resync-timeline')?.checked ?? true;
  const resyncAudio = document.getElementById('check-resync-audio')?.checked ?? true;
  const refreshCatalog = document.getElementById('check-resync-catalog')?.checked ?? true;

  closeSeriesResyncModal();

  try {
    if (window.downloadProgressManager) {
      window.downloadProgressManager.showAndPoll(title, `Resyncing series assets (images: ${resyncImages}, timeline: ${resyncTimeline}, audio: ${resyncAudio})...`);
    }

    const res = await fetch('/api/series/resync', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        url: series.url,
        slug: series.slug,
        resync_images: resyncImages,
        resync_timeline: resyncTimeline,
        resync_audio: resyncAudio,
        refresh_catalog: refreshCatalog
      })
    });
    const data = await res.json();

    if (window.downloadProgressManager) {
      window.downloadProgressManager.startPolling();
    }

    if (typeof window.showToast === 'function') {
      window.showToast(`Series resync queued for "${title}"!`, 'success', 3500);
    }
  } catch (err) {
    console.error('Series resync error:', err);
    if (typeof window.showToast === 'function') {
      window.showToast('Failed to start series resync: ' + err.message, 'error', 4000);
    }
  }
}

/**
 * =========================================================================
 * CHAPTER SELECTION & BATCH DOWNLOAD MODAL CONTROLLER
 * =========================================================================
 */
let currentDownloadTargetSeries = null;
let loadedSeriesChapters = [];
let selectedChapterSlugs = new Set();
let currentDlFilter = 'all'; // 'all' | 'undownloaded' | 'downloaded'
let currentDlSearch = '';

function initChapterDownloadModalListeners() {
  const btnClose = document.getElementById('btn-close-chapter-download');
  const btnCancel = document.getElementById('btn-cancel-chapter-download');
  const btnConfirm = document.getElementById('btn-confirm-chapter-download');
  if (btnClose) btnClose.addEventListener('click', closeChapterDownloadModal);
  if (btnCancel) btnCancel.addEventListener('click', closeChapterDownloadModal);
  if (btnConfirm) btnConfirm.addEventListener('click', handleConfirmBatchDownload);

  // Search input & clear button
  const searchInput = document.getElementById('chapter-dl-search-input');
  const btnClearSearch = document.getElementById('btn-chapter-dl-clear-search');
  if (searchInput) {
    searchInput.addEventListener('input', (e) => {
      currentDlSearch = e.target.value.trim().toLowerCase();
      if (btnClearSearch) {
        btnClearSearch.classList.toggle('hidden', !currentDlSearch);
      }
      renderChapterDownloadList();
    });
  }
  if (btnClearSearch && searchInput) {
    btnClearSearch.addEventListener('click', () => {
      searchInput.value = '';
      currentDlSearch = '';
      btnClearSearch.classList.add('hidden');
      renderChapterDownloadList();
      searchInput.focus();
    });
  }

  // Filter tabs
  const filterTabs = document.querySelectorAll('.chapter-dl-filter-tabs .filter-tab');
  filterTabs.forEach(tab => {
    tab.addEventListener('click', () => {
      filterTabs.forEach(t => t.classList.remove('active'));
      tab.classList.add('active');
      currentDlFilter = tab.dataset.filter || 'all';
      renderChapterDownloadList();
    });
  });

  // Quick select buttons
  const btnSelectAll = document.getElementById('btn-dl-select-all');
  const btnSelectUndownloaded = document.getElementById('btn-dl-select-undownloaded');
  const btnSelectNext5 = document.getElementById('btn-dl-select-next5');
  const btnSelectNext10 = document.getElementById('btn-dl-select-next10');
  const btnClearSelection = document.getElementById('btn-dl-clear-selection');

  if (btnSelectAll) {
    btnSelectAll.addEventListener('click', () => {
      const visible = getFilteredChapters();
      visible.forEach(ch => selectedChapterSlugs.add(ch.slug));
      renderChapterDownloadList();
      updateSelectionUI();
    });
  }

  if (btnSelectUndownloaded) {
    btnSelectUndownloaded.addEventListener('click', () => {
      loadedSeriesChapters.forEach(ch => {
        if (!ch.is_downloaded) {
          selectedChapterSlugs.add(ch.slug);
        }
      });
      renderChapterDownloadList();
      updateSelectionUI();
    });
  }

  if (btnSelectNext5) {
    btnSelectNext5.addEventListener('click', () => {
      selectNextUndownloaded(5);
    });
  }

  if (btnSelectNext10) {
    btnSelectNext10.addEventListener('click', () => {
      selectNextUndownloaded(10);
    });
  }

  if (btnClearSelection) {
    btnClearSelection.addEventListener('click', () => {
      selectedChapterSlugs.clear();
      renderChapterDownloadList();
      updateSelectionUI();
    });
  }
}

function selectNextUndownloaded(count) {
  let added = 0;
  for (const ch of loadedSeriesChapters) {
    if (!ch.is_downloaded && !selectedChapterSlugs.has(ch.slug)) {
      selectedChapterSlugs.add(ch.slug);
      added++;
      if (added >= count) break;
    }
  }
  renderChapterDownloadList();
  updateSelectionUI();
}

function getFilteredChapters() {
  return loadedSeriesChapters.filter(ch => {
    // Filter by status
    if (currentDlFilter === 'undownloaded' && ch.is_downloaded) return false;
    if (currentDlFilter === 'downloaded' && !ch.is_downloaded) return false;

    // Filter by search text
    if (currentDlSearch) {
      const titleLower = (ch.title || '').toLowerCase();
      const slugLower = (ch.slug || '').toLowerCase();
      return titleLower.includes(currentDlSearch) || slugLower.includes(currentDlSearch);
    }
    return true;
  });
}

async function openChapterDownloadModal(series) {
  currentDownloadTargetSeries = series;
  selectedChapterSlugs.clear();
  currentDlFilter = 'all';
  currentDlSearch = '';

  const modal = document.getElementById('modal-chapter-download');
  const titleElem = document.getElementById('chapter-download-modal-series-title');
  const searchInput = document.getElementById('chapter-dl-search-input');
  const btnClearSearch = document.getElementById('btn-chapter-dl-clear-search');
  const listContainer = document.getElementById('chapter-dl-list');

  if (!modal) return;

  const sTitle = series.title || extractTitleFromUrl(series.url);
  if (titleElem) {
    titleElem.textContent = `Choose which chapters to download for "${sTitle}".`;
  }

  if (searchInput) searchInput.value = '';
  if (btnClearSearch) btnClearSearch.classList.add('hidden');

  // Reset filter tabs to 'all'
  document.querySelectorAll('.chapter-dl-filter-tabs .filter-tab').forEach(tab => {
    tab.classList.toggle('active', tab.dataset.filter === 'all');
  });

  // Open modal dialog
  modal.classList.add('open');

  // Show loading skeleton
  if (listContainer) {
    listContainer.innerHTML = `
      <div class="chapter-dl-loading">
        <div class="loading-spinner" style="width: 32px; height: 32px; margin: 0 auto 12px; border: 3px solid rgba(255,255,255,0.1); border-top-color: #3b82f6; border-radius: 50%; animation: spin 0.8s linear infinite;"></div>
        <p style="color: var(--text-muted); font-size: 0.9rem;">Fetching chapters for ${sTitle}…</p>
      </div>
    `;
  }

  updateSelectionUI();

  try {
    const slugParam = series.slug ? `slug=${encodeURIComponent(series.slug)}` : '';
    const urlParam = series.url ? `url=${encodeURIComponent(series.url)}` : '';
    const query = [slugParam, urlParam].filter(Boolean).join('&');
    const res = await fetch(`/api/chapters?${query}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    loadedSeriesChapters = Array.isArray(data.chapters) ? data.chapters : [];

    // Update Tab Counts
    let downloadedCount = 0;
    let undownloadedCount = 0;
    loadedSeriesChapters.forEach(ch => {
      if (ch.is_downloaded) downloadedCount++;
      else undownloadedCount++;
    });

    const badgeAll = document.getElementById('badge-dl-count-all');
    const badgePending = document.getElementById('badge-dl-count-undownloaded');
    const badgeDone = document.getElementById('badge-dl-count-downloaded');
    if (badgeAll) badgeAll.textContent = loadedSeriesChapters.length.toString();
    if (badgePending) badgePending.textContent = undownloadedCount.toString();
    if (badgeDone) badgeDone.textContent = downloadedCount.toString();

    renderChapterDownloadList();
    updateSelectionUI();
  } catch (err) {
    console.error('Failed to load chapters for download modal:', err);
    if (listContainer) {
      listContainer.innerHTML = `
        <div class="chapter-dl-error">
          <p style="color: #ef4444; font-weight: 600;">Failed to fetch chapter catalog.</p>
          <p style="color: var(--text-muted); font-size: 0.85rem; margin-top: 4px;">${err.message || 'Server error'}</p>
          <button class="btn-primary" style="margin-top: 12px; padding: 6px 14px; font-size: 0.85rem;" onclick="openChapterDownloadModal(currentDownloadTargetSeries)">Retry</button>
        </div>
      `;
    }
  }
}

function closeChapterDownloadModal() {
  const modal = document.getElementById('modal-chapter-download');
  if (modal) modal.classList.remove('open');
  currentDownloadTargetSeries = null;
  loadedSeriesChapters = [];
  selectedChapterSlugs.clear();
}

function renderChapterDownloadList() {
  const listContainer = document.getElementById('chapter-dl-list');
  if (!listContainer) return;

  const filtered = getFilteredChapters();

  if (filtered.length === 0) {
    listContainer.innerHTML = `
      <div class="chapter-dl-empty">
        <p style="color: var(--text-muted); font-size: 0.95rem; margin: 40px 0;">No matching chapters found.</p>
      </div>
    `;
    return;
  }

  const fragment = document.createDocumentFragment();

  filtered.forEach(ch => {
    const isDownloaded = !!ch.is_downloaded;
    const isSelected = selectedChapterSlugs.has(ch.slug);

    const row = document.createElement('div');
    row.className = `chapter-dl-row ${isSelected ? 'row-selected' : ''} ${isDownloaded ? 'row-downloaded' : ''}`;
    row.dataset.slug = ch.slug;

    const pageCountText = isDownloaded && ch.page_count ? `${ch.page_count} pages` : '';
    const dateText = ch.date || '';
    const metaSub = [pageCountText, dateText].filter(Boolean).join(' • ');

    row.innerHTML = `
      <label class="chapter-dl-checkbox-label">
        <input type="checkbox" class="styled-checkbox" ${isSelected ? 'checked' : ''} />
      </label>
      <div class="chapter-dl-info">
        <div class="chapter-dl-title-wrap">
          <span class="chapter-dl-title">${ch.title}</span>
          ${isDownloaded 
            ? `<span class="badge-status badge-done">Downloaded ✓</span>` 
            : `<span class="badge-status badge-pending">Available</span>`}
        </div>
        ${metaSub ? `<span class="chapter-dl-meta">${metaSub}</span>` : ''}
      </div>
      <div class="chapter-dl-actions">
        ${isDownloaded
          ? `<button class="btn-row-action btn-row-read" title="Start reading this chapter">
               <svg viewBox="0 0 24 24" width="14" height="14" fill="currentColor"><path d="M8 5v14l11-7z"/></svg>
               <span>Read</span>
             </button>`
          : `<button class="btn-row-action btn-row-dl" title="Download this chapter now">
               <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2">
                 <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
                 <polyline points="7 10 12 15 17 10"/>
                 <line x1="12" y1="15" x2="12" y2="3"/>
               </svg>
               <span>Download</span>
             </button>`
        }
      </div>
    `;

    // Row selection toggle
    const checkbox = row.querySelector('.styled-checkbox');
    const toggleSelect = () => {
      if (selectedChapterSlugs.has(ch.slug)) {
        selectedChapterSlugs.delete(ch.slug);
        row.classList.remove('row-selected');
        if (checkbox) checkbox.checked = false;
      } else {
        selectedChapterSlugs.add(ch.slug);
        row.classList.add('row-selected');
        if (checkbox) checkbox.checked = true;
      }
      updateSelectionUI();
    };

    if (checkbox) {
      checkbox.addEventListener('change', (e) => {
        e.stopPropagation();
        if (checkbox.checked) {
          selectedChapterSlugs.add(ch.slug);
          row.classList.add('row-selected');
        } else {
          selectedChapterSlugs.delete(ch.slug);
          row.classList.remove('row-selected');
        }
        updateSelectionUI();
      });
    }

    row.addEventListener('click', (e) => {
      if (e.target.closest('.btn-row-action') || e.target.closest('.styled-checkbox')) return;
      toggleSelect();
    });

    // Row Read Action
    const btnRead = row.querySelector('.btn-row-read');
    if (btnRead) {
      btnRead.addEventListener('click', (e) => {
        e.stopPropagation();
        closeChapterDownloadModal();
        window.navigateToReader(currentDownloadTargetSeries ? (currentDownloadTargetSeries.url || currentDownloadTargetSeries.slug) : null);
        if (window.motionApp && typeof window.motionApp.loadChapter === 'function') {
          setTimeout(() => {
            window.motionApp.loadChapter(ch.slug);
          }, 300);
        }
      });
    }

    // Row Download Action
    const btnDlSingle = row.querySelector('.btn-row-dl');
    if (btnDlSingle) {
      btnDlSingle.addEventListener('click', (e) => {
        e.stopPropagation();
        downloadSingleChapterFromModal(ch);
      });
    }

    fragment.appendChild(row);
  });

  listContainer.innerHTML = '';
  listContainer.appendChild(fragment);
}

function updateSelectionUI() {
  const count = selectedChapterSlugs.size;
  const countBadge = document.getElementById('chapter-dl-selected-count');
  const summaryElem = document.getElementById('chapter-dl-footer-summary');
  const confirmBtn = document.getElementById('btn-confirm-chapter-download');
  const labelElem = document.getElementById('btn-confirm-dl-label');

  if (countBadge) countBadge.textContent = count.toString();
  if (confirmBtn) confirmBtn.disabled = count === 0;
  if (labelElem) labelElem.textContent = `Download Selected (${count})`;

  if (summaryElem) {
    const total = loadedSeriesChapters.length;
    summaryElem.innerHTML = `<span><strong>${count}</strong> of ${total} chapters selected</span>`;
  }
}

async function handleConfirmBatchDownload() {
  if (selectedChapterSlugs.size === 0 || !currentDownloadTargetSeries) return;

  const series = currentDownloadTargetSeries;
  const title = series.title || extractTitleFromUrl(series.url);
  const chapterSlugs = Array.from(selectedChapterSlugs);
  const count = chapterSlugs.length;

  closeChapterDownloadModal();

  try {
    if (window.downloadProgressManager) {
      window.downloadProgressManager.showAndPoll(title, `Queuing batch download for ${count} chapters...`);
    }

    const res = await fetch('/api/chapters/batch_download', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        series_slug: series.slug,
        series_url: series.url,
        chapter_slugs: chapterSlugs
      })
    });

    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || `Server error (${res.status})`);
    }

    if (window.downloadProgressManager) {
      window.downloadProgressManager.startPolling();
    }

    if (typeof window.showToast === 'function') {
      window.showToast(`Queued ${count} chapters for download!`, 'success', 3500);
    }
  } catch (err) {
    console.error('Batch download error:', err);
    if (typeof window.showToast === 'function') {
      window.showToast('Failed to start batch download: ' + err.message, 'error', 4000);
    }
  }
}

async function downloadSingleChapterFromModal(chapter) {
  if (!currentDownloadTargetSeries) return;
  const series = currentDownloadTargetSeries;
  const title = series.title || extractTitleFromUrl(series.url);

  closeChapterDownloadModal();

  try {
    if (window.downloadProgressManager) {
      window.downloadProgressManager.showAndPoll(title, `Downloading ${chapter.title}...`);
    }

    const res = await fetch(`/api/chapters/${encodeURIComponent(chapter.slug)}/download`, {
      method: 'POST'
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || `Server error (${res.status})`);

    if (window.downloadProgressManager) {
      window.downloadProgressManager.startPolling();
    }

    if (typeof window.showToast === 'function') {
      window.showToast(`Downloading "${chapter.title}" with Kokoro voice acting!`, 'success', 3500);
    }
  } catch (err) {
    console.error('Single chapter download error:', err);
    if (typeof window.showToast === 'function') {
      window.showToast('Failed to start chapter download: ' + err.message, 'error', 4000);
    }
  }
}

window.openChapterDownloadModal = openChapterDownloadModal;


/**
 * Handle adding a new series via the Dashboard hero input
 */
async function handleDashboardAddSeries(e) {
  e.preventDefault();
  const input = document.getElementById('dashboard-series-url-input');
  const errorDiv = document.getElementById('dashboard-add-error');
  const submitBtn = document.getElementById('btn-dashboard-add-submit');
  const url = input ? input.value.trim() : '';

  if (!url) return;

  if (errorDiv) {
    errorDiv.classList.add('hidden');
    errorDiv.textContent = '';
  }

  const originalBtnContent = submitBtn ? submitBtn.innerHTML : '+ Add Series';
  if (submitBtn) {
    submitBtn.disabled = true;
    submitBtn.innerHTML = `
      <div class="loading-spinner" style="width: 14px; height: 14px; border: 2px solid rgba(255,255,255,0.3); border-top-color: #fff; border-radius: 50%; animation: spin 0.8s linear infinite;"></div>
      <span>Adding…</span>
    `;
  }

  try {
    const res = await fetch('/api/add_series', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url })
    });

    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      throw new Error(data.detail || `Server error (${res.status})`);
    }

    if (input) input.value = '';
    await loadDashboard();

    if (window.motionApp && typeof window.motionApp.fetchSeriesList === 'function') {
      await window.motionApp.fetchSeriesList();
    }
    if (typeof window.showToast === 'function') {
      window.showToast('Series successfully added to your library!', 'success', 3000);
    }
  } catch (err) {
    console.error('Error adding series:', err);
    if (errorDiv) {
      errorDiv.textContent = err.message || 'Failed to add series. Verify URL format.';
      errorDiv.classList.remove('hidden');
    }
    if (typeof window.showToast === 'function') {
      window.showToast(err.message || 'Failed to add series. Check URL.', 'error', 4000);
    }
  } finally {
    if (submitBtn) {
      submitBtn.disabled = false;
      submitBtn.innerHTML = originalBtnContent;
    }
  }
}

/**
 * Trigger download of all chapters for a given series
 */
async function downloadAllSeries(series) {
  const title = series.title || extractTitleFromUrl(series.url);
  try {
    if (window.downloadProgressManager) {
      window.downloadProgressManager.showAndPoll(title, "Queuing bulk series download & Kokoro voice synthesis...");
    }

    const res = await fetch('/api/series/download_all', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url: series.url })
    });
    const data = await res.json();

    if (window.downloadProgressManager) {
      window.downloadProgressManager.startPolling();
    }

    if (typeof window.showToast === 'function') {
      window.showToast(`Bulk download started for "${title}"!`, 'success', 3500);
    }
  } catch (err) {
    console.error('Download all error:', err);
    if (typeof window.showToast === 'function') {
      window.showToast('Failed to start bulk download: ' + err.message, 'error', 4000);
    } else {
      alert('Failed to start bulk download: ' + err.message);
    }
  }
}

/**
 * Delete a series from collection
 */
async function deleteSeries(series) {
  const title = series.title || extractTitleFromUrl(series.url);
  if (!confirm(`Are you sure you want to remove "${title}" from your library?`)) return;

  try {
    await fetch('/api/series/delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url: series.url })
    });
    await loadDashboard();
    if (window.motionApp && typeof window.motionApp.fetchSeriesList === 'function') {
      await window.motionApp.fetchSeriesList();
    }
    if (typeof window.showToast === 'function') {
      window.showToast(`Removed "${title}" from library`, 'info', 2500);
    }
  } catch (err) {
    console.error('Delete series error:', err);
    if (typeof window.showToast === 'function') {
      window.showToast('Failed to remove series: ' + err.message, 'error', 4000);
    } else {
      alert('Failed to remove series: ' + err.message);
    }
  }
}

/**
 * Switch from Dashboard Page to Reader Page
 */
window.navigateToReader = async function(urlOrSlug) {
  const pageDashboard = document.getElementById('page-dashboard');
  const pageReader = document.getElementById('page-reader');

  if (pageDashboard) pageDashboard.classList.remove('active-page');
  if (pageReader) pageReader.classList.add('active-page');

  if (window.motionApp) {
    if (urlOrSlug) {
      await window.motionApp.switchSeries(urlOrSlug);
    }
  }
};

/**
 * Switch from Reader Page to Dashboard Page
 */
window.navigateToDashboard = async function() {
  const pageDashboard = document.getElementById('page-dashboard');
  const pageReader = document.getElementById('page-reader');

  if (window.motionApp && typeof window.motionApp.pause === 'function') {
    window.motionApp.pause();
  }

  if (pageReader) pageReader.classList.remove('active-page');
  if (pageDashboard) pageDashboard.classList.add('active-page');

  await loadDashboard();
};

/**
 * Utility: extract human title from URL
 */
function extractTitleFromUrl(url) {
  try {
    const parts = url.replace(/\/+$/, '').split('/');
    return parts.pop().replace(/_/g, ' ');
  } catch {
    return 'Untitled';
  }
}

// Global hook for external calls
window.loadDashboard = loadDashboard;

/**
 * Initialize listeners and handlers for the Local Comic (.CBZ / .ZIP / Directory) Import Modal
 */
function initLocalImportModalListeners() {
  const btnOpen = document.getElementById('btn-open-local-import');
  const modal = document.getElementById('modal-local-import');
  const btnClose = document.getElementById('btn-close-local-import');
  const btnCancel = document.getElementById('btn-cancel-local-import');
  const btnSubmit = document.getElementById('btn-submit-local-import');
  const dropzone = document.getElementById('cbz-dropzone');
  const fileInput = document.getElementById('cbz-file-input');
  const fileBadge = document.getElementById('cbz-selected-file-badge');
  const seriesSelect = document.getElementById('import-series-target');
  const folderSeriesSelect = document.getElementById('import-folder-series-target');
  const groupNewSeries = document.getElementById('group-new-series-title');
  const tabCbz = document.getElementById('tab-import-cbz');
  const tabFolder = document.getElementById('tab-import-folder');
  const panelCbz = document.getElementById('panel-import-cbz');
  const panelFolder = document.getElementById('panel-import-folder');
  const statusMsg = document.getElementById('import-status-msg');

  if (btnOpen) {
    btnOpen.addEventListener('click', async () => {
      // Populate series dropdowns
      try {
        const res = await fetch('/api/series');
        const seriesList = await res.json();
        if (seriesSelect) {
          seriesSelect.innerHTML = '<option value="__NEW__">+ Create New Series</option>';
          seriesList.forEach((s) => {
            const opt = document.createElement('option');
            opt.value = s.slug;
            opt.textContent = s.title;
            seriesSelect.appendChild(opt);
          });
        }
        if (folderSeriesSelect) {
          folderSeriesSelect.innerHTML = '';
          seriesList.forEach((s) => {
            const opt = document.createElement('option');
            opt.value = s.slug;
            opt.textContent = s.title;
            folderSeriesSelect.appendChild(opt);
          });
        }
      } catch (e) {
        console.error('Failed to load series for import modal:', e);
      }

      if (groupNewSeries) groupNewSeries.classList.remove('hidden');
      if (statusMsg) {
        statusMsg.classList.add('hidden');
        statusMsg.textContent = '';
      }
      if (modal) modal.classList.add('open');
    });
  }

  if (btnClose) btnClose.addEventListener('click', () => modal?.classList.remove('open'));
  if (btnCancel) btnCancel.addEventListener('click', () => modal?.classList.remove('open'));

  // Tab switching
  if (tabCbz && tabFolder) {
    tabCbz.addEventListener('click', () => {
      tabCbz.classList.add('active');
      tabFolder.classList.remove('active');
      panelCbz?.classList.remove('hidden');
      panelFolder?.classList.add('hidden');
    });
    tabFolder.addEventListener('click', () => {
      tabFolder.classList.add('active');
      tabCbz.classList.remove('active');
      panelFolder?.classList.remove('hidden');
      panelCbz?.classList.add('hidden');
    });
  }

  // Toggle new series title input
  if (seriesSelect) {
    seriesSelect.addEventListener('change', () => {
      if (seriesSelect.value === '__NEW__') {
        groupNewSeries?.classList.remove('hidden');
      } else {
        groupNewSeries?.classList.add('hidden');
      }
    });
  }

  // Dropzone interactions
  if (dropzone && fileInput) {
    dropzone.addEventListener('click', () => fileInput.click());

    ['dragenter', 'dragover'].forEach((eventName) => {
      dropzone.addEventListener(eventName, (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropzone.classList.add('drag-over');
      });
    });

    ['dragleave', 'drop'].forEach((eventName) => {
      dropzone.addEventListener(eventName, (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropzone.classList.remove('drag-over');
      });
    });

    dropzone.addEventListener('drop', (e) => {
      if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length > 0) {
        fileInput.files = e.dataTransfer.files;
        handleFileSelection(fileInput.files[0]);
      }
    });

    fileInput.addEventListener('change', () => {
      if (fileInput.files && fileInput.files.length > 0) {
        handleFileSelection(fileInput.files[0]);
      }
    });
  }

  function handleFileSelection(file) {
    if (!file) return;
    if (fileBadge) {
      const sizeMb = (file.size / (1024 * 1024)).toFixed(2);
      fileBadge.textContent = `${file.name} (${sizeMb} MB)`;
      fileBadge.classList.remove('hidden');
    }

    const titleInput = document.getElementById('import-chapter-title-input');
    if (titleInput && !titleInput.value.trim()) {
      const baseName = file.name.replace(/\.[^/.]+$/, '').replace(/[_.-]+/g, ' ');
      titleInput.value = baseName;
    }
  }

  // Submit local import
  if (btnSubmit) {
    btnSubmit.addEventListener('click', async () => {
      const isCbzTab = tabCbz && tabCbz.classList.contains('active');
      const submitLabel = document.getElementById('btn-submit-local-import-label');

      if (isCbzTab) {
        const file = fileInput?.files?.[0];
        if (!file) {
          if (window.showToast) window.showToast('Please select a .cbz or .zip file to upload', 'warning');
          return;
        }

        const targetSeries = seriesSelect ? seriesSelect.value : '__NEW__';
        const chapterTitle = document.getElementById('import-chapter-title-input')?.value.trim() || 'Chapter 1';
        const direction = document.getElementById('import-reading-direction-select')?.value || 'rtl';
        const processSpeech = document.getElementById('import-process-speech-cb')?.checked || false;

        btnSubmit.disabled = true;
        if (submitLabel) submitLabel.textContent = 'Extracting pages...';

        try {
          let res;
          if (targetSeries === '__NEW__') {
            const newSeriesTitle = document.getElementById('import-new-series-name')?.value.trim();
            if (!newSeriesTitle) {
              throw new Error('Please enter a Series Title for the new manga.');
            }

            const formData = new FormData();
            formData.append('title', newSeriesTitle);
            formData.append('series_type', 'manga');
            formData.append('reading_direction', direction);
            formData.append('chapter_title', chapterTitle);
            formData.append('file', file);
            formData.append('process_speech', processSpeech ? 'true' : 'false');

            res = await fetch('/api/series/import_local', {
              method: 'POST',
              body: formData
            });
          } else {
            const formData = new FormData();
            formData.append('file', file);
            formData.append('chapter_title', chapterTitle);
            formData.append('process_speech', processSpeech ? 'true' : 'false');

            res = await fetch(`/api/series/${targetSeries}/upload_chapter`, {
              method: 'POST',
              body: formData
            });
          }

          if (!res.ok) {
            const err = await res.json();
            throw new Error(err.detail || 'Import failed');
          }

          const data = await res.json();
          if (window.showToast) {
            window.showToast(data.message || 'Comic imported successfully!', 'success');
          }

          if (modal) modal.classList.remove('open');
          if (fileInput) fileInput.value = '';
          if (fileBadge) fileBadge.classList.add('hidden');
          await loadDashboard();
        } catch (err) {
          console.error('[LocalImport] Error:', err);
          if (window.showToast) window.showToast(err.message, 'error');
          if (statusMsg) {
            statusMsg.textContent = err.message;
            statusMsg.className = 'import-status-msg error';
            statusMsg.classList.remove('hidden');
          }
        } finally {
          btnSubmit.disabled = false;
          if (submitLabel) submitLabel.textContent = 'Import Comic';
        }
      } else {
        const folderPath = document.getElementById('import-folder-path-input')?.value.trim();
        const folderSeries = folderSeriesSelect?.value;
        const folderChapterTitle = document.getElementById('import-folder-chapter-title')?.value.trim() || 'Chapter 1';

        if (!folderPath) {
          if (window.showToast) window.showToast('Please enter a local folder path', 'warning');
          return;
        }
        if (!folderSeries) {
          if (window.showToast) window.showToast('Please select a target series', 'warning');
          return;
        }

        btnSubmit.disabled = true;
        if (submitLabel) submitLabel.textContent = 'Importing folder...';

        try {
          const res = await fetch(`/api/series/${folderSeries}/import_folder`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              folder_path: folderPath,
              chapter_title: folderChapterTitle,
              process_speech: false
            })
          });

          if (!res.ok) {
            const err = await res.json();
            throw new Error(err.detail || 'Folder import failed');
          }

          const data = await res.json();
          if (window.showToast) window.showToast(data.message || 'Folder imported successfully!', 'success');
          if (modal) modal.classList.remove('open');
          await loadDashboard();
        } catch (err) {
          console.error('[FolderImport] Error:', err);
          if (window.showToast) window.showToast(err.message, 'error');
        } finally {
          btnSubmit.disabled = false;
          if (submitLabel) submitLabel.textContent = 'Import Comic';
        }
      }
    });
  }
}
